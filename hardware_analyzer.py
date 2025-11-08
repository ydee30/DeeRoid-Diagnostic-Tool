import json
import re
import os
from typing import Dict, List, Optional, Union


class HardwareAnalyzer:
    def __init__(self, database_file: str = "hardware_errors_database.json"):
        self.database_file = database_file
        self.hardware_database = self.load_database()

    def load_database(self) -> Dict:
        """Load hardware error database from JSON file"""
        try:
            if os.path.exists(self.database_file):
                with open(self.database_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            else:
                print(f"Database file {self.database_file} not found. Using empty database.")
                return {}
        except Exception as e:
            print(f"Error loading database: {e}")
            return {}

    def analyze_error_code(self, code: str) -> Dict:
        """Analyze a hardware error code and return detailed information"""
        try:
            # Normalize the code
            normalized_code = self.normalize_error_code(code)

            # Direct lookup
            if normalized_code in self.hardware_database:
                result = self.hardware_database[normalized_code].copy()
                result['code'] = normalized_code
                result['confidence'] = 'high'
                result['category'] = 'hardware'
                return result

            # Try fuzzy matching by name
            fuzzy_result = self.fuzzy_match_by_name(code)
            if fuzzy_result:
                return fuzzy_result

            # If not found, return unknown error info
            return {
                'code': code,
                'name': 'UNKNOWN_HARDWARE_ERROR',
                'description': f'Unknown hardware error: {code}. This may be a device-specific or rare hardware issue.',
                'causes': [
                    'Hardware component failure',
                    'Driver compatibility issues',
                    'Overheating or power issues',
                    'Firmware problems'
                ],
                'fixes': [
                    'Check hardware connections',
                    'Update device drivers',
                    'Monitor system temperatures',
                    'Run hardware diagnostics',
                    'Check power supply stability',
                    'Contact hardware manufacturer'
                ],
                'confidence': 'low',
                'category': 'hardware'
            }

        except Exception as e:
            return {
                'error': f'Analysis failed: {str(e)}',
                'code': code,
                'category': 'hardware'
            }

    def analyze_log_file(self, file_path: str) -> Dict:
        """Analyze a log file for hardware error information"""
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read().upper()

            # Look for hardware error codes and patterns
            error_codes = self.extract_error_codes(content)

            if error_codes:
                # Analyze the first found error code
                primary_code = error_codes[0]
                result = self.analyze_error_code(primary_code)

                # Add additional information about the log file
                result['log_file'] = os.path.basename(file_path)
                result['additional_codes'] = error_codes[1:] if len(error_codes) > 1 else []

                # Extract additional context from log
                context = self.extract_log_context(content, primary_code)
                if context:
                    result['log_context'] = context

                return result
            else:
                return {
                    'error': 'No hardware error codes found in the log file',
                    'log_file': os.path.basename(file_path),
                    'suggestion': 'Make sure the file contains hardware diagnostic information',
                    'category': 'hardware'
                }

        except FileNotFoundError:
            return {'error': f'File not found: {file_path}', 'category': 'hardware'}
        except Exception as e:
            return {'error': f'Error reading file: {str(e)}', 'category': 'hardware'}

    def chat_query(self, message: str) -> Dict:
        """Handle chat-like queries about hardware issues"""
        try:
            # Extract potential error codes from the message
            codes = self.extract_error_codes(message.upper())

            if codes:
                # Analyze the first found code
                result = self.analyze_error_code(codes[0])
                response = f"I found information about {result['name']} ({result['code']}):\n\n"
                response += f"Description: {result['description']}\n\n"
                response += "Key solutions:\n"
                for i, fix in enumerate(result['fixes'][:3], 1):
                    response += f"{i}. {fix}\n"

                return {
                    'type': 'chat',
                    'response': response,
                    'analysis': result,
                    'category': 'hardware'
                }

            # Handle general questions
            response = self.handle_general_query(message.lower())
            return {
                'type': 'chat',
                'response': response,
                'category': 'hardware'
            }

        except Exception as e:
            return {
                'type': 'chat',
                'response': f"Sorry, I encountered an error: {str(e)}",
                'category': 'hardware'
            }

    def normalize_error_code(self, code: str) -> str:
        """Normalize hardware error code format"""
        code = code.upper().strip()

        # Check if it's already a known code
        if code in self.hardware_database:
            return code

        # Try to find by name
        for error_code, data in self.hardware_database.items():
            if data['name'].upper() == code:
                return error_code

        return code

    def fuzzy_match_by_name(self, query: str) -> Optional[Dict]:
        """Try to match error code by partial name matching"""
        query_upper = query.upper()

        for code, data in self.hardware_database.items():
            name_upper = data['name'].upper()

            # Check if query is contained in name or vice versa
            if query_upper in name_upper or name_upper in query_upper:
                result = data.copy()
                result['code'] = code
                result['confidence'] = 'medium'
                result['category'] = 'hardware'
                return result

        return None

    def extract_error_codes(self, text: str) -> List[str]:
        """Extract hardware error codes from text"""
        codes = []

        # Look for known error names and codes
        for code, data in self.hardware_database.items():
            if code.upper() in text or data['name'].upper() in text:
                codes.append(code)

        # Look for common hardware error patterns
        patterns = [
            r'CPU_OVER_TEMPERATURE',
            r'DISK_READ_WRITE_FAILURE',
            r'GPU_DRIVER_TIMEOUT',
            r'TEMPERATURE',
            r'OVERHEATING',
            r'DISK.*FAIL',
            r'GPU.*TIMEOUT'
        ]

        for pattern in patterns:
            matches = re.findall(pattern, text)
            for match in matches:
                if match not in codes:
                    codes.append(match)

        return list(set(codes))  # Remove duplicates

    def extract_log_context(self, content: str, error_code: str) -> Dict:
        """Extract additional context from log file"""
        context = {}

        # Look for common patterns
        patterns = {
            'temperature': r'(\d+)°?[CF]',
            'device': r'DEVICE:\s*([A-Z0-9_]+)',
            'driver': r'DRIVER:\s*(\w+\.SYS)',
            'timestamp': r'(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})',
            'error_count': r'ERROR.*COUNT:\s*(\d+)'
        }

        for key, pattern in patterns.items():
            matches = re.findall(pattern, content)
            if matches:
                context[key] = list(set(matches))[:5]  # Limit to 5 matches

        return context

    def handle_general_query(self, message: str) -> str:
        """Handle general hardware-related questions"""
        keywords = {
            'overheating': "Hardware overheating can cause system instability. Check cooling systems, clean dust from fans, and monitor temperatures.",
            'cpu temperature': "High CPU temperatures can cause throttling or shutdowns. Ensure proper cooling and check thermal paste application.",
            'disk failure': "Disk failures can cause data loss. Run disk health checks, backup important data, and consider drive replacement.",
            'gpu timeout': "GPU timeouts often indicate driver issues or overheating. Update drivers and check GPU cooling.",
            'hardware diagnostic': "Run built-in hardware diagnostics, check Event Viewer for hardware errors, and monitor system temperatures."
        }

        for keyword, response in keywords.items():
            if keyword in message:
                return response

        return "I can help you analyze hardware errors. Please provide an error code or describe your specific hardware issue."

    def get_statistics(self) -> Dict:
        """Get statistics about the database"""
        return {
            'total_codes': len(self.hardware_database),
            'categories': self.categorize_errors(),
            'most_common': self.get_most_common_errors()
        }

    def categorize_errors(self) -> Dict:
        """Categorize errors by type"""
        categories = {
            'cpu': 0,
            'disk': 0,
            'gpu': 0,
            'temperature': 0,
            'other': 0
        }

        for data in self.hardware_database.values():
            name = data['name'].lower()
            if 'cpu' in name:
                categories['cpu'] += 1
            elif 'disk' in name or 'drive' in name:
                categories['disk'] += 1
            elif 'gpu' in name or 'graphics' in name:
                categories['gpu'] += 1
            elif 'temperature' in name or 'thermal' in name:
                categories['temperature'] += 1
            else:
                categories['other'] += 1

        return categories

    def get_most_common_errors(self) -> List[str]:
        """Get list of most common hardware errors"""
        common_codes = [
            'CPU_OVER_TEMPERATURE',
            'DISK_READ_WRITE_FAILURE',
            'GPU_DRIVER_TIMEOUT'
        ]

        return [self.hardware_database.get(code, {}).get('name', code) for code in common_codes if
                code in self.hardware_database]
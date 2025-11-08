import json
import re
import os
from typing import Dict, List, Optional, Union


class NetworkAnalyzer:
    def __init__(self, database_file: str = "network_errors_database.json"):
        self.database_file = database_file
        self.network_database = self.load_database()

    def load_database(self) -> Dict:
        """Load network error database from JSON file"""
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
        """Analyze a network error code and return detailed information"""
        try:
            # Normalize the code
            normalized_code = self.normalize_error_code(code)

            # Direct lookup
            if normalized_code in self.network_database:
                result = self.network_database[normalized_code].copy()
                result['code'] = normalized_code
                result['confidence'] = 'high'
                result['category'] = 'network'
                return result

            # Try fuzzy matching by name
            fuzzy_result = self.fuzzy_match_by_name(code)
            if fuzzy_result:
                return fuzzy_result

            # If not found, return unknown error info
            return {
                'code': code,
                'name': 'UNKNOWN_NETWORK_ERROR',
                'description': f'Unknown network error: {code}. This may be a specific connectivity or configuration issue.',
                'causes': [
                    'Network adapter driver issues',
                    'Router or modem problems',
                    'ISP connectivity issues',
                    'Firewall or security software blocking connections',
                    'DNS configuration problems'
                ],
                'fixes': [
                    'Restart network adapter',
                    'Reset TCP/IP stack',
                    'Update network drivers',
                    'Check router and modem connections',
                    'Run Windows Network Troubleshooter',
                    'Flush DNS cache'
                ],
                'confidence': 'low',
                'category': 'network'
            }

        except Exception as e:
            return {
                'error': f'Analysis failed: {str(e)}',
                'code': code,
                'category': 'network'
            }

    def analyze_log_file(self, file_path: str) -> Dict:
        """Analyze a log file for network error information"""
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read().upper()

            # Look for network error codes and patterns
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
                    'error': 'No network error codes found in the log file',
                    'log_file': os.path.basename(file_path),
                    'suggestion': 'Make sure the file contains network diagnostic or error information',
                    'category': 'network'
                }

        except FileNotFoundError:
            return {'error': f'File not found: {file_path}', 'category': 'network'}
        except Exception as e:
            return {'error': f'Error reading file: {str(e)}', 'category': 'network'}

    def chat_query(self, message: str) -> Dict:
        """Handle chat-like queries about network issues"""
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
                    'category': 'network'
                }

            # Handle general questions
            response = self.handle_general_query(message.lower())
            return {
                'type': 'chat',
                'response': response,
                'category': 'network'
            }

        except Exception as e:
            return {
                'type': 'chat',
                'response': f"Sorry, I encountered an error: {str(e)}",
                'category': 'network'
            }

    def normalize_error_code(self, code: str) -> str:
        """Normalize network error code format"""
        code = code.upper().strip()

        # Check if it's already a known code
        if code in self.network_database:
            return code

        # Try to find by name
        for error_code, data in self.network_database.items():
            if data['name'].upper() == code:
                return error_code

        return code

    def fuzzy_match_by_name(self, query: str) -> Optional[Dict]:
        """Try to match error code by partial name matching"""
        query_upper = query.upper()

        for code, data in self.network_database.items():
            name_upper = data['name'].upper()

            # Check if query is contained in name or vice versa
            if query_upper in name_upper or name_upper in query_upper:
                result = data.copy()
                result['code'] = code
                result['confidence'] = 'medium'
                result['category'] = 'network'
                return result

        return None

    def extract_error_codes(self, text: str) -> List[str]:
        """Extract network error codes from text"""
        codes = []

        # Look for known error names and codes
        for code, data in self.network_database.items():
            if code.upper() in text or data['name'].upper() in text:
                codes.append(code)

        # Look for common network error patterns
        patterns = [
            r'DNS_PROBE_FINISHED_NO_INTERNET',
            r'ERR_NETWORK_CHANGED',
            r'DEFAULT_GATEWAY_NOT_AVAILABLE',
            r'DNS.*PROBE',
            r'NETWORK.*CHANGED',
            r'GATEWAY.*NOT.*AVAILABLE',
            r'CONNECTION.*TIMEOUT',
            r'NO.*INTERNET'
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
            'ip_address': r'(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})',
            'dns_server': r'DNS.*SERVER:\s*(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})',
            'adapter': r'ADAPTER:\s*([A-Z0-9_\s]+)',
            'timestamp': r'(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})',
            'error_count': r'ERROR.*COUNT:\s*(\d+)',
            'ping_time': r'TIME[<=]\s*(\d+)MS'
        }

        for key, pattern in patterns.items():
            matches = re.findall(pattern, content)
            if matches:
                context[key] = list(set(matches))[:5]  # Limit to 5 matches

        return context

    def handle_general_query(self, message: str) -> str:
        """Handle general network-related questions"""
        keywords = {
            'no internet': "No internet connection can be caused by DNS issues, router problems, or ISP outages. Try restarting your router and checking DNS settings.",
            'dns': "DNS issues prevent domain name resolution. Try changing to Google DNS (8.8.8.8) or Cloudflare DNS (1.1.1.1).",
            'slow internet': "Slow internet can be caused by network congestion, outdated drivers, or ISP throttling. Check your connection speed and update network drivers.",
            'wifi problems': "WiFi issues can be resolved by restarting the wireless adapter, updating drivers, or moving closer to the router.",
            'network troubleshoot': "Use Windows Network Troubleshooter, check cable connections, restart network equipment, and verify network settings."
        }

        for keyword, response in keywords.items():
            if keyword in message:
                return response

        return "I can help you analyze network connectivity issues. Please provide an error code or describe your specific network problem."

    def get_statistics(self) -> Dict:
        """Get statistics about the database"""
        return {
            'total_codes': len(self.network_database),
            'categories': self.categorize_errors(),
            'most_common': self.get_most_common_errors()
        }

    def categorize_errors(self) -> Dict:
        """Categorize errors by type"""
        categories = {
            'dns': 0,
            'connection': 0,
            'gateway': 0,
            'adapter': 0,
            'other': 0
        }

        for data in self.network_database.values():
            name = data['name'].lower()
            if 'dns' in name:
                categories['dns'] += 1
            elif 'connection' in name or 'internet' in name:
                categories['connection'] += 1
            elif 'gateway' in name:
                categories['gateway'] += 1
            elif 'adapter' in name or 'network' in name:
                categories['adapter'] += 1
            else:
                categories['other'] += 1

        return categories

    def get_most_common_errors(self) -> List[str]:
        """Get list of most common network errors"""
        common_codes = [
            'DNS_PROBE_FINISHED_NO_INTERNET',
            'ERR_NETWORK_CHANGED',
            'DEFAULT_GATEWAY_NOT_AVAILABLE'
        ]

        return [self.network_database.get(code, {}).get('name', code) for code in common_codes if
                code in self.network_database]
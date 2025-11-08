import json
import re
import os
import asyncio
from typing import Dict, List, Optional, Union


class BSODAnalyzer:
    def __init__(self, database_file: str = "bsod_database.json"):
        self.database_file = database_file
        print(f"🔍 Initializing BSOD Analyzer with database: {database_file}")

        # Load database with debugging
        self.bsod_database = self.load_database()
        print(f"📊 Database loaded with {len(self.bsod_database)} entries")

        # Print available codes for debugging
        if self.bsod_database:
            print("🗂️ Available STOP codes in database:")
            for code in sorted(list(self.bsod_database.keys())[:10]):  # Show first 10
                name = self.bsod_database[code].get('name', 'Unknown')
                print(f"   {code} -> {name}")
            if len(self.bsod_database) > 10:
                print(f"   ... and {len(self.bsod_database) - 10} more")

        # Initialize AI chat handler
        try:
            from aichat import AIChatHandler
            self.ai_handler = AIChatHandler(database_file)
            self.ai_enabled = True
            print("🤖 AI handler initialized successfully")
        except Exception as e:
            print(f"⚠️ AI handler initialization failed: {e}")
            self.ai_enabled = False
            self.ai_handler = None

    def load_database(self) -> Dict:
        """Load BSOD database from JSON file with debugging"""
        try:
            if not os.path.exists(self.database_file):
                print(f"❌ Database file {self.database_file} not found!")
                print(f"📁 Current directory: {os.getcwd()}")
                print(f"📁 Files in current directory: {os.listdir('.')}")
                return {}

            print(f"📖 Reading database file: {self.database_file}")
            with open(self.database_file, 'r', encoding='utf-8') as f:
                data = json.load(f)

            print(f"✅ Successfully loaded {len(data)} entries from database")
            return data

        except json.JSONDecodeError as e:
            print(f"❌ JSON decode error in database file: {e}")
            return {}
        except Exception as e:
            print(f"❌ Error loading database: {e}")
            return {}

    def save_database(self) -> bool:
        """Save the current database to file"""
        try:
            print(f"💾 Saving database with {len(self.bsod_database)} entries to {self.database_file}")

            # Create backup of existing database
            if os.path.exists(self.database_file):
                backup_file = f"{self.database_file}.backup"
                with open(self.database_file, 'r', encoding='utf-8') as src:
                    with open(backup_file, 'w', encoding='utf-8') as dst:
                        dst.write(src.read())
                print(f"📋 Created backup: {backup_file}")

            # Save updated database
            with open(self.database_file, 'w', encoding='utf-8') as f:
                json.dump(self.bsod_database, f, indent=2, ensure_ascii=False)

            print(f"✅ Database saved successfully")
            return True

        except Exception as e:
            print(f"❌ Error saving database: {e}")
            return False

    def parse_ai_response_to_database_entry(self, ai_response: str, error_code: str) -> Optional[Dict]:
        """Parse AI response and convert to database entry format"""
        try:
            print(f"🔍 Parsing AI response for {error_code}")

            # Initialize entry with defaults
            entry = {
                "name": "UNKNOWN_ERROR",
                "description": "AI-generated description not available",
                "category": "system",
                "causes": [],
                "fixes": [],
                "severity": "moderate",
                "frequency": "unknown"
            }

            # Extract error name (look for common patterns)
            name_patterns = [
                r"(?:Error Name|Name|Title):\s*([A-Z_][A-Z0-9_]*)",
                r"^([A-Z_][A-Z0-9_]*)\s*[-:]",
                r"This error is called\s*([A-Z_][A-Z0-9_]*)",
                r"known as\s*([A-Z_][A-Z0-9_]*)"
            ]

            for pattern in name_patterns:
                match = re.search(pattern, ai_response, re.IGNORECASE | re.MULTILINE)
                if match:
                    entry["name"] = match.group(1).upper()
                    print(f"📝 Extracted name: {entry['name']}")
                    break

            # Extract description (look for description sections)
            desc_patterns = [
                r"(?:Description|What it means|Error Analysis)[:\s]*\n?([^\n]+(?:\n[^\n#•\-\d]+)*)",
                r"This error (?:indicates|means|occurs when)\s+([^.]+\.)",
                r"^([^#•\-\d\n]+(?:\n[^#•\-\d\n]+)*)"
            ]

            for pattern in desc_patterns:
                match = re.search(pattern, ai_response, re.IGNORECASE | re.MULTILINE)
                if match:
                    desc = match.group(1).strip()
                    if len(desc) > 20:  # Ensure it's substantial
                        entry["description"] = desc
                        print(f"📝 Extracted description: {desc[:100]}...")
                        break

            # Extract causes (look for bullet points or numbered lists)
            causes_section = self.extract_list_section(ai_response,
                                                       ["causes", "possible causes", "common causes", "why", "reasons"])
            if causes_section:
                entry["causes"] = causes_section
                print(f"📝 Extracted {len(causes_section)} causes")

            # Extract fixes/solutions
            fixes_section = self.extract_list_section(ai_response,
                                                      ["fixes", "solutions", "steps", "recommendations", "how to fix",
                                                       "troubleshooting"])
            if fixes_section:
                entry["fixes"] = fixes_section
                print(f"📝 Extracted {len(fixes_section)} fixes")

            # Determine category based on content
            content_lower = ai_response.lower()
            if any(word in content_lower for word in ["memory", "ram", "page"]):
                entry["category"] = "memory"
            elif any(word in content_lower for word in ["driver", "device"]):
                entry["category"] = "driver"
            elif any(word in content_lower for word in ["disk", "storage", "boot", "volume"]):
                entry["category"] = "disk"
            elif any(word in content_lower for word in ["hardware", "cpu", "gpu"]):
                entry["category"] = "hardware"

            # Determine severity based on content
            if any(word in content_lower for word in ["critical", "severe", "fatal", "serious"]):
                entry["severity"] = "critical"
            elif any(word in content_lower for word in ["high", "major", "important"]):
                entry["severity"] = "high"
            elif any(word in content_lower for word in ["low", "minor", "simple"]):
                entry["severity"] = "low"

            print(f"✅ Successfully parsed AI response into database entry")
            return entry

        except Exception as e:
            print(f"❌ Error parsing AI response: {e}")
            return None

    def extract_list_section(self, text: str, section_keywords: List[str]) -> List[str]:
        """Extract list items from a section of text"""
        items = []

        # Find the section
        section_start = -1
        for keyword in section_keywords:
            pattern = rf"(?:^|\n).*{keyword}.*[:\n]"
            match = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
            if match:
                section_start = match.end()
                break

        if section_start == -1:
            return items

        # Extract text after the section header
        section_text = text[section_start:]

        # Find the end of the section (next header or end of text)
        next_section = re.search(r'\n\s*(?:##|###|\*\*[A-Z])', section_text)
        if next_section:
            section_text = section_text[:next_section.start()]

        # Extract list items (bullets, numbers, dashes)
        patterns = [
            r'(?:^|\n)\s*[•\-\*]\s*([^\n]+)',
            r'(?:^|\n)\s*\d+\.\s*([^\n]+)',
            r'(?:^|\n)\s*[a-zA-Z]\.\s*([^\n]+)'
        ]

        for pattern in patterns:
            matches = re.findall(pattern, section_text, re.MULTILINE)
            for match in matches:
                item = match.strip()
                if len(item) > 10 and item not in items:  # Avoid duplicates and too short items
                    items.append(item)

        return items[:10]  # Limit to 10 items

    async def add_error_to_database_from_ai(self, error_code: str) -> Dict:
        """Get AI analysis and add new error to database"""
        print(f"🤖 Starting AI database expansion for: {error_code}")

        try:
            # Get AI analysis
            print("🤖 Requesting AI analysis...")
            ai_result = await self.ai_handler.analyze_error_with_ai(error_code)
            print(f"🤖 AI result keys: {list(ai_result.keys())}")

            if 'ai_analysis' not in ai_result:
                print("❌ No AI analysis received")
                print(f"AI result: {ai_result}")
                return self.get_unknown_error_info(error_code)

            print(f"🤖 AI analysis length: {len(ai_result['ai_analysis'])} characters")
            print(f"🤖 AI analysis preview: {ai_result['ai_analysis'][:200]}...")

            # Parse AI response into database format
            print("🔍 Parsing AI response...")
            database_entry = self.parse_ai_response_to_database_entry(
                ai_result['ai_analysis'], error_code
            )

            if not database_entry:
                print("❌ Failed to parse AI response into database entry")
                return self.get_unknown_error_info(error_code)

            print(f"✅ Parsed database entry: {database_entry['name']}")
            print(f"   - Description: {database_entry['description'][:100]}...")
            print(f"   - Causes: {len(database_entry['causes'])} items")
            print(f"   - Fixes: {len(database_entry['fixes'])} items")

            # Add metadata about AI generation
            database_entry.update({
                "ai_generated": True,
                "ai_generated_date": ai_result.get('timestamp', ''),
                "source": "ai_analysis"
            })

            # Normalize the error code
            normalized_code = self.normalize_stop_code(error_code)
            print(f"🔧 Adding to database with key: {normalized_code}")

            # Add to database
            self.bsod_database[normalized_code] = database_entry
            print(f"✅ Added new entry to database: {normalized_code} -> {database_entry['name']}")
            print(f"📊 Database now has {len(self.bsod_database)} entries")

            # Save database
            print("💾 Saving database...")
            if self.save_database():
                print(f"💾 Database updated and saved successfully")
            else:
                print(f"⚠️ Database updated but save failed")

            # Return the analysis result with database info
            result = database_entry.copy()
            result.update({
                'code': normalized_code,
                'confidence': 'medium',
                'source': 'ai_generated',
                'category': 'bsod',
                'ai_enhanced': True,
                'ai_analysis': ai_result['ai_analysis'],
                'ai_timestamp': ai_result.get('timestamp', ''),
                'newly_added': True
            })

            self.ensure_required_fields(result)
            print(f"✅ Returning result with newly_added=True")
            return result

        except Exception as e:
            print(f"❌ Error adding to database from AI: {e}")
            import traceback
            traceback.print_exc()
            return self.get_unknown_error_info(error_code)

    def add_error_to_database_from_ai_sync(self, error_code: str) -> Dict:
        """Synchronous wrapper for add_error_to_database_from_ai"""
        if not self.ai_enabled or not self.ai_handler:
            print("❌ AI handler not available for database expansion")
            return self.get_unknown_error_info(error_code)

        try:
            print(f"🤖 Getting AI analysis for new error code: {error_code}")

            # Create and run event loop
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

            try:
                result = loop.run_until_complete(self.add_error_to_database_from_ai(error_code))
                return result
            finally:
                loop.close()

        except Exception as e:
            print(f"❌ Error in sync wrapper: {e}")
            import traceback
            traceback.print_exc()
            return self.get_unknown_error_info(error_code)

    def analyze_stop_code(self, code: str) -> Dict:
        """Enhanced STOP code analysis with automatic database expansion"""
        print(f"\n🔍 Analyzing STOP code: '{code}'")

        try:
            # Normalize the code
            normalized_code = self.normalize_stop_code(code)
            print(f"🔧 Normalized code: '{normalized_code}'")

            # Check if code exists in database
            print(f"🗂️ Checking database for code: '{normalized_code}'")
            print(f"📊 Database has {len(self.bsod_database)} total entries")

            if normalized_code in self.bsod_database:
                print(f"✅ Found exact match in database!")
                result = self.bsod_database[normalized_code].copy()
                result['code'] = normalized_code
                result['confidence'] = 'high'
                result['source'] = 'database'
                result['category'] = 'bsod'

                # Ensure all required fields exist
                self.ensure_required_fields(result)

                print(f"📋 Result: {result.get('name', 'Unknown')} - {len(result.get('fixes', []))} fixes available")

                # Try AI enhancement if available
                if self.ai_enabled and self.ai_handler:
                    try:
                        print("🤖 Attempting AI enhancement...")
                        loop = asyncio.new_event_loop()
                        asyncio.set_event_loop(loop)
                        ai_result = loop.run_until_complete(
                            self.ai_handler.analyze_error_with_ai(code)
                        )
                        loop.close()

                        if 'ai_analysis' in ai_result:
                            result['ai_enhanced'] = True
                            result['ai_analysis'] = ai_result['ai_analysis']
                            result['ai_timestamp'] = ai_result['timestamp']
                            result['conversational'] = ai_result.get('conversational', False)
                            print("✅ AI enhancement successful")

                    except Exception as e:
                        result['ai_error'] = f"AI enhancement failed: {str(e)}"
                        print(f"⚠️ AI enhancement error: {e}")

                return result
            else:
                print(f"❌ No exact match found for '{normalized_code}'")
                print("🔍 Available codes in database:")
                for db_code in sorted(list(self.bsod_database.keys())[:5]):
                    print(f"   {db_code}")

                # Try fuzzy matching first
                print("🔍 Attempting fuzzy matching...")
                fuzzy_result = self.fuzzy_match_by_name(code)
                if fuzzy_result:
                    print(f"✅ Fuzzy match found: {fuzzy_result.get('name', 'Unknown')}")
                    fuzzy_result['category'] = 'bsod'
                    return fuzzy_result

                print("❌ No fuzzy match found either")

                # NEW: Try to add to database using AI
                print(f"🤖 AI enabled: {self.ai_enabled}")
                print(f"🤖 AI handler available: {self.ai_handler is not None}")

                if self.ai_enabled and self.ai_handler:
                    print("🤖 Attempting to add new error to database using AI...")
                    try:
                        # Call the sync wrapper method instead
                        ai_generated_result = self.add_error_to_database_from_ai_sync(normalized_code)

                        if ai_generated_result and ai_generated_result.get('newly_added'):
                            print("✅ Successfully added new error to database!")
                            return ai_generated_result
                        else:
                            print("⚠️ AI analysis completed but entry was not added to database")
                            print(f"Result keys: {list(ai_generated_result.keys()) if ai_generated_result else 'None'}")

                    except Exception as e:
                        print(f"❌ Error during AI database expansion: {e}")
                        import traceback
                        traceback.print_exc()
                else:
                    print("❌ AI not available for database expansion")

                # Fallback to unknown error info
                print("📝 Returning unknown error info as fallback")
                return self.get_unknown_error_info(code)

        except Exception as e:
            print(f"❌ Analysis failed with exception: {e}")
            import traceback
            traceback.print_exc()
            return {
                'error': f'Analysis failed: {str(e)}',
                'code': code,
                'category': 'bsod'
            }

    def normalize_stop_code(self, code: str) -> str:
        """Normalize STOP code format with debugging"""
        original_code = code
        code = code.upper().strip()

        print(f"🔧 Normalizing: '{original_code}' -> '{code}'")

        # If it's already in 0X format, return as is
        if code.startswith('0X'):
            print(f"✅ Already in 0X format: {code}")
            return code

        # If it starts with 0x (lowercase), convert to uppercase
        if code.startswith('0x'):
            result = '0X' + code[2:]
            print(f"🔧 Converted 0x to 0X: {result}")
            return result

        # If it's just hex digits, add 0X prefix
        if re.match(r'^[0-9A-F]{8}$', code):
            result = f'0X{code}'
            print(f"🔧 Added 0X prefix: {result}")
            return result

        # If it's a name, try to find corresponding code
        print(f"🔍 Searching for name match: '{code}'")
        for stop_code, data in self.bsod_database.items():
            if data.get('name', '').upper() == code:
                print(f"✅ Found name match: {code} -> {stop_code}")
                return stop_code

        print(f"⚠️ No normalization applied, returning: {code}")
        return code

    def ensure_required_fields(self, result: Dict) -> None:
        """Ensure all required fields exist in the result"""
        if 'causes' not in result:
            result['causes'] = []
        if 'fixes' not in result:
            result['fixes'] = []
        if 'name' not in result:
            result['name'] = 'UNKNOWN_ERROR'
        if 'description' not in result:
            result['description'] = 'No description available'

    def get_unknown_error_info(self, code: str) -> Dict:
        """Return unknown error information"""
        print(f"📝 Generating unknown error info for: {code}")
        return {
            'code': code,
            'name': 'UNKNOWN_ERROR',
            'description': f'Unknown STOP code: {code}. This may be a rare or hardware-specific error that\'s not in our database yet.',
            'category': 'bsod',
            'causes': [
                'Rare or undocumented STOP code',
                'Hardware-specific error',
                'Corrupt system files',
                'Driver compatibility issues',
                'Recent hardware or software changes'
            ],
            'fixes': [
                'Search Microsoft Knowledge Base for this specific code',
                'Check Windows Event Viewer for additional details',
                'Update all system drivers, especially graphics and storage',
                'Run System File Checker (sfc /scannow)',
                'Run Windows Memory Diagnostic',
                'Check for recent hardware or software changes',
                'Consider hardware diagnostics if problem persists',
                'Contact technical support with the specific error code'
            ],
            'confidence': 'low',
            'source': 'fallback'
        }

    def fuzzy_match_by_name(self, query: str) -> Optional[Dict]:
        """Try to match STOP code by partial name matching"""
        query_upper = query.upper()
        print(f"🔍 Fuzzy matching for: '{query_upper}'")

        for code, data in self.bsod_database.items():
            name_upper = data.get('name', '').upper()

            # Check if query is contained in name or vice versa
            if query_upper in name_upper or name_upper in query_upper:
                print(f"✅ Fuzzy match found: '{query_upper}' matches '{name_upper}' ({code})")
                result = data.copy()
                result['code'] = code
                result['confidence'] = 'medium'
                result['source'] = 'fuzzy_match'
                result['category'] = 'bsod'
                self.ensure_required_fields(result)
                return result

        print("❌ No fuzzy match found")
        return None

    def chat_query(self, message: str, context: Dict = None) -> Dict:
        """Enhanced chat query with natural AI conversation"""
        print(f"💬 Processing chat query: '{message[:50]}...'")

        try:
            if self.ai_enabled and self.ai_handler:
                print("🤖 Using AI for chat response")
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                ai_response = loop.run_until_complete(
                    self.ai_handler.get_ai_response(message, context)
                )
                loop.close()
                return ai_response
            else:
                print("💬 Using basic chat handling (AI not available)")
                return self.basic_chat_query(message)

        except Exception as e:
            print(f"❌ Chat query failed: {e}")
            return {
                'type': 'chat',
                'response': f"I'm sorry, I'm having some technical difficulties right now. Could you try asking again? (Error: {str(e)})",
                'error': str(e),
                'conversational': True
            }

    def basic_chat_query(self, message: str) -> Dict:
        """Basic chat query without AI (fallback)"""
        # Extract potential STOP codes from the message
        codes = self.extract_stop_codes(message.upper())
        print(f"🔍 Extracted codes from message: {codes}")

        if codes:
            # Analyze the first found code
            result = self.analyze_stop_code(codes[0])

            # Create a friendly response
            response = f"I found information about **{result.get('name', 'Unknown Error')}** (Code: {result.get('code', 'N/A')})!\n\n"

            if result.get('description'):
                response += f"**What it means:** {result.get('description')}\n\n"

            if result.get('fixes'):
                response += "**Here are the top solutions to try:**\n"
                for i, fix in enumerate(result.get('fixes', [])[:3], 1):
                    response += f"{i}. {fix}\n"

                if len(result.get('fixes', [])) > 3:
                    response += f"\n*I have {len(result.get('fixes', [])) - 3} more solutions if you need them!*"

            response += "\n\nFeel free to ask me any follow-up questions about this error!"

            return {
                'type': 'chat',
                'response': response,
                'analysis': result,
                'ai_enhanced': False,
                'conversational': True
            }

        # Handle general questions
        response = self.handle_general_query(message.lower())
        return {
            'type': 'chat',
            'response': response,
            'ai_enhanced': False,
            'conversational': True
        }

    def handle_general_query(self, message: str) -> str:
        """Handle general BSOD-related questions"""
        keywords = {
            'blue screen': "A Blue Screen of Death (BSOD) is Windows' way of saying \"Houston, we have a problem!\" 🚨 It's a critical system error that forces a restart to protect your data. The most common causes are driver issues, hardware problems, and corrupted system files. Don't panic though - most BSODs are fixable!",

            'memory': "Memory-related BSODs are pretty common and usually point to faulty RAM. Think of RAM like your computer's short-term memory - if it's corrupted, your system gets confused! 🧠 I'd recommend running Windows Memory Diagnostic or the more thorough MemTest86 to check your memory modules.",

            'help': f"I'm here to help you solve computer problems! 😊 I have access to {len(self.bsod_database)} BSOD error codes in my database. You can ask me about specific error codes (like 0x0000001A), general troubleshooting questions, or upload log files for analysis. What's troubling your computer today?"
        }

        for keyword, response in keywords.items():
            if keyword in message:
                return response

        return f"I'm here to help with your computer problems! 😊 I have {len(self.bsod_database)} BSOD error codes in my database. You can ask me about specific codes (like 0x0000001A), general troubleshooting questions, or describe what's happening with your computer. What's going on with your system?"

    def extract_stop_codes(self, text: str) -> List[str]:
        """Extract STOP codes from text"""
        codes = []

        # Pattern for 0x format (case insensitive)
        hex_pattern = r'0[xX][0-9A-Fa-f]{8}'
        hex_matches = re.findall(hex_pattern, text)
        codes.extend([match.upper().replace('0x', '0X') for match in hex_matches])

        # Pattern for known error names
        for code, data in self.bsod_database.items():
            if data.get('name', '').upper() in text:
                codes.append(code)

        return list(set(codes))  # Remove duplicates

    def analyze_log_file(self, file_path: str) -> Dict:
        """Analyze a log file for BSOD information"""
        print(f"📁 Analyzing log file: {file_path}")

        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read().upper()

            # Look for STOP codes in various formats
            stop_codes = self.extract_stop_codes(content)
            print(f"🔍 Found STOP codes in log: {stop_codes}")

            if stop_codes:
                # Analyze the first found STOP code
                primary_code = stop_codes[0]
                result = self.analyze_stop_code(primary_code)

                # Add additional information about the log file
                result['log_file'] = os.path.basename(file_path)
                result['additional_codes'] = stop_codes[1:] if len(stop_codes) > 1 else []

                # Extract additional context from log
                context = self.extract_log_context(content, primary_code)
                if context:
                    result['log_context'] = context

                # Ensure category is set
                if 'category' not in result:
                    result['category'] = 'bsod'

                return result
            else:
                return {
                    'error': 'No STOP codes found in the log file',
                    'log_file': os.path.basename(file_path),
                    'suggestion': 'Make sure the file contains crash dump information or BSOD details. The file might be a different type of log.',
                    'category': 'bsod'
                }

        except FileNotFoundError:
            return {
                'error': f'File not found: {file_path}',
                'category': 'bsod'
            }
        except Exception as e:
            return {
                'error': f'Error reading file: {str(e)}',
                'category': 'bsod'
            }

    def extract_log_context(self, content: str, stop_code: str) -> Dict:
        """Extract additional context from log file"""
        context = {}

        # Look for common patterns
        patterns = {
            'driver': r'(\w+\.SYS)',
            'address': r'(0X[0-9A-F]{8,16})',
            'timestamp': r'(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})',
            'process': r'PROCESS_NAME:\s*(\w+\.EXE)'
        }

        for key, pattern in patterns.items():
            matches = re.findall(pattern, content)
            if matches:
                context[key] = list(set(matches))[:5]  # Limit to 5 matches

        return context

    def get_ai_status(self) -> Dict:
        """Get AI integration status"""
        return {
            'ai_enabled': self.ai_enabled,
            'ai_handler_available': self.ai_handler is not None,
            'database_entries': len(self.bsod_database)
        }

    def test_database_access(self) -> Dict:
        """Test database access and return diagnostic info"""
        return {
            'database_file': self.database_file,
            'database_exists': os.path.exists(self.database_file),
            'database_entries': len(self.bsod_database),
            'sample_codes': list(self.bsod_database.keys())[:5],
            'working_directory': os.getcwd(),
            'files_in_directory': [f for f in os.listdir('.') if f.endswith('.json')]
        }

    def get_database_stats(self) -> Dict:
        """Get statistics about the database"""
        stats = {
            'total_entries': len(self.bsod_database),
            'ai_generated_entries': 0,
            'categories': {},
            'severity_levels': {},
            'recent_additions': []
        }

        for code, data in self.bsod_database.items():
            # Count AI generated entries
            if data.get('ai_generated', False):
                stats['ai_generated_entries'] += 1
                if data.get('ai_generated_date'):
                    stats['recent_additions'].append({
                        'code': code,
                        'name': data.get('name', 'Unknown'),
                        'date': data.get('ai_generated_date')
                    })

            # Count categories
            category = data.get('category', 'unknown')
            stats['categories'][category] = stats['categories'].get(category, 0) + 1

            # Count severity levels
            severity = data.get('severity', 'unknown')
            stats['severity_levels'][severity] = stats['severity_levels'].get(severity, 0) + 1

        # Sort recent additions by date (most recent first)
        stats['recent_additions'].sort(key=lambda x: x.get('date', ''), reverse=True)
        stats['recent_additions'] = stats['recent_additions'][:10]  # Keep only last 10

        return stats

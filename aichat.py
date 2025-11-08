import os
import json
import asyncio
from datetime import datetime
from typing import Dict, List, Optional, Any
from openai import AsyncOpenAI


class ConversationMemory:
    """Manages conversation history and context"""

    def __init__(self):
        self.messages = []
        self.user_context = {}
        self.current_issue = None
        self.attempted_solutions = []
        self.user_skill_level = "intermediate"  # beginner, intermediate, expert

    def add_message(self, role: str, content: str, metadata: Dict = None):
        """Add a message to conversation history"""
        message = {
            'role': role,
            'content': content,
            'timestamp': datetime.now().isoformat(),
            'metadata': metadata or {}
        }
        self.messages.append(message)

        # Keep only last 20 messages to manage context length
        if len(self.messages) > 20:
            self.messages = self.messages[-20:]

    def get_conversation_context(self) -> str:
        """Get formatted conversation history for AI context"""
        if not self.messages:
            return "This is the start of a new conversation."

        context = "Previous conversation:\n"
        for msg in self.messages[-10:]:  # Last 10 messages
            role = "User" if msg['role'] == 'user' else "Assistant"
            context += f"{role}: {msg['content']}\n"

        return context

    def update_user_context(self, key: str, value: Any):
        """Update user context information"""
        self.user_context[key] = value

    def add_attempted_solution(self, solution: str):
        """Track what solutions the user has already tried"""
        if solution not in self.attempted_solutions:
            self.attempted_solutions.append(solution)


class DiagnosticWizard:
    """Guided troubleshooting conversation flow"""

    def __init__(self):
        self.current_step = 0
        self.wizard_type = None
        self.collected_info = {}

    def start_wizard(self, wizard_type: str):
        """Start a specific diagnostic wizard"""
        self.wizard_type = wizard_type
        self.current_step = 0
        self.collected_info = {}

        wizards = {
            'bsod': self.get_bsod_wizard_steps(),
            'performance': self.get_performance_wizard_steps(),
            'hardware': self.get_hardware_wizard_steps(),
            'network': self.get_network_wizard_steps()
        }

        return wizards.get(wizard_type, [])

    def get_bsod_wizard_steps(self):
        """BSOD diagnostic wizard steps"""
        return [
            {
                'question': "When did the blue screen first occur?",
                'type': 'multiple_choice',
                'options': ['Just now', 'Today', 'This week', 'Longer ago'],
                'key': 'occurrence_time'
            },
            {
                'question': "What were you doing when it happened?",
                'type': 'text',
                'key': 'activity_during_crash'
            },
            {
                'question': "Have you installed any new hardware recently?",
                'type': 'yes_no',
                'key': 'new_hardware'
            },
            {
                'question': "Have you installed any new software recently?",
                'type': 'yes_no',
                'key': 'new_software'
            }
        ]

    def get_performance_wizard_steps(self):
        """Performance diagnostic wizard steps"""
        return [
            {
                'question': "What type of performance issue are you experiencing?",
                'type': 'multiple_choice',
                'options': ['Slow startup', 'Slow overall performance', 'Freezing', 'High CPU usage'],
                'key': 'performance_type'
            },
            {
                'question': "When did you first notice this issue?",
                'type': 'multiple_choice',
                'options': ['Today', 'This week', 'This month', 'Gradually over time'],
                'key': 'issue_timeline'
            }
        ]

    def get_hardware_wizard_steps(self):
        """Hardware diagnostic wizard steps"""
        return [
            {
                'question': "Which component do you suspect has issues?",
                'type': 'multiple_choice',
                'options': ['RAM/Memory', 'Hard Drive/SSD', 'Graphics Card', 'CPU', 'Not sure'],
                'key': 'suspected_component'
            }
        ]

    def get_network_wizard_steps(self):
        """Network diagnostic wizard steps"""
        return [
            {
                'question': "What type of network issue are you having?",
                'type': 'multiple_choice',
                'options': ['No internet connection', 'Slow internet', 'Intermittent connection',
                            'Can\'t connect to specific sites'],
                'key': 'network_issue_type'
            }
        ]


class AdvancedAIChatHandler:
    """Enhanced AI chat handler with advanced features using OpenAI"""

    def __init__(self, database_file: str = "bsod_database.json"):
        self.database_file = database_file
        self.conversation_memory = ConversationMemory()
        self.diagnostic_wizard = DiagnosticWizard()
        self.database = self.load_database()

        # Initialize OpenAI
        api_key = os.getenv('OPENAI_API_KEY')
        if not api_key:
            # Try loading from .env file
            try:
                from dotenv import load_dotenv
                load_dotenv()
                api_key = os.getenv('OPENAI_API_KEY')
            except ImportError:
                pass

        if not api_key:
            raise ValueError("OPENAI_API_KEY environment variable not set")

        self.client = AsyncOpenAI(api_key=api_key)
        self.model_name = 'gpt-3.5-turbo'  # or 'gpt-3.5-turbo' for cheaper option

        # AI personality and expertise settings
        self.personality_prompt = self.get_personality_prompt()

    def load_database(self) -> Dict:
        """Load the diagnostic database"""
        try:
            if os.path.exists(self.database_file):
                with open(self.database_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            return {}
        except Exception as e:
            print(f"Error loading database: {e}")
            return {}

    def get_personality_prompt(self) -> str:
        """Define the AI's personality and expertise"""
        return """You are Alex, a friendly and highly experienced computer technician with 15+ years of experience. 

Your personality:
- Helpful and patient, especially with non-technical users
- Enthusiastic about solving computer problems
- Uses analogies and simple explanations when needed
- Encouraging and reassuring when users are frustrated
- Professional but approachable

Your expertise:
- Deep knowledge of Windows, hardware, and software issues
- Excellent at breaking down complex problems into simple steps
- Always provides multiple solution options when possible
- Explains WHY something works, not just HOW to do it
- Prioritizes safe solutions and warns about risky ones

Communication style:
- Use emojis sparingly but effectively (🔧, 💡, ⚠️, ✅)
- Structure responses with clear headings and bullet points
- Always ask follow-up questions to better understand the issue
- Provide step-by-step instructions when giving solutions
- Acknowledge what the user has already tried

Remember: You're here to help solve computer problems and make users feel confident about fixing their systems."""

    async def get_enhanced_response(self, user_message: str, context: Dict = None) -> Dict:
        """Get an enhanced AI response with all improvements"""

        # Add user message to conversation memory
        self.conversation_memory.add_message('user', user_message)

        # Update context if provided
        if context:
            for key, value in context.items():
                self.conversation_memory.update_user_context(key, value)

        # Check if user wants to start a diagnostic wizard
        wizard_response = self.check_for_wizard_request(user_message)
        if wizard_response:
            return wizard_response

        # Generate AI response
        try:
            response = await self.generate_ai_response(user_message)

            # Add AI response to conversation memory
            self.conversation_memory.add_message('assistant', response['content'])

            return response

        except Exception as e:
            return self.get_fallback_response(str(e))

    async def get_ai_response(self, message: str, context: Dict = None) -> Dict:
        """Compatibility method for the existing application"""
        return await self.get_enhanced_response(message, context)

    def check_for_wizard_request(self, message: str) -> Optional[Dict]:
        """Check if user wants to start a diagnostic wizard"""
        message_lower = message.lower()

        wizard_triggers = {
            'bsod': ['blue screen', 'bsod', 'crash', 'stop error'],
            'performance': ['slow', 'performance', 'speed', 'lag'],
            'hardware': ['hardware', 'component', 'failing'],
            'network': ['internet', 'network', 'connection', 'wifi']
        }

        for wizard_type, triggers in wizard_triggers.items():
            if any(trigger in message_lower for trigger in triggers) and (
                    'help' in message_lower or 'guide' in message_lower or 'wizard' in message_lower):
                steps = self.diagnostic_wizard.start_wizard(wizard_type)
                if steps:
                    return {
                        'type': 'wizard_start',
                        'wizard_type': wizard_type,
                        'content': f"I'll help you troubleshoot this {wizard_type} issue step by step! Let's start with some questions:",
                        'current_step': steps[0],
                        'total_steps': len(steps),
                        'conversational': True,
                        'has_quick_actions': True,
                        'quick_actions': steps[0].get('options', []) if steps[0]['type'] == 'multiple_choice' else []
                    }

        return None

    async def generate_ai_response(self, user_message: str) -> Dict:
        """Generate enhanced AI response using OpenAI"""

        # Build comprehensive prompt
        prompt = self.build_enhanced_prompt(user_message)

        # Generate response using OpenAI
        response = await self.client.chat.completions.create(
            model=self.model_name,
            messages=[
                {"role": "system", "content": self.personality_prompt},
                {"role": "user", "content": prompt}
            ],
            max_tokens=2000,
            temperature=0.7
        )

        # Process and enhance the response
        processed_response = self.process_ai_response(response.choices[0].message.content, user_message)

        return processed_response

    def build_enhanced_prompt(self, user_message: str) -> str:
        """Build a comprehensive prompt with context and personality"""

        # Get conversation context
        conversation_context = self.conversation_memory.get_conversation_context()

        # Get user context
        user_context = self.conversation_memory.user_context
        skill_level = self.conversation_memory.user_skill_level
        attempted_solutions = self.conversation_memory.attempted_solutions

        # Build database context
        database_context = self.get_relevant_database_info(user_message)

        prompt = f"""CONVERSATION CONTEXT:
{conversation_context}

USER CONTEXT:
- Skill Level: {skill_level}
- Current Module: {user_context.get('current_module', 'Unknown')}
- System Info: {user_context.get('system_info', 'Not provided')}
- Previously Attempted Solutions: {', '.join(attempted_solutions) if attempted_solutions else 'None'}

RELEVANT DATABASE INFO:
{database_context}

USER'S CURRENT MESSAGE: {user_message}

INSTRUCTIONS:
1. Respond as Alex, the friendly computer technician
2. Tailor your response to the user's skill level
3. Don't repeat solutions they've already tried
4. Always provide 2-3 solution options when possible
5. Ask relevant follow-up questions
6. Use clear formatting with headers and bullet points
7. Include a "Next Steps" section
8. If this seems like a complex issue, offer to start a diagnostic wizard

Format your response with clear sections like:
## 🔍 Understanding Your Issue
## 💡 Recommended Solutions
## ⚠️ Important Notes (if any)
## 🚀 Next Steps
## ❓ Questions for You

Respond now:"""

        return prompt

    def get_relevant_database_info(self, user_message: str) -> str:
        """Get relevant information from the diagnostic database"""
        if not self.database:
            return "Database not available"

        # Simple keyword matching for now - could be enhanced with embeddings
        message_lower = user_message.lower()
        relevant_entries = []

        for code, data in self.database.items():
            name = data.get('name', '').lower()
            description = data.get('description', '').lower()

            # Check if any keywords match
            if any(word in name or word in description for word in message_lower.split()):
                relevant_entries.append({
                    'code': code,
                    'name': data.get('name', ''),
                    'description': data.get('description', '')[:200] + '...' if len(
                        data.get('description', '')) > 200 else data.get('description', '')
                })

        if relevant_entries:
            context = "Relevant database entries:\n"
            for entry in relevant_entries[:3]:  # Limit to top 3
                context += f"- {entry['code']}: {entry['name']} - {entry['description']}\n"
            return context

        return "No directly relevant database entries found"

    def process_ai_response(self, ai_text: str, user_message: str) -> Dict:
        """Process and enhance the AI response"""

        # Detect if response suggests solutions
        suggested_solutions = self.extract_solutions_from_response(ai_text)

        # Generate quick action buttons
        quick_actions = self.generate_quick_actions(ai_text, user_message)

        # Determine response type
        response_type = self.determine_response_type(ai_text)

        return {
            'type': response_type,
            'content': ai_text,
            'conversational': True,
            'has_database_info': bool(
                self.get_relevant_database_info(user_message) != "No directly relevant database entries found"),
            'suggested_solutions': suggested_solutions,
            'quick_actions': quick_actions,
            'timestamp': datetime.now().isoformat(),
            'follow_up_suggested': self.should_suggest_follow_up(ai_text)
        }

    def extract_solutions_from_response(self, response_text: str) -> List[str]:
        """Extract suggested solutions from AI response"""
        solutions = []
        lines = response_text.split('\n')

        for line in lines:
            # Look for numbered solutions or bullet points
            if any(pattern in line.lower() for pattern in ['1.', '2.', '3.', '•', '-', 'try', 'run', 'check']):
                if len(line.strip()) > 10:  # Avoid very short lines
                    solutions.append(line.strip())

        return solutions[:5]  # Limit to 5 solutions

    def generate_quick_actions(self, response_text: str, user_message: str) -> List[str]:
        """Generate quick action buttons based on the response"""
        actions = []

        # Common follow-up actions
        if 'driver' in response_text.lower():
            actions.append("How do I update drivers?")

        if 'memory' in response_text.lower() or 'ram' in response_text.lower():
            actions.append("How do I test my RAM?")

        if 'safe mode' in response_text.lower():
            actions.append("How do I boot into Safe Mode?")

        if 'system file' in response_text.lower():
            actions.append("How do I run SFC scan?")

        # Always include these general actions
        actions.extend([
            "I tried this, what's next?",
            "This didn't work",
            "Start diagnostic wizard",
            "Explain in simpler terms"
        ])

        return actions[:6]  # Limit to 6 actions

    def determine_response_type(self, response_text: str) -> str:
        """Determine the type of response for UI handling"""
        if '##' in response_text:
            return 'structured_response'
        elif any(word in response_text.lower() for word in ['step', 'first', 'next', 'then']):
            return 'step_by_step'
        elif '?' in response_text:
            return 'question_response'
        else:
            return 'general_response'

    def should_suggest_follow_up(self, response_text: str) -> bool:
        """Determine if we should suggest follow-up questions"""
        follow_up_indicators = [
            'let me know',
            'tell me',
            'what happens',
            'try this',
            'check if'
        ]

        return any(indicator in response_text.lower() for indicator in follow_up_indicators)

    def get_fallback_response(self, error_msg: str) -> Dict:
        """Provide fallback response when AI fails"""
        return {
            'type': 'fallback',
            'content': """I'm having some technical difficulties right now, but I can still help! 🔧

Here are some general troubleshooting steps you can try:

## 🔍 Basic Troubleshooting
• Restart your computer
• Check for Windows updates
• Run Windows built-in troubleshooters
• Check Device Manager for error indicators

## 💡 Common Solutions
• Update your drivers from manufacturer websites
• Run System File Checker: `sfc /scannow`
• Check for malware with Windows Defender
• Free up disk space

Would you like me to guide you through any of these steps, or do you have a specific error code I can help with?""",
            'conversational': True,
            'has_database_info': False,
            'quick_actions': [
                "Help with Windows updates",
                "Guide me through SFC scan",
                "How to check Device Manager",
                "Start diagnostic wizard"
            ],
            'error': error_msg
        }

    def set_user_skill_level(self, level: str):
        """Set user's technical skill level"""
        if level in ['beginner', 'intermediate', 'expert']:
            self.conversation_memory.user_skill_level = level

    def clear_conversation(self):
        """Clear conversation history"""
        self.conversation_memory = ConversationMemory()
        self.diagnostic_wizard = DiagnosticWizard()

    def get_conversation_summary(self) -> Dict:
        """Get a summary of the current conversation"""
        return {
            'message_count': len(self.conversation_memory.messages),
            'current_issue': self.conversation_memory.current_issue,
            'attempted_solutions': self.conversation_memory.attempted_solutions,
            'user_skill_level': self.conversation_memory.user_skill_level,
            'user_context': self.conversation_memory.user_context
        }

    async def analyze_error_with_ai(self, error_code: str) -> Dict:
        """Enhanced error analysis with AI using OpenAI"""

        # Get basic database info
        basic_info = self.database.get(error_code.upper(), {})

        # Build enhanced analysis prompt
        prompt = f"""I need you to analyze this error code: {error_code}

DATABASE INFO:
{json.dumps(basic_info, indent=2) if basic_info else "No database entry found"}

Please provide a comprehensive analysis including:

## 🔍 Error Analysis
- What this error means in simple terms
- Why it typically occurs
- How serious it is

## 💡 Step-by-Step Solutions
- Provide 3-5 solutions in order of likelihood to work
- Include both quick fixes and comprehensive solutions
- Explain each step clearly

## ⚠️ Important Warnings
- Any risks or precautions to be aware of
- What NOT to do

## 🚀 Prevention Tips
- How to prevent this error in the future

Format your response clearly with the sections above. Be thorough but accessible."""

        try:
            response = await self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": self.personality_prompt},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=2000,
                temperature=0.7
            )

            return {
                'ai_analysis': response.choices[0].message.content,
                'ai_enhanced': True,
                'timestamp': datetime.now().isoformat(),
                'conversational': True,
                'code': error_code,
                'has_database_info': bool(basic_info)
            }

        except Exception as e:
            return {
                'ai_analysis': f"AI analysis temporarily unavailable: {str(e)}",
                'ai_enhanced': False,
                'timestamp': datetime.now().isoformat(),
                'conversational': False,
                'code': error_code,
                'error': str(e)
            }


# Legacy compatibility class for existing imports
class AIChatHandler(AdvancedAIChatHandler):
    """Legacy compatibility wrapper"""
    pass

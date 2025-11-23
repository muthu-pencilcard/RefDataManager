#!/usr/bin/env python3
"""
UNIFIED Enhanced Prompt Generator with Optional LLM Intelligence
Fixed version with proper AI-driven JSON generation

Features:
- AI Mode: Natural language → Direct JSON generation
- Manual Mode: Step-by-step guided entry
- Uses ref_data.json as context
"""

import json
import os
import logging
from datetime import datetime, timezone
from pathlib import Path
import signal
import sys
from typing import Dict, List, Optional, Tuple, Any

# Import Trivia Generator for integration
try:
    from enhanced_trivia_generator import AmplifyDynamoDBUploader
    TRIVIA_GENERATOR_AVAILABLE = True
except ImportError:
    TRIVIA_GENERATOR_AVAILABLE = False


try:
    from openai import OpenAI
except ImportError:
    OpenAI = None

# Visual symbols for better UX
SYMBOLS = {
    'target': '🎯', 'success': '✅', 'error': '❌', 'warning': '⚠️', 'info': 'ℹ️',
    'stats': '📊', 'file': '📄', 'folder': '📂', 'arrow': '→', 'bullet': '•',
    'globe': '🌍', 'academic': '🎓', 'cert': '📜', 'exam': '📝', 'robot': '🤖',
    'brain': '🧠', 'magic': '✨', 'search': '🔍', 'light': '💡', 'gear': '⚙️',
    'check': '✓', 'clock': '⏱️', 'rocket': '🚀'
}

# ISO 639-3 Language Codes
ISO_639_3_LANGUAGES = {
    'english': 'eng', 'tamil': 'tam', 'hindi': 'hin', 'telugu': 'tel',
    'malayalam': 'mal', 'kannada': 'kan', 'korean': 'kor', 'marathi': 'mar',
    'bengali': 'ben', 'spanish': 'spa', 'arabic': 'ara', 'french': 'fre',
    'russian': 'rus', 'urdu': 'urd', 'indonesian': 'ind', 'german': 'deu',
    'japanese': 'jpn', 'punjabi': 'pan', 'gujarati': 'guj'
}

# ISO 3166 Country Codes
ISO_3166_COUNTRIES = {
    'global': 'GBL', 'india': 'IND', 'united-states': 'USA', 'united-kingdom': 'GBR',
    'australia': 'AUS', 'canada': 'CAN', 'pakistan': 'PAK', 'bangladesh': 'BGD',
    'sri-lanka': 'LKA', 'nepal': 'NPL', 'singapore': 'SGP', 'malaysia': 'MYS',
    'indonesia': 'IDN', 'philippines': 'PHL', 'thailand': 'THA', 'vietnam': 'VNM',
    'saudi-arabia': 'SAU', 'uae': 'ARE', 'qatar': 'QAT', 'kuwait': 'KWT',
    'south-korea': 'KOR', 'japan': 'JPN', 'china': 'CHN', 'germany': 'DEU',
    'france': 'FRA', 'spain': 'ESP', 'italy': 'ITA', 'russia': 'RUS',
    'tamil-nadu': 'TN-IND', 'andhra-pradesh': 'AP-IND', 'telangana': 'TS-IND',
    'kerala': 'KL-IND', 'karnataka': 'KA-IND', 'punjab-india': 'PB-IND',
    'west-bengal': 'WB-IND', 'maharashtra': 'MH-IND', 'gujarat': 'GJ-IND',
    'rajasthan': 'RJ-IND', 'uttar-pradesh': 'UP-IND'
}

# Content Categories
CONTENT_CATEGORIES = {
    'trivia': {
        'movies': ['actor', 'actress', 'director', 'producer', 'genre', 'music-director'],
        'music': ['artist', 'album', 'genre', 'band'],
        'books': ['bookname', 'author', 'genre', 'publisher'],
        'sports': ['player', 'team', 'league', 'sport'],
        'automobiles': ['brand', 'model', 'type'],
        'countries': ['capital', 'continent', 'currency'],
        'languages': ['dialect', 'script']
    },
    'academic': {
        'subject': ['mathematics', 'science', 'english', 'social-science', 'hindi',
                   'physics', 'chemistry', 'biology', 'computer-science']
    },
    'exam': {
        'competitive': ['neet', 'jee', 'sat', 'gre', 'gmat', 'cat', 'upsc']
    },
    'cert': {
        'certification': ['aws', 'azure', 'google', 'sap', 'cisco', 'pmp']
    }
}


class Logger:
    def __init__(self):
        self.setup_logging()
    
    def setup_logging(self):
        log_dir = Path("logs")
        log_dir.mkdir(exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        log_file = log_dir / f"prompt_unified_{timestamp}.log"
        
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_file),
                logging.StreamHandler()
            ]
        )
        self.logger = logging.getLogger(__name__)
        self.logger.info(f"Logging initialized - Log file: {log_file}")
    
    def info(self, message):
        self.logger.info(message)
    
    def error(self, message):
        self.logger.error(message)
    
    def warning(self, message):
        self.logger.warning(message)


class RefDataAnalyzer:
    """Analyze existing ref_data.json for context and suggestions"""
    
    def __init__(self, ref_data_path: str = "output/ref_data.json", logger=None):
        self.ref_data_path = ref_data_path
        self.logger = logger
        self.ref_data = []
        self.load_ref_data()
    
    def load_ref_data(self):
        """Load existing ref_data.json"""
        try:
            if Path(self.ref_data_path).exists():
                with open(self.ref_data_path, 'r', encoding='utf-8') as f:
                    self.ref_data = json.load(f)
                if self.logger:
                    self.logger.info(f"Loaded {len(self.ref_data)} entries from ref_data.json")
        except Exception as e:
            if self.logger:
                self.logger.warning(f"Could not load ref_data.json: {e}")
            self.ref_data = []
    
    def get_context_summary(self) -> str:
        """Generate a summary for LLM context"""
        stats = {
            'total_entries': len(self.ref_data),
            'by_category': {},
            'by_country': {},
            'recent_entries': []
        }
        
        for entry in self.ref_data:
            desc = entry.get('desc', {})
            if isinstance(desc, str):
                try:
                    desc = json.loads(desc)
                except:
                    desc = {}
            
            category = desc.get('contentCategory', 'unknown')
            stats['by_category'][category] = stats['by_category'].get(category, 0) + 1
            
            country = desc.get('countryCode', 'unknown')
            stats['by_country'][country] = stats['by_country'].get(country, 0) + 1
        
        stats['recent_entries'] = self.ref_data[-5:] if len(self.ref_data) > 0 else []
        
        summary = f"Existing Database: {stats['total_entries']} entries\n\n"
        
        if stats['by_category']:
            summary += "Categories:\n"
            for cat, count in sorted(stats['by_category'].items(), key=lambda x: x[1], reverse=True):
                summary += f"  • {cat}: {count} entries\n"
        
        if stats['recent_entries']:
            summary += "\nRecent Example Entries:\n"
            for entry in stats['recent_entries'][-3:]:
                pk = entry.get('pK', '')
                sk = entry.get('sK', '')
                desc = entry.get('desc', {})
                summary += f"  • pK: {pk}\n"
                summary += f"    sK: {sk}\n"
                summary += f"    category: {desc.get('contentCategory', 'N/A')}\n"
        
        return summary


class LLMAssistant:
    """LLM assistant for understanding prompts and generating JSON"""
    
    def __init__(self, api_key: Optional[str] = None, use_perplexity: bool = True, 
                 logger=None, ref_analyzer: Optional[RefDataAnalyzer] = None):
        self.logger = logger or Logger()
        self.ref_analyzer = ref_analyzer
        
        # API setup - FIXED MODEL NAME
        if use_perplexity:
            self.api_key = api_key or os.getenv("PERPLEXITY_API_KEY")
            self.api_provider = "Perplexity"
            self.api_base = "https://api.perplexity.ai"
            self.model = "sonar-pro"  # FIXED: current valid model name (sonar or sonar-pro)
        else:
            self.api_key = api_key or os.getenv("OPENAI_API_KEY")
            self.api_provider = "OpenAI"
            self.api_base = None
            self.model = "gpt-4o"
        
        self.client = None
        if self.api_key and OpenAI is not None:
            try:
                if use_perplexity:
                    self.client = OpenAI(api_key=self.api_key, base_url=self.api_base)
                else:
                    self.client = OpenAI(api_key=self.api_key)
                self.logger.info(f"{SYMBOLS['robot']} {self.api_provider} API initialized")
            except Exception as e:
                self.logger.warning(f"API init failed: {e}")
                self.client = None
    
    def is_available(self) -> bool:
        """Check if LLM is available"""
        return self.client is not None
    
    def generate_complete_json(self, user_input: str) -> Optional[List[Dict]]:
        """
        Generate complete ref_data JSON entries directly from user prompt
        WITH ENHANCED SEARCH KEYS
        """
        if not self.client:
            return None
        
        context = ""
        if self.ref_analyzer:
            context = self.ref_analyzer.get_context_summary()
        
        prompt = f"""You are a JSON generator for a question database. Generate complete ref_data.json entries based on user input.

    **User Request:** {user_input}

    **Existing Database Context:**
    {context}

    **JSON Schema Example WITH ENHANCED SEARCH KEYS:**
    {{
    "pK": "questions#movies_IND",
    "sK": "actor=Govinda",
    "eventType": "trivia#movies",
    "status": "active",
    "primaryCat": "movies india",
    "subCategory": "actor",
    "path": "/data/questions/questions#movies_IND/actor=Govinda",
    "desc": {{
        "searchkey": {{
        "primary": "govinda actor movies",
        "secondary": "india ind trivia quiz",
        "full": "govinda actor movies india ind trivia quiz"
        }},
        "countryCode": "IND",
        "defaultLang": "eng",
        "otherLangs": [],
        "contentCategory": "trivia",
        "userContext": "Top 10 Indian Hindi Actors"
    }},
    "createdAt": "2025-10-27T10:30:00.000Z",
    "updatedAt": "2025-10-27T10:30:00.000Z"
    }}

    **CRITICAL: searchkey MUST be an object with three keys:**
    - primary: main search terms (lowercase: item name, type, category)
    - secondary: context terms (lowercase: country/region, country code, content type like trivia/quiz)
    - full: combined primary + secondary (all terms space-separated)
    
    **CRITICAL: userContext Field:**
    - You MUST include a "userContext" field in "desc".
    - This field should capture the specific intent of the user's request (e.g., "Top 10 villains", "Award winning movies", "Hardest exams").
    - This context will be used to generate relevant questions later.

    **Country/Region Detection Rules:**
    - "Indian", "India", "Bollywood", "Hindi cinema" → countryCode: "IND", primaryCat: "movies india"
    - "Tamil", "Tamil Nadu", "Kollywood" → countryCode: "TN-IND", primaryCat: "movies tamil-nadu"
    - "Telugu", "Andhra Pradesh", "Tollywood", "Telangana" → countryCode: "AP-IND", primaryCat: "movies andhra-pradesh"
    - "Malayalam", "Kerala", "Mollywood" → countryCode: "KL-IND", primaryCat: "movies kerala"
    - "Kannada", "Karnataka", "Sandalwood" → countryCode: "KA-IND", primaryCat: "movies karnataka"
    - "Marathi", "Maharashtra" → countryCode: "MH-IND", primaryCat: "movies maharashtra"
    - "Bengali", "West Bengal" → countryCode: "WB-IND", primaryCat: "movies west-bengal"
    - "Global" or unspecified → GBL

    **Key Rule:** 
    - If "Indian" or "Hindi" is mentioned → use IND (national level)
    - If specific regional language mentioned (Tamil/Telugu/etc.) → use STATE-IND format

    **Rules:**
    1. Identify content category: trivia, academic, exam, or cert
    2. Extract country/region code using the rules above
    3. Extract items (actors, subjects, exams, etc.)
    4. **CRITICAL: If the user asks for a list (e.g., "Top 10 actors"), generate SEPARATE entries for each item.**
    5. **Do NOT generate a single entry representing the list itself (e.g., sK="actor=Top 10 actors" is FORBIDDEN).**
    6. Generate COMPLETE JSON entries for each item
    7. Use ISO timestamp format for createdAt/updatedAt (use current time: 2025-10-27T...)
    8. For academic: include board, grade, subject, medium in desc
    9. **ALWAYS use enhanced searchkey object format - NEVER use simple string**

    **searchkey Construction Examples:**

    Example 1: "Indian Hindi Actor Govinda"
    - countryCode: "IND" (India - Hindi/Bollywood is national)
    - pK: "questions#movies_IND"
    - sK: "actor=Govinda"
    - primaryCat: "movies india"
    - searchkey:
    {{
    "primary": "govinda actor movies",
    "secondary": "india ind trivia quiz",
    "full": "govinda actor movies india ind trivia quiz"
    }}

    Example 2: "Tamil Actor Vijay"
    - countryCode: "TN-IND" (Tamil Nadu - Tamil is regional)
    - pK: "questions#movies_TN-IND"
    - sK: "actor=Vijay"
    - primaryCat: "movies tamil-nadu"
    - searchkey:
    {{
    "primary": "vijay actor movies",
    "secondary": "tamil-nadu tn-ind trivia quiz",
    "full": "vijay actor movies tamil-nadu tn-ind trivia quiz"
    }}

    Example 3: "Telugu Actor Mahesh Babu"
    - countryCode: "AP-IND" (Andhra Pradesh - Telugu is regional)
    - pK: "questions#movies_AP-IND"
    - sK: "actor=Mahesh Babu"
    - primaryCat: "movies andhra-pradesh"
    - searchkey:
    {{
    "primary": "mahesh babu actor movies",
    "secondary": "andhra-pradesh ap-ind trivia quiz",
    "full": "mahesh babu actor movies andhra-pradesh ap-ind trivia quiz"
    }}

    Example 4: "CBSE Year 8 Mathematics in English"
    - countryCode: "IND"
    - pK: "questions#academic-cbse-english-medium_IND"
    - sK: "year8-mathematics-mcq"
    - primaryCat: "cbse year8 mathematics"
    - desc should include: board, grade, subject, medium
    - searchkey:
    {{
    "primary": "cbse year8 mathematics english",
    "secondary": "academic education ind mcq questions 8th",
    "full": "cbse year8 mathematics english academic education ind mcq questions 8th"
    }}

    **For trivia/movies:**
    - pK format: "questions#{{category}}_{{countryCode}}"
    - sK format: "{{type}}={{item}}"
    - searchkey.primary: "{{item lowercase}} {{type}} {{category}}"
    - searchkey.secondary: "{{country/region}} {{countryCode}} trivia quiz"

    **For academic:**
    - pK format: "questions#academic-{{board}}-{{medium}}_{{countryCode}}"
    - sK format: "{{grade}}-{{subject}}-mcq"
    - Include board, grade, subject, medium in desc
    - searchkey.primary: "{{board}} {{grade}} {{subject}} {{medium}}"
    - searchkey.secondary: "academic education {{countryCode}} mcq questions {{grade}}th"

    **For exam:**
    - pK format: "questions#exam-{{examname}}_{{countryCode}}"
    - sK format: "{{subject}}-mcq"
    - searchkey.primary: "{{examname}} {{subject}} exam"
    - searchkey.secondary: "competitive entrance {{countryCode}} test"

    **For cert:**
    - pK format: "questions#cert-{{certname}}_{{countryCode}}"
    - sK format: "{{type}}-mcq"
    - searchkey.primary: "{{certname}} {{type}} certification"
    - searchkey.secondary: "professional tech {{countryCode}} credential"

    Return ONLY a JSON array of complete entries. No explanation.

    **CRITICAL REMINDERS:**
    1. searchkey must ALWAYS be an object with primary, secondary, and full keys - NEVER a string!
    2. All searchkey values must be lowercase
    3. Use IND for Indian/Hindi/Bollywood (national)
    4. Use STATE-IND for regional languages (TN-IND, AP-IND, KL-IND, etc.)
    5. primaryCat should match the country/region name (e.g., "movies india" or "movies tamil-nadu")
    """
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3,
                max_tokens=4000
            )
            
            content = response.choices[0].message.content.strip()
            
            # Extract JSON array
            start_idx = content.find('[')
            end_idx = content.rfind(']') + 1
            
            if start_idx == -1 or end_idx == 0:
                self.logger.error("No JSON array found in response")
                return None
            
            json_str = content[start_idx:end_idx]
            entries = json.loads(json_str)
            
            if isinstance(entries, list) and len(entries) > 0:
                self.logger.info(f"{SYMBOLS['magic']} Generated {len(entries)} complete JSON entries")
                return entries
            
            return None
            
        except Exception as e:
            self.logger.error(f"JSON generation failed: {e}")
            return None

class Statistics:
    def __init__(self):
        self.reset()
    
    def reset(self):
        self.entries_created = 0
        self.files_created = 0
        self.errors_encountered = 0
        self.start_time = datetime.now()
        self.llm_calls = 0
        self.llm_successes = 0
    
    def add_entry(self):
        self.entries_created += 1
    
    def add_file(self, filename):
        self.files_created += 1
    
    def add_error(self, error_msg):
        self.errors_encountered += 1
    
    def add_llm_call(self, success: bool = True):
        self.llm_calls += 1
        if success:
            self.llm_successes += 1
    
    def get_duration(self):
        return (datetime.now() - self.start_time).total_seconds()
    
    def display_summary(self):
        duration = self.get_duration()
        print("\n" + "="*60)
        print(f"{SYMBOLS['stats']} PROCESSING SUMMARY")
        print("="*60)
        print(f"{SYMBOLS['target']} Entries Created: {self.entries_created}")
        print(f"{SYMBOLS['file']} Files Created: {self.files_created}")
        if self.llm_calls > 0:
            success_rate = (self.llm_successes / self.llm_calls * 100) if self.llm_calls > 0 else 0
            print(f"{SYMBOLS['robot']} LLM Calls: {self.llm_calls} ({success_rate:.0f}% successful)")
        print(f"{SYMBOLS['error']} Errors: {self.errors_encountered}")
        print(f"{SYMBOLS['clock']} Time: {duration:.2f} seconds")
        print("="*60)


class UnifiedPromptGenerator:
    """Unified generator with AI-driven JSON generation"""
    
    def __init__(self, use_perplexity: bool = True, enable_llm: bool = True):
        self.stats = Statistics()
        self.logger = Logger()
        self.output_dir = Path("output")
        self.output_dir.mkdir(exist_ok=True)
        
        self.ref_analyzer = RefDataAnalyzer(logger=self.logger)
        
        # LLM is optional
        self.llm_assistant = None
        if enable_llm:
            self.llm_assistant = LLMAssistant(
                use_perplexity=use_perplexity,
                logger=self.logger,
                ref_analyzer=self.ref_analyzer
            )
        
        self.setup_signal_handlers()

    def find_amplify_config(self) -> Optional[str]:
        """Find amplify configuration file"""
        possible_paths = [
            "lib/amplify_outputs.dart",
            "amplify_outputs.dart",
            "amplify_outputs.json",
            "lib/amplifyconfiguration.dart"
        ]
        
        for path in possible_paths:
            if os.path.exists(path):
                return path
        return None

    def trigger_trivia_generation(self, target_file: Optional[str] = None):
        """Trigger the trivia generator pipeline"""
        if not TRIVIA_GENERATOR_AVAILABLE:
            print(f"\n{SYMBOLS['warning']} Trivia Generator not available (module import failed)")
            return

        # Find config
        config_path = self.find_amplify_config()
        if not config_path:
            print(f"{SYMBOLS['error']} Could not find amplify_outputs.dart or similar config file")
            return

        try:
            print(f"\n{SYMBOLS['gear']} Launching Trivia Generator...")
            
            # Initialize uploader
            uploader = AmplifyDynamoDBUploader(
                use_perplexity=self.llm_assistant.api_provider == "Perplexity" if self.llm_assistant else True
            )
            
            # Determine input file
            delta_path = target_file if target_file else str(self.output_dir / 'ref_data_delta.json')
            ref_data_path = str(self.output_dir / 'ref_data.json')
            
            results = uploader.run_full_pipeline(
                amplify_config_file=config_path,
                delta_json_path=delta_path,
                ref_data_path=ref_data_path
            )
            
            if results and results.get('all_succeeded'):
                print(f"\n{SYMBOLS['success']} Question generation completed successfully!")
            else:
                print(f"\n{SYMBOLS['warning']} Question generation completed with some issues.")
                
        except Exception as e:
            self.logger.error(f"Trivia generation failed: {e}")
            print(f"{SYMBOLS['error']} Failed to run trivia generator: {e}")

    def run_generation_workflow(self):
        """Workflow to select and generate questions"""
        delta_file = self.output_dir / 'ref_data_delta.json'
        
        if not delta_file.exists():
            print(f"\n{SYMBOLS['warning']} No pending records found (ref_data_delta.json missing)")
            return

        try:
            with open(delta_file, 'r', encoding='utf-8') as f:
                entries = json.load(f)
                if not isinstance(entries, list):
                    entries = []
        except Exception as e:
            print(f"{SYMBOLS['error']} Failed to load pending records: {e}")
            return

        if not entries:
            print(f"\n{SYMBOLS['info']} No pending records to process")
            return

        self.print_header("Generate Questions")
        print(f"{SYMBOLS['info']} Found {len(entries)} pending records")
        
        # List items
        print(f"\n{SYMBOLS['file']} Pending Items:")
        print("-" * 60)
        for i, entry in enumerate(entries, 1):
            desc = entry.get('desc', {})
            context = desc.get('userContext', 'No context')
            print(f"{i:3d}. {entry.get('sK')} ({context})")
        print("-" * 60)

        print(f"\n{SYMBOLS['target']} Options:")
        print("  a. Generate for ALL")
        print("  s. Select specific items")
        print("  c. Cancel")
        
        choice = input(f"\n{SYMBOLS['target']} Enter choice: ").strip().lower()
        
        target_file = None
        
        if choice == 'a':
            # Process all - use original file
            target_file = str(delta_file)
            
        elif choice == 's':
            # Select specific
            selection = input(f"{SYMBOLS['target']} Enter numbers (comma-separated, e.g. 1,3,5): ").strip()
            try:
                indices = [int(x.strip()) - 1 for x in selection.split(',') if x.strip()]
                selected_entries = []
                for idx in indices:
                    if 0 <= idx < len(entries):
                        selected_entries.append(entries[idx])
                
                if not selected_entries:
                    print(f"{SYMBOLS['warning']} No valid items selected")
                    return
                
                # Save to temp file
                temp_file = self.output_dir / 'temp_generation_selection.json'
                with open(temp_file, 'w', encoding='utf-8') as f:
                    json.dump(selected_entries, f, indent=2, ensure_ascii=False)
                
                target_file = str(temp_file)
                print(f"{SYMBOLS['info']} Selected {len(selected_entries)} items for generation")
                
            except ValueError:
                print(f"{SYMBOLS['error']} Invalid selection format")
                return
        else:
            print(f"{SYMBOLS['info']} Cancelled")
            return

        if target_file:
            self.trigger_trivia_generation(target_file)

    
    def setup_signal_handlers(self):
        def signal_handler(sig, frame):
            print(f"\n\n{SYMBOLS['warning']} Process interrupted by user")
            self.stats.display_summary()
            sys.exit(0)
        signal.signal(signal.SIGINT, signal_handler)
    
    def print_header(self, title):
        print("\n" + "="*70)
        print(f"{SYMBOLS['target']} {title.upper()}")
        print("="*70)

    def create_enhanced_search_key(self, content_category, **kwargs):
        """
        Create comprehensive search key with primary and secondary terms
        
        Returns: dict with 'primary', 'secondary', and 'full' keys
        """
        primary_terms = []
        secondary_terms = []
        
        if content_category == 'trivia':
            # Primary: Direct match terms
            primary_terms = [
                kwargs.get('item', '').lower(),
                kwargs.get('category_type', '').lower(),
                kwargs.get('category', '').lower()
            ]
            
            # Secondary: Context/discovery terms
            secondary_terms = [
                kwargs.get('country_name', '').lower().replace(' ', '-'),
                kwargs.get('country_code', '').lower(),
                'trivia',
                'quiz'
            ]
            
        elif content_category == 'academic':
            # Primary: Exact educational metadata
            primary_terms = [
                kwargs.get('board', '').lower(),
                kwargs.get('grade', '').lower(),
                kwargs.get('subject', '').lower(),
                kwargs.get('medium', '').lower().replace('-medium', '')
            ]
            
            # Secondary: Variations and context
            secondary_terms = [
                'academic',
                'education',
                kwargs.get('country_code', '').lower(),
                'mcq',
                'questions'
            ]
            
            # Add grade variant (year8 -> 8th)
            grade = kwargs.get('grade', '')
            if grade and grade.startswith('year'):
                grade_num = grade.replace('year', '')
                secondary_terms.append(f"{grade_num}th")
            
        elif content_category == 'exam':
            # Primary: Exam specifics
            primary_terms = [
                kwargs.get('item', '').lower(),
                kwargs.get('category', '').lower()
            ]
            
            # Secondary: Context
            secondary_terms = [
                'exam',
                'competitive',
                'entrance',
                kwargs.get('country_code', '').lower(),
                'test'
            ]
            
        elif content_category == 'cert':
            # Primary: Certification specifics
            primary_terms = [
                kwargs.get('item', '').lower(),
                kwargs.get('category_type', '').lower()
            ]
            
            # Secondary: Professional context
            secondary_terms = [
                'certification',
                'professional',
                'tech',
                kwargs.get('country_code', '').lower(),
                'credential'
            ]
        
        # Clean and deduplicate
        primary_clean = [t.strip() for t in primary_terms if t and t.strip()]
        secondary_clean = [t.strip() for t in secondary_terms if t and t.strip()]
        
        # Remove duplicates while preserving order
        primary_unique = []
        for term in primary_clean:
            if term not in primary_unique:
                primary_unique.append(term)
        
        secondary_unique = []
        for term in secondary_clean:
            if term not in secondary_unique and term not in primary_unique:
                secondary_unique.append(term)
        
        # Construct searchkey object
        search_key = {
            'primary': ' '.join(primary_unique),
            'secondary': ' '.join(secondary_unique),
            'full': ' '.join(primary_unique + secondary_unique)
        }
        
        return search_key

    def display_json_preview(self, entries: List[Dict]):
        """Display generated JSON for user review"""
        print(f"\n{SYMBOLS['check']} GENERATED JSON ENTRIES:")
        print("="*70)
        
        for i, entry in enumerate(entries, 1):
            print(f"\n{SYMBOLS['bullet']} Entry {i}:")
            print(f"  pK: {entry.get('pK')}")
            print(f"  sK: {entry.get('sK')}")
            print(f"  primaryCat: {entry.get('primaryCat')}")
            print(f"  subCategory: {entry.get('subCategory')}")
            
            desc = entry.get('desc', {})
            print(f"  countryCode: {desc.get('countryCode')}")
            print(f"  contentCategory: {desc.get('contentCategory')}")
                
            # Show enhanced search key
            searchkey = desc.get('searchkey', {})
            if isinstance(searchkey, dict):
                print(f"  searchkey:")
                print(f"    primary: {searchkey.get('primary', 'N/A')}")
                print(f"    secondary: {searchkey.get('secondary', 'N/A')}")
            else:
                print(f"  searchkey: {searchkey}")
            
            if desc.get('board'):
                print(f"  board: {desc.get('board')}, grade: {desc.get('grade')}, subject: {desc.get('subject')}")
        
        print("\n" + "="*70)
        print(f"\n{SYMBOLS['info']} Full JSON will be saved to: output/ref_data_delta.json")

    def save_json_entries(self, entries: List[Dict], ask_before_append: bool = True) -> bool:
        """Save JSON entries to files - appends if delta file exists"""
        try:
            delta_file = self.output_dir / 'ref_data_delta.json'
            
            # Check if delta file already exists
            existing_delta = []
            append_mode = False
            
            if delta_file.exists():
                try:
                    with open(delta_file, 'r', encoding='utf-8') as f:
                        existing_delta = json.load(f)
                        if not isinstance(existing_delta, list):
                            existing_delta = []
                    
                    if len(existing_delta) > 0:
                        print(f"\n{SYMBOLS['warning']} Delta file already exists with {len(existing_delta)} entries")
                        
                        if ask_before_append:
                            print(f"\n{SYMBOLS['target']} What would you like to do?")
                            print(f"  1. Append to existing delta (total: {len(existing_delta) + len(entries)} entries)")
                            print(f"  2. Overwrite delta (replace with {len(entries)} new entries)")
                            print(f"  3. Cancel")
                            
                            choice = input(f"\n{SYMBOLS['target']} Enter choice (1-3): ").strip()
                            
                            if choice == '1':
                                append_mode = True
                            elif choice == '2':
                                append_mode = False
                                existing_delta = []
                            else:
                                print(f"{SYMBOLS['info']} Cancelled - no changes made")
                                return False
                        else:
                            # Auto-append if not asking
                            append_mode = True
                except Exception as e:
                    self.logger.warning(f"Could not read existing delta: {e}")
                    existing_delta = []
            
            # Combine or replace
            if append_mode:
                all_entries = existing_delta + entries
                print(f"{SYMBOLS['arrow']} Appending {len(entries)} new entries...")
            else:
                all_entries = entries
            
            # Save data
            with open(delta_file, 'w', encoding='utf-8') as f:
                json.dump(all_entries, f, indent=2, ensure_ascii=False)
            
            self.stats.add_file(str(delta_file))
            self.stats.entries_created = len(entries)
            
            if append_mode:
                print(f"\n{SYMBOLS['success']} Appended to: {delta_file}")
                print(f"{SYMBOLS['info']} Delta now has {len(all_entries)} total entries ({len(existing_delta)} existing + {len(entries)} new)")
            else:
                print(f"\n{SYMBOLS['success']} Created: {delta_file}")
                print(f"{SYMBOLS['info']} Delta has {len(all_entries)} entries")
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to save JSON: {e}")
            return False
    
    def append_to_ref_data(self, entries: List[Dict]):
        """Append to ref_data.json"""
        output_file = self.output_dir / 'ref_data.json'
        existing_data = []
        
        if output_file.exists():
            try:
                with open(output_file, 'r', encoding='utf-8') as f:
                    existing_data = json.load(f)
                    if not isinstance(existing_data, list):
                        existing_data = []
                print(f"{SYMBOLS['info']} Found {len(existing_data)} existing entries")
            except:
                existing_data = []
        
        for entry in entries:
            existing_data.append(entry)
        
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(existing_data, f, indent=2, ensure_ascii=False)
        
        self.stats.add_file(str(output_file))
        print(f"{SYMBOLS['success']} Updated {output_file} (total: {len(existing_data)} entries)")
    
    def run_ai_mode(self, user_input: str) -> bool:
        """AI Mode: Natural language → Direct JSON generation"""
        if not self.llm_assistant or not self.llm_assistant.is_available():
            return False
        
        print(f"\n{SYMBOLS['brain']} AI is generating JSON from your prompt...")
        print(f"{SYMBOLS['info']} Using ref_data.json as reference...")
        
        self.stats.add_llm_call()
        
        # Generate complete JSON entries
        entries = self.llm_assistant.generate_complete_json(user_input)
        
        if not entries or len(entries) == 0:
            self.stats.add_llm_call(False)
            print(f"\n{SYMBOLS['error']} AI couldn't generate JSON from your prompt")
            print(f"{SYMBOLS['info']} Try being more specific or use manual mode")
            return False
        
        self.stats.add_llm_call(True)
        
        # Display generated JSON
        self.display_json_preview(entries)
        
        # Confirm with user
        print(f"\n{SYMBOLS['target']} Review the generated JSON above.")
        confirm = input(f"{SYMBOLS['target']} Does this look correct? (yes/no): ").strip().lower()
        
        if confirm not in ['yes', 'y']:
            print(f"\n{SYMBOLS['info']} Generation cancelled.")
            return False
        
        # Save JSON (with append logic)
        if not self.save_json_entries(entries):
            return False
        
        # Ask to append to ref_data.json (separate from delta)
        append = input(f"\n{SYMBOLS['target']} Also append to ref_data.json? (yes/no): ").strip().lower()
        
        return True
    
    def select_from_list(self, options, name, allow_retry=3):
        """Select from a list with validation"""
        print(f"\n{SYMBOLS['info']} Available {name}:")
        for index, option in enumerate(options, start=1):
            print(f"  {index:2d}. {option}")
        
        attempts = 0
        while attempts < allow_retry:
            try:
                choice_input = input(f"\n{SYMBOLS['target']} Enter number (1-{len(options)}): ")
                choice = int(choice_input.strip())
                if 1 <= choice <= len(options):
                    selected = options[choice - 1]
                    print(f"{SYMBOLS['success']} Selected: {selected}")
                    self.logger.info(f"User selected {name}: {selected}")
                    return selected
                else:
                    raise ValueError(f"Must be between 1 and {len(options)}")
            except ValueError as e:
                attempts += 1
                remaining = allow_retry - attempts
                print(f"{SYMBOLS['error']} Invalid input")
                if remaining > 0:
                    print(f"{SYMBOLS['warning']} {remaining} attempt(s) remaining")
        
        raise Exception(f"{SYMBOLS['error']} Maximum retry attempts exceeded")
    
    def get_country_code(self):
        """Select country/region"""
        self.print_header("Country/Region Selection")
        
        print(f"\n{SYMBOLS['globe']} QUICK SELECT:")
        print("  1. global")
        print("  2. india")
        print("  3. united-states")
        print("  4. tamil-nadu")
        print("  5. kerala")
        print("  6. Show all countries...")
        
        try:
            choice = int(input(f"\n{SYMBOLS['target']} Enter number (1-6): ").strip())
            
            quick_select = {
                1: 'global', 2: 'india', 3: 'united-states',
                4: 'tamil-nadu', 5: 'kerala', 6: None
            }
            
            if choice == 6:
                country_options = list(ISO_3166_COUNTRIES.keys())
                selected_country = self.select_from_list(country_options, "Country/Region")
            elif choice in quick_select:
                selected_country = quick_select[choice]
                print(f"{SYMBOLS['success']} Selected: {selected_country}")
            else:
                raise ValueError()
            
            return ISO_3166_COUNTRIES[selected_country], selected_country
            
        except:
            print(f"{SYMBOLS['error']} Invalid selection")
            return self.get_country_code()
    
    def get_category_and_type(self, content_category):
        """Get category and type"""
        subcategories = CONTENT_CATEGORIES[content_category]
        
        subcategory_list = list(subcategories.keys())
        selected_subcategory = self.select_from_list(subcategory_list, f"{content_category} subcategory")
        
        types = subcategories[selected_subcategory]
        selected_type = self.select_from_list(types, f"{selected_subcategory} type")
        
        return selected_subcategory, selected_type
    
    def get_academic_details(self):
        """Get academic details"""
        boards = ['cbse', 'tn-state', 'kerala-state', 'icse', 'ib']
        board = self.select_from_list(boards, "Board")
        
        grades = [f'year{i}' for i in range(1, 13)]
        grade = self.select_from_list(grades, "Grade")
        
        subjects = CONTENT_CATEGORIES['academic']['subject']
        subject = self.select_from_list(subjects, "Subject")
        
        board_mediums = {
            'cbse': ['english-medium', 'hindi-medium'],
            'tn-state': ['tamil-medium', 'english-medium'],
            'kerala-state': ['malayalam-medium', 'english-medium'],
            'icse': ['english-medium'],
            'ib': ['english-medium']
        }
        
        mediums = board_mediums.get(board, ['english-medium'])
        medium = mediums[0] if len(mediums) == 1 else self.select_from_list(mediums, "Medium")
        
        return board, grade, subject, medium
    
    def get_manual_input(self):
        """Get items via manual input"""
        print(f"\n{SYMBOLS['target']} Enter items:")
        print(f"  1. Single entry")
        print(f"  2. Multiple (pipe-separated)")
        
        try:
            choice = int(input(f"\n{SYMBOLS['target']} Choice (1-2): ").strip())
            
            if choice == 1:
                item = input(f"{SYMBOLS['target']} Item name: ").strip()
                if not item:
                    raise ValueError("Input cannot be empty")
                result = [item]
            else:
                pipe_input = input(f"{SYMBOLS['target']} Items (separated by |): ").strip()
                if not pipe_input:
                    raise ValueError("Input cannot be empty")
                result = [v.strip() for v in pipe_input.split("|") if v.strip()]
            
            print(f"\n{SYMBOLS['success']} Processed {len(result)} item(s)")
            for i, item in enumerate(result, 1):
                print(f"  {i}. {item}")
            
            return result
        except ValueError as e:
            print(f"{SYMBOLS['error']} {str(e)}")
            return self.get_manual_input()
    
    def select_language(self):
        """Select language"""
        common_langs = [
            ('english', 'eng'), ('hindi', 'hin'), ('tamil', 'tam'),
            ('telugu', 'tel'), ('malayalam', 'mal'), ('kannada', 'kan')
        ]
        
        print(f"\n{SYMBOLS['globe']} Common languages:")
        for idx, (name, code) in enumerate(common_langs, 1):
            print(f"  {idx}. {name} ({code})")
        print(f"  7. Other (show all)")
        
        try:
            choice = int(input(f"\n{SYMBOLS['target']} Enter number (1-7, or press Enter for English): ").strip() or "1")
            
            if 1 <= choice <= 6:
                return common_langs[choice - 1][1]
            elif choice == 7:
                lang_options = sorted(ISO_639_3_LANGUAGES.items())
                for idx, (name, code) in enumerate(lang_options, 1):
                    print(f"  {idx:2d}. {name} → {code}")
                idx = int(input(f"\n{SYMBOLS['target']} Select: ").strip())
                return lang_options[idx - 1][1]
        except:
            pass
        
        return 'eng'
    
    def create_ref_data_json(self, content_category, country_code, country_name, category,
                            category_type, items, default_lang, board=None, grade=None,
                            subject=None, medium=None):
        """Create ref_data entries with ENHANCED SEARCH KEYS"""
        current_time = datetime.now(timezone.utc).isoformat()
        if not current_time.endswith('Z'):
            current_time = current_time.split('+')[0] + 'Z'
        
        ref_data = []
        
        for i, item in enumerate(items, 1):
            if content_category == 'trivia':
                pk = f"questions#{category}_{country_code}"
                sk = f"{category_type}={item}"
                path = f"/data/questions/{pk}/{sk}"
                primary_cat = f"{category} {country_name}"
                
                # Generate enhanced search key
                search_key_data = self.create_enhanced_search_key(
                    content_category,
                    item=item,
                    category=category,
                    category_type=category_type,
                    country_name=country_name,
                    country_code=country_code
                )
                
            elif content_category == 'academic':
                medium = medium or 'english-medium'
                pk = f"questions#academic-{board}-{medium}_{country_code}"
                sk = f"{grade}-{subject}-mcq"
                path = f"/data/questions/{pk}/{sk}"
                primary_cat = f"{board} {grade} {subject}"
                
                # Generate enhanced search key for academic
                search_key_data = self.create_enhanced_search_key(
                    content_category,
                    board=board,
                    grade=grade,
                    subject=subject,
                    medium=medium,
                    country_code=country_code
                )
                
            elif content_category == 'exam':
                pk = f"questions#exam-{item}_{country_code}"
                sk = f"{category}-mcq"
                path = f"/data/questions/{pk}/{sk}"
                primary_cat = f"{category} {country_name}"
                
                # Generate enhanced search key for exam
                search_key_data = self.create_enhanced_search_key(
                    content_category,
                    item=item,
                    category=category,
                    country_code=country_code
                )
                
            elif content_category == 'cert':
                pk = f"questions#cert-{item}_{country_code}"
                sk = f"{category_type}-mcq"
                path = f"/data/questions/{pk}/{sk}"
                primary_cat = f"{item} certification"
                
                # Generate enhanced search key for cert
                search_key_data = self.create_enhanced_search_key(
                    content_category,
                    item=item,
                    category_type=category_type,
                    country_code=country_code
                )
                
            else:
                # Fallback for unknown categories
                pk = f"questions#{category}_{country_code}"
                sk = f"{category_type}={item}"
                path = f"/data/questions/{pk}/{sk}"
                primary_cat = f"{category} {country_name}"
                
                search_key_data = self.create_enhanced_search_key(
                    content_category,
                    item=item,
                    category=category,
                    category_type=category_type,
                    country_name=country_name,
                    country_code=country_code
                )
            
            # Build the entry with enhanced search key
            entry = {
                "pK": pk,
                "sK": sk,
                "eventType": f"{content_category}#{category}",
                "status": "active",
                "primaryCat": primary_cat,
                "subCategory": category_type if content_category != 'academic' else subject,
                "path": path,
                "desc": {
                    "searchkey": search_key_data,  # Enhanced search key object
                    "countryCode": country_code,
                    "defaultLang": default_lang,
                    "otherLangs": [],
                    "contentCategory": content_category
                },
                "createdAt": current_time,
                "updatedAt": current_time
            }
            
            # Add academic-specific fields
            if content_category == 'academic' and board:
                entry['desc']['board'] = board
                entry['desc']['grade'] = grade
                entry['desc']['subject'] = subject
                entry['desc']['medium'] = medium
            
            ref_data.append(entry)
            self.stats.add_entry()
            
            # Log the enhanced search key for debugging
            self.logger.info(f"Created entry with search key - Primary: {search_key_data['primary']}, Secondary: {search_key_data['secondary']}")
        
        return ref_data
    
    def run_manual_workflow(self):
        """Full manual workflow"""
        try:
            self.print_header("Manual Mode - Step by Step")
            
            # Step 1: Content category
            print(f"\n{SYMBOLS['arrow']} Step 1: Content Category")
            categories = list(CONTENT_CATEGORIES.keys())
            print(f"{SYMBOLS['info']} Categories: trivia, academic, exam, cert")
            content_category = self.select_from_list(categories, "Content Category")
            
            # Step 2: Country
            print(f"\n{SYMBOLS['arrow']} Step 2: Country/Region")
            country_code, country_name = self.get_country_code()
            
            # Step 3: Category and type
            print(f"\n{SYMBOLS['arrow']} Step 3: Category & Type")
            category, category_type = self.get_category_and_type(content_category)
            
            # Step 4: Academic details
            board, grade, subject, medium = None, None, None, None
            if content_category == 'academic':
                print(f"\n{SYMBOLS['arrow']} Step 4: Academic Details")
                board, grade, subject, medium = self.get_academic_details()
            
            # Step 5: Items
            print(f"\n{SYMBOLS['arrow']} Step 5: Data Input")
            items = self.get_manual_input()
            
            # Step 6: Language
            print(f"\n{SYMBOLS['arrow']} Step 6: Language")
            default_lang = self.select_language()
            
            # Summary
            self.print_header("Configuration Summary")
            print(f"{SYMBOLS['bullet']} Content: {content_category}")
            print(f"{SYMBOLS['bullet']} Country: {country_name} ({country_code})")
            print(f"{SYMBOLS['bullet']} Category: {category} / {category_type}")
            if board:
                print(f"{SYMBOLS['academic']} Academic: {board}, {grade}, {subject}, {medium}")
            print(f"{SYMBOLS['bullet']} Items: {len(items)}")
            print(f"{SYMBOLS['globe']} Language: {default_lang}")
            
            confirm = input(f"\n{SYMBOLS['target']} Generate JSON? (yes/no): ").strip().lower()
            if confirm not in ['yes', 'y']:
                print(f"{SYMBOLS['info']} Cancelled")
                return False
            
            # Generate
            print(f"\n{SYMBOLS['arrow']} Step 7: JSON Generation")
            ref_data = self.create_ref_data_json(
                content_category, country_code, country_name, category, category_type,
                items, default_lang, board, grade, subject, medium
            )
            
            # Display preview
            self.display_json_preview(ref_data)
            
            # Save
            if not self.save_json_entries(ref_data):
                return False
            
            # Append
            response = input(f"\n{SYMBOLS['target']} Append to ref_data.json? (yes/no): ").strip().lower()
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error: {e}")
            return False
    
    def run(self):
        """Main run method"""
        try:
            self.print_header("AI-Driven Prompt Generator")
            
            llm_available = self.llm_assistant and self.llm_assistant.is_available()
            
            print(f"\n{SYMBOLS['robot']} AI Assistant: {'✅ Active' if llm_available else '❌ Not Available'}")
            print(f"{SYMBOLS['search']} Database Context: {'✅ ' + str(len(self.ref_analyzer.ref_data)) + ' entries' if self.ref_analyzer.ref_data else '⚠️  Empty'}")
            
            # Show existing data summary
            if self.ref_analyzer.ref_data:
                print(f"\n{SYMBOLS['info']} Recent database entries:")
                for entry in self.ref_analyzer.ref_data[-2:]:
                    print(f"  • {entry.get('pK')} / {entry.get('sK')}")
            
            # Mode selection
            print(f"\n{SYMBOLS['light']} AVAILABLE MODES:")
            
            if llm_available:
                print(f"\n  1. {SYMBOLS['brain']} AI MODE (Recommended)")
                print(f"     • Describe in natural language")
                print(f"     • AI generates complete JSON")
                print(f"     • Fast and intelligent")
                print(f"\n     Examples:")
                print(f"       - 'Add top 5 Tamil actors in Tamil Nadu'")
                print(f"       - 'CBSE Year 8 Mathematics in English'")
                print(f"       - 'NEET Physics exam for India'")
            
            print(f"\n  2. {SYMBOLS['gear']} MANUAL MODE")
            print(f"     • Step-by-step guided entry")
            print(f"     • Full control over all fields")
            print(f"     • Works without AI")

            print(f"\n  3. {SYMBOLS['question']} GENERATE QUESTIONS")
            print(f"     • Browse pending records")
            print(f"     • Select specific items to process")
            print(f"     • Generate questions using AI")
            
            # Get mode choice
            if llm_available:
                print(f"\n{SYMBOLS['target']} Choose mode:")
                print(f"  1. AI Mode")
                print(f"  2. Manual Mode")
                print(f"  3. Generate Questions")
                
                try:
                    mode = int(input(f"\n{SYMBOLS['target']} Enter choice (1-3): ").strip())
                except:
                    mode = 1  # Default to AI if available
            else:
                print(f"\n{SYMBOLS['info']} AI not available - using Manual Mode")
                mode = 2
            
            success = False
            
            if mode == 1 and llm_available:
                
                try:
                    mode = int(input(f"\n{SYMBOLS['target']} Enter choice (1-2): ").strip())
                except:
                    mode = 1  # Default to AI if available
            else:
                print(f"\n{SYMBOLS['info']} AI not available - using Manual Mode")
                mode = 2
            
            success = False
            
            if mode == 1 and llm_available:
                # AI Mode
                print(f"\n{SYMBOLS['brain']} " + "="*65)
                user_input = input(f"{SYMBOLS['target']} Enter your prompt (or 'quit' to exit): ").strip()
                
                if not user_input or user_input.lower() == 'quit':
                    print(f"\n{SYMBOLS['info']} Exiting...")
                    return
                
                success = self.run_ai_mode(user_input)
                
            elif mode == 2:
                # Manual Mode
                success = self.run_manual_workflow()

            elif mode == 3:
                # Generation Mode
                self.run_generation_workflow()
                success = True
            
            if success:
                self.stats.display_summary()
                print(f"\n{SYMBOLS['success']} Process completed successfully!")
            else:
                print(f"\n{SYMBOLS['info']} Process ended")
            
        except KeyboardInterrupt:
            print(f"\n\n{SYMBOLS['warning']} Interrupted by user")
            self.stats.display_summary()
        except Exception as e:
            self.stats.add_error(str(e))
            self.logger.error(f"Error: {e}")
            import traceback
            traceback.print_exc()
            self.stats.display_summary()


def main():
    try:
        # Parse arguments
        use_perplexity = '--openai' not in sys.argv
        
        if '-h' in sys.argv or '--help' in sys.argv:
            print("="*80)
            print(f"{SYMBOLS['robot']} AI-DRIVEN PROMPT GENERATOR")
            print("="*80)
            print("\nUsage:")
            print(f"  python {sys.argv[0]} [--openai]")
            print("\nFlags:")
            print("  --openai : Use OpenAI instead of Perplexity")
            print("  --help   : Show this help")
            print("\nEnvironment:")
            print("  PERPLEXITY_API_KEY : Required for Perplexity (default)")
            print("  OPENAI_API_KEY     : Required for OpenAI (with --openai)")
            print("="*80)
            return 0
        
        api_provider = "Perplexity" if use_perplexity else "OpenAI"
        
        print("="*80)
        print(f"{SYMBOLS['rocket']} AI-DRIVEN PROMPT GENERATOR")
        print(f"{SYMBOLS['brain']} AI Provider: {api_provider}")
        print("="*80)
        
        generator = UnifiedPromptGenerator(use_perplexity=use_perplexity, enable_llm=True)
        generator.run()
        
        return 0
    
    except KeyboardInterrupt:
        print(f"\n\n{SYMBOLS['warning']} Interrupted")
        return 1
    except Exception as e:
        print(f"\n{SYMBOLS['error']} Error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
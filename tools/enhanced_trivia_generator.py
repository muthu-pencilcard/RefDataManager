#!/usr/bin/env python3
"""
Enhanced Multi-Category Question Generator with Optional PDF Chapter Context
Supports: Trivia, Academic, Exam, Cert
FIXED: Works with both amplify_outputs.dart and amplify_extracted.json formats
"""

import json
import boto3
import logging
import re
import sys
import os
import signal
import shutil
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
from botocore.exceptions import ClientError, NoCredentialsError, BotoCoreError
import time
from datetime import timezone

try:
    from ulid import ULID
except ImportError:
    import uuid
    import time as time_module
    class ULID:
        @staticmethod
        def __new__(cls):
            timestamp = int(time_module.time() * 1000)
            random_part = uuid.uuid4().hex[:16]
            return f"{timestamp:013x}{random_part}"

try:
    from openai import OpenAI
except Exception:
    OpenAI = None

# Perplexity API Configuration
PERPLEXITY_API_BASE = "https://api.perplexity.ai"
PERPLEXITY_MODEL = "sonar-pro"

SYMBOLS = {
    'target': '🎯', 'success': '✅', 'error': '❌', 'warning': '⚠️', 'info': 'ℹ️',
    'stats': '📊', 'file': '📄', 'folder': '📂', 'arrow': '→', 'bullet': '•',
    'rocket': '🚀', 'gear': '⚙️', 'cloud': '☁️', 'database': '🗄️', 'clock': '⏱️',
    'check': '✓', 'cross': '✗', 'upload': '📤', 'config': '⚙️', 'merge': '🔀',
    'light': '💡', 'question': '❓', 'academic': '🎓', 'flashcard': '🃏', 'book': '📚',
    'search': '🔍', 'robot': '🤖'
}


class ChapterContextLoader:
    """Load PDF chapter context from local files or S3 (OPTIONAL)"""
    
    def __init__(self, logger=None, local_base_dir: str = "context_output", 
                 s3_bucket: Optional[str] = None, s3_prefix: str = "admin-data"):
        self.logger = logger
        self.local_base_dir = Path(local_base_dir)
        self.s3_bucket = s3_bucket
        self.s3_prefix = s3_prefix
        self.s3_client = None
        self.chapter_cache = {}
        
        if self.s3_bucket:
            try:
                self.s3_client = boto3.client('s3')
                if self.logger:
                    self.logger.info(f"📚 S3 context enabled: s3://{s3_bucket}/{s3_prefix}")
            except Exception as e:
                if self.logger:
                    self.logger.warning(f"S3 client init failed: {e}")
                self.s3_client = None
    
    def _sanitize_path(self, text: str) -> str:
        if not text:
            return "unknown"
        sanitized = text.replace('#', '_').replace('=', '_')
        sanitized = re.sub(r'[^\w\-\.]', '_', sanitized)
        return sanitized.strip('_')
    
    def find_local_chapter_file(self, pk: str, sk: str, chapter_ulid: str) -> Optional[Path]:
        pk_clean = self._sanitize_path(pk)
        sk_clean = self._sanitize_path(sk)
        
        chapter_file = self.local_base_dir / pk_clean / sk_clean / "metadata" / "details" / "chapter" / f"{chapter_ulid}.json"
        
        if chapter_file.exists():
            if self.logger:
                self.logger.info(f"📂 Found chapter in context_output: {chapter_file}")
            return chapter_file
        
        legacy_file = self.local_base_dir / "source" / pk_clean / sk_clean / "details" / "chapter" / f"{chapter_ulid}.json"
        
        if legacy_file.exists():
            if self.logger:
                self.logger.info(f"📂 Found chapter in legacy structure: {legacy_file}")
            return legacy_file
        
        return None
    
    def find_chapter_by_pk_sk(self, pk: str, sk: str) -> Optional[Dict]:
        pk_clean = self._sanitize_path(pk)
        sk_clean = self._sanitize_path(sk)
        
        context_dir = self.local_base_dir / pk_clean / sk_clean / "metadata" / "details" / "chapter"
        
        if context_dir.exists():
            chapter_files = list(context_dir.glob("*.json"))
            if chapter_files:
                try:
                    with open(chapter_files[0], 'r', encoding='utf-8') as f:
                        chapter_data = json.load(f)
                    
                    if self.logger:
                        self.logger.info(f"📚 Auto-discovered: {chapter_data.get('chapter_name', 'Unknown')}")
                    
                    return chapter_data
                except Exception as e:
                    if self.logger:
                        self.logger.warning(f"Failed to read auto-discovered chapter: {e}")
        
        return None
    
    def load_chapter(self, pk: str, sk: str, chapter_ulid: str) -> Optional[Dict]:
        cache_key = f"{pk}:{sk}:{chapter_ulid}"
        if cache_key in self.chapter_cache:
            return self.chapter_cache[cache_key]
        
        local_file = self.find_local_chapter_file(pk, sk, chapter_ulid)
        if local_file:
            try:
                with open(local_file, 'r', encoding='utf-8') as f:
                    chapter_data = json.load(f)
                self.chapter_cache[cache_key] = chapter_data
                return chapter_data
            except Exception as e:
                if self.logger:
                    self.logger.warning(f"Failed to read local file: {e}")
        
        return None
    
    def extract_context_text(self, chapter_data: Dict) -> str:
        if not chapter_data:
            return ""
        
        parts = []
        
        if chapter_data.get('chapter_name'):
            parts.append(f"Chapter: {chapter_data['chapter_name']}")
        
        if chapter_data.get('summary'):
            parts.append(f"Summary: {chapter_data['summary']}")
        
        topics = chapter_data.get('topics', [])
        if topics:
            topic_names = []
            for t in topics:
                if isinstance(t, dict):
                    topic_names.append(t.get('topic_name', ''))
                elif isinstance(t, str):
                    topic_names.append(t)
            if topic_names:
                parts.append(f"Topics: {', '.join(topic_names)}")
        
        outcomes = chapter_data.get('learning_outcomes', [])
        if outcomes:
            parts.append(f"Learning Outcomes: {', '.join(outcomes)}")
        
        return "\n".join(parts)
    
    def validate_context_structure(self) -> bool:
        if not self.local_base_dir.exists():
            return False
        
        pk_dirs = [d for d in self.local_base_dir.iterdir() if d.is_dir() and not d.name.startswith('.')]
        
        if not pk_dirs:
            return False
        
        for pk_dir in pk_dirs[:3]:
            sk_dirs = [d for d in pk_dir.iterdir() if d.is_dir() and not d.name.startswith('.')]
            for sk_dir in sk_dirs[:3]:
                if (sk_dir / "metadata" / "details" / "chapter").exists():
                    return True
        
        return False


class Statistics:
    def __init__(self):
        self.reset()
    
    def reset(self):
        self.start_time = datetime.now()
        self.items_processed = 0
        self.successful_uploads = 0
        self.failed_uploads = 0
        self.aws_api_calls = 0
        self.s3_uploads = 0
        self.files_merged = 0
        self.files_moved = 0
        self.questions_generated = 0
        self.question_files_created = 0
        self.languages_processed = []
        self.content_categories = {}
        self.chapters_with_context = 0
        self.chapters_without_context = 0
        self.config_operations = 0
        self.failed_items = []
        self.dynamodb_writes = 0
    
    def add_s3_upload(self):
        self.s3_uploads += 1
    
    def add_file_merge(self):
        self.files_merged += 1
    
    def add_file_move(self):
        self.files_moved += 1
    
    def add_questions_generated(self, count: int, language: str, category: str = 'general'):
        self.questions_generated += count
        if language not in self.languages_processed:
            self.languages_processed.append(language)
        self.content_categories[category] = self.content_categories.get(category, 0) + count
    
    def add_question_file_created(self):
        self.question_files_created += 1
    
    def add_context_usage(self, used: bool):
        if used:
            self.chapters_with_context += 1
        else:
            self.chapters_without_context += 1
    
    def add_config_operation(self, op: str):
        self.config_operations += 1
    
    def add_aws_api_call(self):
        self.aws_api_calls += 1
    
    def add_failed_item(self, item_name: str, language: str, reason: str):
        self.failed_items.append({
            'item': item_name,
            'language': language,
            'reason': reason
        })
    
    def add_dynamodb_write(self, count: int = 1):
        self.dynamodb_writes += count
    
    def get_duration(self):
        return (datetime.now() - self.start_time).total_seconds()
    
    def display_summary(self):
        duration = self.get_duration()
        
        print("\n" + "="*80)
        print(f"{SYMBOLS['stats']} COMPREHENSIVE PIPELINE SUMMARY")
        print("="*80)
        
        if self.questions_generated > 0:
            print(f"\n{SYMBOLS['question']} Question Generation:")
            print(f"  {SYMBOLS['light']} Total questions: {self.questions_generated}")
            print(f"  {SYMBOLS['file']} Question files: {self.question_files_created}")
            print(f"  {SYMBOLS['bullet']} Languages: {', '.join(self.languages_processed)}")
            
            total_items = self.chapters_with_context + self.chapters_without_context
            if total_items > 0:
                print(f"\n  {SYMBOLS['book']} Context Usage:")
                pct = (self.chapters_with_context / total_items * 100)
                print(f"    With context: {self.chapters_with_context} ({pct:.1f}%)")
                print(f"    Without: {self.chapters_without_context} ({100-pct:.1f}%)")
            
            if self.content_categories:
                print(f"\n  {SYMBOLS['bullet']} By category:")
                for cat, count in self.content_categories.items():
                    print(f"    {cat}: {count} questions")
        
        if self.failed_items:
            print(f"\n{SYMBOLS['error']} Failed Items ({len(self.failed_items)}):")
            for failure in self.failed_items:
                print(f"  • {failure['item']} ({failure['language']}): {failure['reason']}")
        
        if self.s3_uploads > 0 or self.dynamodb_writes > 0:
            print(f"\n{SYMBOLS['cloud']} AWS Operations:")
            if self.s3_uploads > 0:
                print(f"  {SYMBOLS['upload']} S3 uploads: {self.s3_uploads}")
            if self.dynamodb_writes > 0:
                print(f"  {SYMBOLS['database']} DynamoDB writes: {self.dynamodb_writes}")
        
        if self.files_merged > 0 or self.files_moved > 0:
            print(f"\n{SYMBOLS['file']} File Operations:")
            print(f"  {SYMBOLS['merge']} Files merged: {self.files_merged}")
            print(f"  {SYMBOLS['arrow']} Files moved: {self.files_moved}")
        
        print(f"\n{SYMBOLS['clock']} Performance:")
        print(f"  {SYMBOLS['bullet']} Total time: {duration:.2f}s")
        print(f"  {SYMBOLS['bullet']} AWS API calls: {self.aws_api_calls}")
        
        print("="*80)


class Logger:
    def __init__(self, log_name: str = "amplify_uploader"):
        self.setup_logging(log_name)
    
    def setup_logging(self, log_name: str):
        log_dir = Path("logs")
        log_dir.mkdir(exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        log_file = log_dir / f"{log_name}_{timestamp}.log"
        
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_file, encoding='utf-8'),
                logging.StreamHandler()
            ]
        )
        
        self.logger = logging.getLogger(__name__)
        self.logger.info(f"Logging initialized - Log file: {log_file}")
        print(f"{SYMBOLS['info']} Log file: {log_file}")
    
    def info(self, message):
        self.logger.info(message)
    
    def error(self, message):
        self.logger.error(message)
    
    def warning(self, message):
        self.logger.warning(message)
    
    def debug(self, message):
        self.logger.debug(message)


class QuestionGenerator:
    """Multi-category question generator with optional chapter context"""
    
    def __init__(self, api_key: Optional[str] = None, logger: Optional[Logger] = None, 
                 stats: Optional[Statistics] = None, use_perplexity: bool = True,
                 context_local_dir: Optional[str] = None,
                 context_s3_bucket: Optional[str] = None,
                 context_s3_prefix: str = "admin-data"):
        
        if use_perplexity:
            self.api_key = api_key or os.getenv("PERPLEXITY_API_KEY")
            self.api_provider = "Perplexity"
            self.api_base = PERPLEXITY_API_BASE
            self.model = PERPLEXITY_MODEL
        else:
            self.api_key = api_key or os.getenv("OPENAI_API_KEY")
            self.api_provider = "OpenAI"
            self.api_base = None
            self.model = "gpt-4o"
        
        self.logger = logger or Logger("question_generator")
        self.stats = stats
        self.client = None
        self.retry_count = 3
        
        self.context_loader = None
        if context_local_dir or context_s3_bucket:
            self.context_loader = ChapterContextLoader(
                logger=logger,
                local_base_dir=context_local_dir or "context_output",
                s3_bucket=context_s3_bucket,
                s3_prefix=context_s3_prefix
            )
            
            if context_local_dir and self.context_loader.validate_context_structure():
                self.logger.info(f"📚 Context enabled and validated: {context_local_dir}")
            elif context_local_dir:
                self.logger.warning(f"⚠️ Context directory exists but no chapter files found")
            else:
                self.logger.info(f"📚 Context enabled (S3 only)")
        else:
            self.logger.info("ℹ️ Context disabled - questions will be generated without chapter context")
        
        if self.api_key and OpenAI is not None:
            try:
                if use_perplexity:
                    self.client = OpenAI(api_key=self.api_key, base_url=self.api_base)
                else:
                    self.client = OpenAI(api_key=self.api_key)
                self.logger.info(f"✅ {self.api_provider} API initialized (model: {self.model})")
            except Exception as e:
                self.logger.warning(f"API init failed: {e}")
                self.client = None
        else:
            self.logger.warning(f"No {self.api_provider} API key")
    
    def construct_s3_path(self, pk: str, sk: str, language: str, ulid: str) -> str:
        """
        Construct S3 path WITHOUT sanitization to match Flutter directly
        Flutter uses: public/assets/data/questions/{pk}/{sk}/{language}/
        """
        base_path = f"public/assets/data/questions/{pk}/{sk}/{language}"
        filename = f"questions_{ulid}.json"
        return f"{base_path}/{filename}"
    
    def get_language_name(self, code: str) -> str:
        language_map = {
            'eng': 'English', 'tam': 'Tamil', 'hin': 'Hindi', 'tel': 'Telugu',
            'mal': 'Malayalam', 'kan': 'Kannada', 'kor': 'Korean', 'mar': 'Marathi',
            'ben': 'Bengali', 'guj': 'Gujarati', 'pan': 'Punjabi'
        }
        return language_map.get(code, 'English')
    
    def _salvage_questions_from_broken_json(self, json_str: str) -> List[Dict]:
        salvaged = []
        question_blocks = []
        depth = 0
        current_block = ""
        in_string = False
        escape_next = False
        
        for i, char in enumerate(json_str):
            if escape_next:
                escape_next = False
                current_block += char
                continue
                
            if char == '\\':
                escape_next = True
                current_block += char
                continue
            
            if char == '"' and not escape_next:
                in_string = not in_string
            
            if not in_string:
                if char == '{':
                    if depth == 0:
                        current_block = "{"
                    else:
                        current_block += char
                    depth += 1
                elif char == '}':
                    depth -= 1
                    current_block += char
                    if depth == 0 and len(current_block) > 10:
                        question_blocks.append(current_block)
                        current_block = ""
                else:
                    if depth > 0:
                        current_block += char
            else:
                current_block += char
        
        for block in question_blocks:
            try:
                q = json.loads(block)
                if isinstance(q, dict) and 'question' in q:
                    salvaged.append(q)
            except json.JSONDecodeError:
                try:
                    question_match = re.search(r'"question"\s*:\s*"([^"]*(?:\\.[^"]*)*)"', block)
                    options_match = re.search(r'"options"\s*:\s*\[(.*?)\]', block, re.DOTALL)
                    answer_match = re.search(r'"answer"\s*:\s*"([^"]*(?:\\.[^"]*)*)"', block)
                    difficulty_match = re.search(r'"difficulty"\s*:\s*"([^"]*)"', block)
                    explanation_match = re.search(r'"explanation"\s*:\s*"([^"]*(?:\\.[^"]*)*)"', block)
                    tags_match = re.search(r'"tags"\s*:\s*\[(.*?)\]', block, re.DOTALL)
                    
                    if question_match and options_match and answer_match:
                        options_str = options_match.group(1)
                        options = []
                        for opt in re.findall(r'"([^"]*(?:\\.[^"]*)*)"', options_str):
                            options.append(opt)
                        
                        tags = []
                        if tags_match:
                            tags_str = tags_match.group(1)
                            for tag in re.findall(r'"([^"]*(?:\\.[^"]*)*)"', tags_str):
                                tags.append(tag)
                        
                        clean_q = {
                            "question": question_match.group(1),
                            "options": options[:4],
                            "answer": answer_match.group(1),
                            "difficulty": difficulty_match.group(1) if difficulty_match else "medium",
                            "explanation": explanation_match.group(1) if explanation_match else "See the correct answer above.",
                            "tags": tags if tags else ["general"]
                        }
                        
                        if len(clean_q["options"]) >= 4 and clean_q["answer"] and len(clean_q["tags"]) > 0:
                            salvaged.append(clean_q)
                            
                except Exception:
                    continue
        
        return salvaged
    
    def load_chapter_context(self, item: Dict) -> Optional[str]:
        if not self.context_loader:
            return None
            
        try:
            pk = item.get('pK', '')
            sk = item.get('sK', '')
            desc = item.get('desc', {})
            
            if isinstance(desc, str):
                desc = json.loads(desc)
            
            chapter_ulid = desc.get('chapter_ulid')
            
            if not chapter_ulid:
                self.logger.debug(f"No chapter_ulid, attempting auto-discovery")
                chapter_data = self.context_loader.find_chapter_by_pk_sk(pk, sk)
            else:
                chapter_data = self.context_loader.load_chapter(pk, sk, chapter_ulid)
            
            if not chapter_data:
                return None
            
            context_text = self.context_loader.extract_context_text(chapter_data)
            return context_text if context_text else None
        
        except Exception as e:
            self.logger.debug(f"Context load failed: {e}")
            return None
    
    def generate_questions_for_item(self, item: Dict, language: str, num_questions: int = 30, attempt: int = 1) -> Tuple[Optional[Path], int, Optional[str]]:
        try:
            if not self.client:
                return None, 0, "No API client available"
            
            pk = item.get('pK', '')
            sk = item.get('sK', '')
            
            if not pk or not sk:
                return None, 0, "Missing pK or sK"
            
            desc = item.get('desc', {})
            if isinstance(desc, str):
                try:
                    desc = json.loads(desc)
                except:
                    desc = {}
            
            content_category = desc.get('contentCategory', 'trivia')
            medium = desc.get('medium')
            
            chapter_context = self.load_chapter_context(item)
            has_context = chapter_context is not None
            
            if self.stats:
                self.stats.add_context_usage(has_context)
            
            if content_category == 'academic':
                board = desc.get('board', 'unknown')
                grade = desc.get('grade', 'unknown')
                subject = desc.get('subject', 'unknown')
                item_name = f"{board} {grade} {subject}"
                category = subject
            elif '=' in sk:
                item_name = sk.split('=', 1)[1]
                category = item.get('subCategory', 'general')
            else:
                item_name = sk
                category = item.get('subCategory', 'general')
            
            language_name = self.get_language_name(language)
            
            if language != 'eng':
                language_instruction = f"""
**LANGUAGE REQUIREMENT: Generate ALL content in {language_name}.**
- Questions, options, answers: {language_name} only
- Explanation, hint, tags, related_info: {language_name} only
"""
            else:
                language_instruction = ""
            
            context_section = ""
            
            # Add User Context (Intent)
            user_context = desc.get('userContext')
            if user_context:
                context_section += f"""
**USER CONTEXT (INTENT):**
The user specifically requested: "{user_context}"
Ensure questions relate to this context if possible.
"""
                self.logger.info(f"🎯 Using user context: {user_context}")

            if chapter_context:
                context_section += f"""
**CHAPTER CONTEXT:**
{chapter_context}

Use this context to:
- Focus on specific topics
- Align with learning outcomes
"""
                self.logger.info(f"📚 Using chapter context for {item_name}")
            
            prompt = f"""Generate exactly {num_questions} multiple-choice questions for "{item_name}" in category "{category}".
{context_section}
{language_instruction}

CRITICAL: Return ONLY valid JSON. Escape all special characters properly.
- Use \\n for newlines, \\" for quotes
- Keep explanations concise (1-2 sentences)
- Avoid apostrophes - use Unicode ' instead of '

Return ONLY this JSON array:
[
  {{
    "question": "question text",
    "options": ["opt1", "opt2", "opt3", "opt4"],
    "answer": "correct option",
    "difficulty": "easy|medium|hard",
    "explanation": "why this is correct",
    "hint": "helpful hint (optional)",
    "tags": ["topic1", "topic2"],
    "related_info": "interesting fact (optional)"
  }}
]

REQUIRED: explanation and tags must be present.
Keep all text simple and avoid complex punctuation."""
            
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
                top_p=0.9,
                max_tokens=4000
            )
            
            content = response.choices[0].message.content.strip()
            
            self.logger.debug(f"Raw API response (first 500 chars): {content[:500]}")
            
            start_idx = content.find('[')
            end_idx = content.rfind(']') + 1
            
            if start_idx == -1 or end_idx == 0:
                error_msg = "No JSON array found in response"
                self.logger.error(f"{error_msg}. Response preview: {content[:200]}")
                if attempt < self.retry_count:
                    self.logger.info(f"Retry attempt {attempt + 1}/{self.retry_count}")
                    time.sleep(1)
                    return self.generate_questions_for_item(item, language, num_questions, attempt + 1)
                return None, 0, error_msg
            
            json_str = content[start_idx:end_idx]
            
            try:
                questions = json.loads(json_str)
            except json.JSONDecodeError as je:
                error_msg = f"JSON parse error: {str(je)}"
                self.logger.warning(f"{error_msg}. Attempting to salvage valid questions...")
                
                questions = self._salvage_questions_from_broken_json(json_str)
                
                if not questions or len(questions) == 0:
                    self.logger.error(f"Could not salvage any questions from broken JSON")
                    if attempt < self.retry_count:
                        self.logger.info(f"Retry attempt {attempt + 1}/{self.retry_count}")
                        time.sleep(1)
                        return self.generate_questions_for_item(item, language, num_questions, attempt + 1)
                    return None, 0, error_msg
                
                self.logger.info(f"✓ Salvaged {len(questions)} questions from broken JSON")
            
            if not isinstance(questions, list):
                error_msg = f"Response is not a list (type: {type(questions).__name__})"
                self.logger.error(error_msg)
                if attempt < self.retry_count:
                    self.logger.info(f"Retry attempt {attempt + 1}/{self.retry_count}")
                    time.sleep(1)
                    return self.generate_questions_for_item(item, language, num_questions, attempt + 1)
                return None, 0, error_msg
            
            valid_questions = []
            invalid_count = 0
            
            for idx, q in enumerate(questions):
                if not isinstance(q, dict):
                    invalid_count += 1
                    self.logger.warning(f"Question {idx} is not a dict")
                    continue
                
                required = ['question', 'options', 'answer', 'explanation', 'tags']
                missing = [key for key in required if key not in q]
                if missing:
                    invalid_count += 1
                    self.logger.warning(f"Question {idx} missing fields: {missing}")
                    continue
                
                opts = q.get('options', [])
                if not isinstance(opts, list) or len(opts) < 4:
                    invalid_count += 1
                    self.logger.warning(f"Question {idx} has invalid options")
                    continue
                
                ans = q.get('answer')
                if ans not in opts:
                    self.logger.warning(f"Question {idx}: Answer not in options, fixing...")
                    opts[0] = ans
                
                tags = q.get('tags', [])
                if not isinstance(tags, list):
                    tags = []
                
                valid_q = {
                    "questionid": str(ULID()),
                    "question": q.get('question'),
                    "options": opts[:4],
                    "answer": ans,
                    "difficulty": q.get('difficulty', 'medium').lower(),
                    "context": category,
                    "language": language,
                    "contentCategory": content_category,
                    "explanation": q.get('explanation', ''),
                    "hint": q.get('hint'),
                    "tags": tags,
                    "related_info": q.get('related_info')
                }
                
                if has_context:
                    valid_q['has_chapter_context'] = True
                    valid_q['context_source'] = 'pdf_index'
                
                if content_category == 'academic':
                    valid_q['board'] = desc.get('board', '')
                    valid_q['grade'] = desc.get('grade', '')
                    valid_q['subject'] = desc.get('subject', '')
                    if medium:
                        valid_q['medium'] = medium
                
                valid_questions.append(valid_q)
            
            self.logger.info(f"Validation: {len(valid_questions)} valid, {invalid_count} invalid out of {len(questions)} total")
            
            min_questions = 20
            if len(valid_questions) < min_questions:
                error_msg = f"Too few valid questions ({len(valid_questions)}/{num_questions}, need at least {min_questions})"
                self.logger.error(error_msg)
                if attempt < self.retry_count:
                    self.logger.info(f"Retry attempt {attempt + 1}/{self.retry_count}")
                    time.sleep(1)
                    return self.generate_questions_for_item(item, language, num_questions, attempt + 1)
                return None, 0, error_msg
            
            if len(valid_questions) < num_questions:
                self.logger.warning(f"Generated {len(valid_questions)}/{num_questions} questions (some were malformed but continuing)")
            
            file_ulid = str(ULID())
            s3_key = self.construct_s3_path(pk, sk, language, file_ulid)
            
            # Create local path matching S3 structure (no sanitization)
            relative_path = s3_key.replace('public/assets/data/questions/', '')
            base_dir = Path("public/assets/data/questions")
            local_path = base_dir / relative_path
            
            local_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(local_path, "w", encoding="utf-8") as f:
                json.dump(valid_questions, f, ensure_ascii=False, indent=2)
            
            context_msg = " (with context)" if has_context else ""
            partial_msg = f" ({len(valid_questions)}/{num_questions})" if len(valid_questions) < num_questions else ""
            self.logger.info(f"✅ Generated {len(valid_questions)} {language_name} questions for {item_name}{context_msg}{partial_msg}")
            
            if self.stats:
                self.stats.add_questions_generated(len(valid_questions), language, content_category)
                self.stats.add_question_file_created()
            
            return local_path, len(valid_questions), None
            
        except json.JSONDecodeError as e:
            error_msg = f"JSON decode error: {str(e)}"
            self.logger.error(error_msg)
            if attempt < self.retry_count:
                self.logger.info(f"Retry attempt {attempt + 1}/{self.retry_count}")
                time.sleep(1)
                return self.generate_questions_for_item(item, language, num_questions, attempt + 1)
            return None, 0, error_msg
        except Exception as e:
            error_msg = f"Generation error: {str(e)}"
            self.logger.error(error_msg)
            return None, 0, error_msg


class AmplifyDynamoDBUploader:
    """Enhanced uploader with improved table discovery and validation"""
    
    def __init__(self, use_perplexity: bool = True, 
                 context_local_dir: Optional[str] = None,
                 context_s3_bucket: Optional[str] = None,
                 context_s3_prefix: str = "admin-data"):
        self.stats = Statistics()
        self.logger = Logger()
        self.setup_directories()
        self.setup_signal_handlers()
        
        self.dynamodb_client = None
        self.dynamodb_resource = None
        self.s3_client = None
        
# Add after other imports
try:
    from improved_config import ImprovedPipelineConfig
    IMPROVED_CONFIG_AVAILABLE = True
except ImportError:
    IMPROVED_CONFIG_AVAILABLE = False
    print("⚠️  improved_config.py not found - using fallback config method")

    def parse_amplify_config(self, amplify_file_path: str) -> Dict[str, Any]:
        """
        Parse Amplify configuration - now supports improved_config.py
        """
        try:
            print(f"{SYMBOLS['config']} Parsing Amplify config...")
            
            # Method 1: Try improved_config.py first (BEST)
            if IMPROVED_CONFIG_AVAILABLE:
                try:
                    print(f"{SYMBOLS['info']} Using improved_config.py for auto-extraction...")
                    config_loader = ImprovedPipelineConfig(amplify_file_path)
                    
                    # Save extracted config for inspection
                    config_loader.save_extracted_config("../output/amplify_extracted.json")
                    
                    # Convert to format expected by rest of script
                    amplify_config = config_loader.config['amplify']
                    
                    converted = {
                        'data': {
                            'url': amplify_config['appsync']['url'],
                            'aws_region': amplify_config['region'],
                            'api_key': amplify_config['appsync']['api_key'],
                            'default_authorization_type': amplify_config['appsync']['default_auth']
                        },
                        'auth': {
                            'user_pool_id': amplify_config['cognito']['user_pool_id'],
                            'aws_region': amplify_config['cognito']['region']
                        },
                        'storage': {
                            'aws_region': amplify_config['region'],
                            'bucket_name': list(amplify_config['buckets'].values())[0]['bucket_name'] if amplify_config['buckets'] else '',
                            'buckets': [
                                {
                                    'name': alias,
                                    'bucket_name': info['bucket_name'],
                                    'aws_region': info['region']
                                }
                                for alias, info in amplify_config['buckets'].items()
                            ]
                        },
                        '_metadata': {
                            'app_id': amplify_config['app_id'],
                            'models': amplify_config['models']
                        }
                    }
                    
                    self.config = converted
                    print(f"{SYMBOLS['success']} Config loaded via improved_config.py")
                    return converted
                    
                except Exception as e:
                    print(f"{SYMBOLS['warning']} improved_config.py failed: {e}")
                    print(f"{SYMBOLS['info']} Falling back to manual parsing...")
            
            # Method 2: Check for pre-extracted JSON
            extracted_path = Path("../output/amplify_extracted.json")
            if extracted_path.exists():
                print(f"{SYMBOLS['info']} Found amplify_extracted.json")
                with open(extracted_path, 'r', encoding='utf-8') as f:
                    extracted = json.load(f)
                
                # Convert from improved_config format
                if 'appsync' in extracted and 'buckets' in extracted:
                     # ... (same conversion as above)
                     pass
            
            # Method 3: Fallback to parsing dart file directly
            print(f"{SYMBOLS['info']} Parsing {amplify_file_path} directly...")
            with open(amplify_file_path, 'r', encoding='utf-8') as file:
                content = file.read()
            
            json_start = content.find('{')
            json_end = content.rfind('}') + 1
            json_str = content[json_start:json_end]
            config = json.loads(json_str)
            
            self.config = config
            print(f"{SYMBOLS['success']} Config parsed from dart file")
            return config
            
        except Exception as e:
            print(f"{SYMBOLS['error']} Config parse failed: {e}")
            raise
        self.s3_info = None
        
        self.question_generator = QuestionGenerator(
            logger=self.logger, 
            stats=self.stats, 
            use_perplexity=use_perplexity,
            context_local_dir=context_local_dir,
            context_s3_bucket=context_s3_bucket,
            context_s3_prefix=context_s3_prefix
        )
    
    def setup_directories(self):
        self.output_dir = Path("output")
        self.charts_dir = Path("charts")
        
        for directory in [self.output_dir, self.charts_dir]:
            directory.mkdir(exist_ok=True)
        
        self.logger.info(f"Output directories ready")
    
    def setup_signal_handlers(self):
        def signal_handler(sig, frame):
            print(f"\n\n{SYMBOLS['warning']} Process interrupted")
            self.stats.display_summary()
            sys.exit(0)
        
        signal.signal(signal.SIGINT, signal_handler)
    
    def print_header(self, title):
        print("\n" + "="*60)
        print(f"{SYMBOLS['target']} {title.upper()}")
        print("="*60)
    
    def print_step(self, step_num, description):
        print(f"\n{SYMBOLS['arrow']} Step {step_num}: {description}")
    
    def backup_file(self, file_path: str) -> Optional[str]:
        try:
            if not os.path.exists(file_path):
                return None
            
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_path = f"{file_path}.backup_{timestamp}"
            
            shutil.copy2(file_path, backup_path)
            print(f"{SYMBOLS['success']} Backup: {backup_path}")
            self.logger.info(f"Created backup: {backup_path}")
            
            return backup_path
        except Exception as e:
            print(f"{SYMBOLS['warning']} Backup failed: {e}")
            return None
    
    def merge_json_files(self, ref_data_path: str, delta_path: str) -> bool:
        try:
            print(f"\n{SYMBOLS['merge']} Merging delta into ref_data.json...")
            
            if os.path.exists(ref_data_path):
                with open(ref_data_path, 'r', encoding='utf-8') as f:
                    ref_data = json.load(f)
                
                if not isinstance(ref_data, list):
                    print(f"{SYMBOLS['error']} ref_data.json must be array")
                    return False
                
                print(f"{SYMBOLS['info']} Loaded {len(ref_data)} items from ref_data.json")
            else:
                ref_data = []
                print(f"{SYMBOLS['info']} Creating new ref_data.json")
            
            if not os.path.exists(delta_path):
                print(f"{SYMBOLS['error']} Delta not found: {delta_path}")
                return False
            
            with open(delta_path, 'r', encoding='utf-8') as f:
                delta_data = json.load(f)
            
            if not isinstance(delta_data, list):
                print(f"{SYMBOLS['error']} Delta must be array")
                return False
            
            print(f"{SYMBOLS['info']} Loaded {len(delta_data)} items from delta")
            
            existing_items = {}
            for i, item in enumerate(ref_data):
                if 'pK' in item and 'sK' in item:
                    key = (item['pK'], item['sK'])
                    existing_items[key] = i
            
            added_count = 0
            updated_count = 0
            
            for delta_item in delta_data:
                if 'pK' not in delta_item or 'sK' not in delta_item:
                    continue
                
                key = (delta_item['pK'], delta_item['sK'])
                
                if key in existing_items:
                    ref_data[existing_items[key]] = delta_item
                    updated_count += 1
                else:
                    ref_data.append(delta_item)
                    added_count += 1
            
            print(f"{SYMBOLS['success']} Merge complete:")
            print(f"  Added: {added_count}, Updated: {updated_count}, Total: {len(ref_data)}")
            
            self.backup_file(ref_data_path)
            
            with open(ref_data_path, 'w', encoding='utf-8') as f:
                json.dump(ref_data, f, indent=2, ensure_ascii=False)
            
            print(f"{SYMBOLS['success']} Updated: {ref_data_path}")
            self.logger.info(f"Merged {added_count} new, {updated_count} updated")
            self.stats.add_file_merge()
            
            return True
        except Exception as e:
            print(f"{SYMBOLS['error']} Merge failed: {e}")
            return False
    
    def generate_questions_from_delta(self, delta_path: str) -> Tuple[Dict[str, Dict], bool]:
        try:
            if not self.question_generator.client:
                print(f"{SYMBOLS['warning']} API client not available")
                return {}, False
            
            if not os.path.exists(delta_path):
                print(f"{SYMBOLS['error']} Delta not found")
                return {}, False
            
            with open(delta_path, 'r', encoding='utf-8') as f:
                delta_data = json.load(f)
            
            if not isinstance(delta_data, list) or len(delta_data) == 0:
                print(f"{SYMBOLS['warning']} No items in delta")
                return {}, False
            
            print(f"\n{SYMBOLS['question']} Generating questions for {len(delta_data)} items...")
            print(f"{SYMBOLS['info']} Categories: Trivia, Academic, Exam, Cert")
            print(f"{SYMBOLS['flashcard']} Fields: explanation, hint, tags, related_info")
            if self.question_generator.context_loader:
                print(f"{SYMBOLS['book']} Context: Enabled")
            else:
                print(f"{SYMBOLS['info']} Context: Disabled")
            
            results = {}
            total_items = len(delta_data)
            all_succeeded = True
            
            for idx, item in enumerate(delta_data, 1):
                try:
                    desc = item.get('desc', {})
                    if isinstance(desc, str):
                        desc = json.loads(desc)
                    
                    if not isinstance(desc, dict):
                        continue
                    
                    content_category = desc.get('contentCategory', 'trivia')
                    default_lang = desc.get('defaultLang', 'eng')
                    other_langs = desc.get('otherLangs', [])
                    languages_to_generate = [default_lang] + (other_langs if isinstance(other_langs, list) else [])
                    
                    pk = item.get('pK', '')
                    sk = item.get('sK', '')
                    
                    if content_category == 'academic':
                        board = desc.get('board', 'unknown')
                        grade = desc.get('grade', 'unknown')
                        subject = desc.get('subject', 'unknown')
                        item_name = f"{board} {grade} {subject}"
                        print(f"\n{SYMBOLS['info']} Item {idx}/{total_items}: {item_name}")
                        print(f"  {SYMBOLS['academic']} Category: {content_category}")
                    else:
                        item_name = sk.split('=', 1)[1] if '=' in sk else sk
                        print(f"\n{SYMBOLS['info']} Item {idx}/{total_items}: {item_name}")
                        print(f"  {SYMBOLS['bullet']} Category: {content_category}")
                    
                    print(f"  {SYMBOLS['light']} Languages: {', '.join([self.question_generator.get_language_name(l) for l in languages_to_generate])}")
                    
                    item_failed = False
                    
                    for language in languages_to_generate:
                        lang_name = self.question_generator.get_language_name(language)
                        
                        file_path, num_questions, error_msg = self.question_generator.generate_questions_for_item(
                            item, language, num_questions=30
                        )
                        
                        if file_path and num_questions > 0:
                            key = language
                            if key not in results:
                                results[key] = {'questions': 0, 'files': 0}
                            results[key]['questions'] += num_questions
                            results[key]['files'] += 1
                            
                            if num_questions < 30:
                                print(f"    ⚠️ {lang_name}: {num_questions} questions (partial - some malformed)")
                            else:
                                print(f"    {SYMBOLS['success']} {lang_name}: {num_questions} questions")
                        else:
                            all_succeeded = False
                            item_failed = True
                            failure_reason = error_msg or "Unknown error"
                            print(f"    {SYMBOLS['error']} {lang_name}: failed - {failure_reason}")
                            self.stats.add_failed_item(item_name, lang_name, failure_reason)
                        
                        time.sleep(0.8)
                    
                    if item_failed:
                        print(f"  {SYMBOLS['warning']} Item had failures!")
                        
                except Exception as e:
                    self.logger.error(f"Item {idx} error: {e}")
                    all_succeeded = False
                    continue
            
            print(f"\n{SYMBOLS['success']} Generation complete")
            
            if results:
                print(f"\n{SYMBOLS['stats']} Summary:")
                for lang, data in results.items():
                    lang_name = self.question_generator.get_language_name(lang)
                    print(f"  {lang_name}: {data['questions']} questions in {data['files']} files")
            
            return results, all_succeeded
        except Exception as e:
            print(f"{SYMBOLS['error']} Generation error: {e}")
            return {}, False
    
    def move_file_to_moved_data(self, file_path: str, moved_data_dir: str = "moved_data") -> bool:
        try:
            if not os.path.exists(file_path):
                return False
            
            moved_path = Path(moved_data_dir)
            moved_path.mkdir(parents=True, exist_ok=True)
            
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            stem = Path(file_path).stem
            suffix = Path(file_path).suffix
            new_filename = f"{stem}_{timestamp}{suffix}"
            destination = moved_path / new_filename
            
            shutil.move(file_path, destination)
            
            print(f"{SYMBOLS['success']} Moved: {file_path} → {destination}")
            self.logger.info(f"Moved to {destination}")
            self.stats.add_file_move()
            
            return True
        except Exception as e:
            print(f"{SYMBOLS['error']} Move failed: {e}")
            return False
    
    def validate_aws_credentials(self) -> Tuple[bool, str]:
        try:
            print(f"{SYMBOLS['gear']} Validating AWS credentials...")
            
            session = boto3.Session()
            credentials = session.get_credentials()
            
            if not credentials:
                return False, "No AWS credentials found"
            
            sts = session.client('sts')
            identity = sts.get_caller_identity()
            
            print(f"{SYMBOLS['success']} AWS credentials validated")
            print(f"  Account: {identity.get('Account', 'N/A')}")
            
            return True, "AWS credentials validated"
        except Exception as e:
            return False, f"Credential error: {e}"
    
    def parse_amplify_config(self, amplify_file_path: str) -> Dict[str, Any]:
        """
        Parse Amplify configuration - supports both formats:
        1. amplify_extracted.json (with appsync/cognito/buckets structure)
        2. amplify_outputs.dart (original Dart file)
        """
        try:
            print(f"{SYMBOLS['config']} Parsing Amplify config...")
            
            # Check for extracted config first
            extracted_path = Path("amplify_extracted.json")
            if extracted_path.exists():
                print(f"{SYMBOLS['info']} Found amplify_extracted.json")
                with open(extracted_path, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                
                # Check if it's the improved_config.py format (has appsync key)
                if 'appsync' in config:
                    print(f"{SYMBOLS['info']} Converting improved_config.py format...")
                    # Convert to expected format
                    appsync = config.get('appsync', {})
                    cognito = config.get('cognito', {})
                    buckets_dict = config.get('buckets', {})
                    
                    converted = {
                        'data': {
                            'url': appsync.get('url'),
                            'aws_region': appsync.get('region'),
                            'api_key': appsync.get('api_key'),
                            'default_authorization_type': appsync.get('default_auth', 'AMAZON_COGNITO_USER_POOLS'),
                            'authorization_types': appsync.get('auth_types', ['API_KEY', 'AWS_IAM'])
                        },
                        'auth': {
                            'user_pool_id': cognito.get('user_pool_id'),
                            'aws_region': cognito.get('region'),
                            'user_pool_client_id': cognito.get('user_pool_client_id'),
                            'identity_pool_id': cognito.get('identity_pool_id')
                        }
                    }
                    
                    # Convert buckets
                    if buckets_dict:
                        bucket_list = []
                        first_bucket = None
                        for alias, bucket_info in buckets_dict.items():
                            bucket_list.append({
                                'name': alias,
                                'bucket_name': bucket_info.get('bucket_name'),
                                'aws_region': bucket_info.get('region')
                            })
                            if first_bucket is None:
                                first_bucket = bucket_info.get('bucket_name')
                        
                        converted['storage'] = {
                            'aws_region': config.get('region', 'us-east-1'),
                            'bucket_name': first_bucket,
                            'buckets': bucket_list
                        }
                    
                    config = converted
                    print(f"{SYMBOLS['success']} Config converted to standard format")
                elif 'data' in config and 'url' in config.get('data', {}):
                    print(f"{SYMBOLS['success']} Config already in standard format")
                else:
                    print(f"{SYMBOLS['warning']} Unrecognized format, parsing dart file instead")
                    config = None
                
                if config:
                    self.config = config
                    self.stats.add_config_operation("Loaded extracted config")
                    return config
            
            # Fall back to parsing the dart file
            print(f"{SYMBOLS['info']} Parsing {amplify_file_path}...")
            with open(amplify_file_path, 'r', encoding='utf-8') as file:
                content = file.read()
            
            json_start = content.find('{')
            json_end = content.rfind('}') + 1
            json_str = content[json_start:json_end]
            config = json.loads(json_str)
            
            self.config = config
            self.stats.add_config_operation("Parsed config from dart file")
            
            print(f"{SYMBOLS['success']} Config parsed from dart file")
            return config
        except Exception as e:
            print(f"{SYMBOLS['error']} Config parse failed: {e}")
            raise
    
    def _print_available_tables(self, all_tables: List[str], model_name: str):
        """Print available tables for debugging"""
        print(f"\n{SYMBOLS['info']} Available tables in region:")
        
        model_lower = model_name.lower()
        related = [t for t in all_tables if model_lower.split('-')[0] in t.lower()]
        
        if related:
            print(f"\n{SYMBOLS['bullet']} Tables possibly related to '{model_name}':")
            for table in related[:10]:
                print(f"  • {table}")
        
        print(f"\n{SYMBOLS['bullet']} All tables (showing first 20):")
        for table in all_tables[:20]:
            print(f"  • {table}")
        
        if len(all_tables) > 20:
            print(f"  ... and {len(all_tables) - 20} more")
    
    def _find_table_by_model_and_api_id(self, model_name: str, api_id: str, region: str) -> Optional[str]:
        """Find DynamoDB table matching model name and API ID"""
        try:
            if not self.dynamodb_client:
                self.dynamodb_client = boto3.client('dynamodb', region_name=region)
            
            print(f"{SYMBOLS['gear']} Searching for table: {model_name}")
            print(f"{SYMBOLS['info']} Strategy 1: API ID match ({api_id})")
            print(f"{SYMBOLS['info']} Strategy 2: List all matching model names")
            
            all_tables = []
            paginator = self.dynamodb_client.get_paginator('list_tables')
            for page in paginator.paginate():
                all_tables.extend(page['TableNames'])
            
            print(f"{SYMBOLS['info']} Found {len(all_tables)} total tables in region")
            
            model_lower = model_name.lower()
            api_id_lower = api_id.lower()
            
            for table_name in all_tables:
                table_lower = table_name.lower()
                
                if (table_lower.startswith(model_lower) and 
                    api_id_lower in table_lower and 
                    table_lower.endswith('-none')):
                    print(f"{SYMBOLS['success']} Found via API ID match: {table_name}")
                    return table_name
            
            matching_tables = []
            for table_name in all_tables:
                table_lower = table_name.lower()
                
                if table_lower.startswith(model_lower) and table_lower.endswith('-none'):
                    matching_tables.append(table_name)
            
            if not matching_tables:
                print(f"{SYMBOLS['error']} No tables found matching model: {model_name}")
                self._print_available_tables(all_tables, model_name)
                return None
            
            if len(matching_tables) == 1:
                print(f"{SYMBOLS['success']} Found single matching table: {matching_tables[0]}")
                return matching_tables[0]
            
            print(f"\n{SYMBOLS['warning']} Found {len(matching_tables)} matching tables:")
            for idx, table in enumerate(matching_tables, 1):
                print(f"  {idx}. {table}")
            
            print(f"\n{SYMBOLS['info']} API ID from config: {api_id}")
            print(f"{SYMBOLS['target']} Which table should be used?")
            
            try:
                choice = int(input(f"Enter number (1-{len(matching_tables)}): ").strip())
                if 1 <= choice <= len(matching_tables):
                    selected = matching_tables[choice - 1]
                    print(f"{SYMBOLS['success']} Selected: {selected}")
                    return selected
            except:
                pass
            
            print(f"{SYMBOLS['warning']} Using first match: {matching_tables[0]}")
            return matching_tables[0]
            
        except Exception as e:
            print(f"{SYMBOLS['error']} Error searching for table: {e}")
            return None
    
    def get_table_info_from_config(self, config: Dict[str, Any], model_name: str) -> Dict[str, str]:
        """Extract table info with better error messages"""
        try:
            region = (config.get('auth', {}).get('aws_region') or 
                     config.get('data', {}).get('aws_region') or 
                     'us-east-1')
            
            data_config = config.get('data', {})
            api_url = data_config.get('url', '')
            
            app_id = None
            if api_url:
                match = re.search(r'https://([a-z0-9]+)\.appsync-api', api_url)
                if match:
                    app_id = match.group(1)
                    print(f"{SYMBOLS['info']} AppSync API ID: {app_id}")
            
            if not app_id:
                print(f"{SYMBOLS['error']} Could not extract API ID from GraphQL URL")
                print(f"{SYMBOLS['info']} URL found: {api_url}")
                raise Exception("Could not extract API ID from config")
            
            print(f"{SYMBOLS['search']} Looking for table: {model_name}...")
            table_name = self._find_table_by_model_and_api_id(model_name, app_id, region)
            
            if not table_name:
                print(f"\n{SYMBOLS['error']} CONFIGURATION ERROR")
                print(f"  Model name: {model_name}")
                print(f"  API ID: {app_id}")
                print(f"  Region: {region}")
                print(f"\n{SYMBOLS['info']} Possible solutions:")
                print(f"  1. Check if model name is correct in amplify_outputs.dart")
                print(f"  2. Verify the table exists in DynamoDB")
                print(f"  3. Run: aws dynamodb list-tables --region {region}")
                raise Exception(f"Table not found for model {model_name}")
            
            table_info = {
                'table_name': table_name,
                'region': region,
                'model_name': model_name,
                'app_id': app_id
            }
            
            self.table_info = table_info
            self.stats.add_config_operation("Extracted table info")
            
            print(f"{SYMBOLS['success']} Table: {table_name}")
            print(f"{SYMBOLS['info']} Region: {region}")
            
            return table_info
            
        except Exception as e:
            print(f"{SYMBOLS['error']} Table extraction failed: {e}")
            raise
    
    def get_s3_info_from_config(self, config: Dict[str, Any], bucket_alias: str) -> Optional[Dict[str, str]]:
        """Extract S3 info with better error messages"""
        try:
            storage_config = config.get('storage', {})
            
            if not storage_config:
                print(f"{SYMBOLS['warning']} No storage configuration found")
                print(f"{SYMBOLS['info']} S3 uploads will be skipped")
                return None
            
            region = storage_config.get('aws_region', 'us-east-1')
            buckets = storage_config.get('buckets', [])
            
            print(f"{SYMBOLS['search']} Looking for bucket: {bucket_alias}...")
            
            bucket_name = None
            for bucket in buckets:
                if bucket.get('name') == bucket_alias:
                    bucket_name = bucket.get('bucket_name')
                    print(f"{SYMBOLS['success']} Found bucket in config")
                    break
            
            if not bucket_name:
                bucket_name = storage_config.get('bucket_name')
            
            if not bucket_name:
                print(f"{SYMBOLS['warning']} Bucket '{bucket_alias}' not found in config")
                print(f"{SYMBOLS['info']} Available buckets:")
                for bucket in buckets:
                    print(f"  • {bucket.get('name')}")
                print(f"{SYMBOLS['info']} S3 uploads will be skipped")
                return None
            
            s3_info = {
                'bucket_name': bucket_name,
                'region': region,
                'alias': bucket_alias
            }
            
            self.s3_info = s3_info
            self.stats.add_config_operation("Extracted S3 info")
            
            print(f"{SYMBOLS['success']} Bucket: {bucket_name}")
            print(f"{SYMBOLS['info']} Region: {region}")
            
            return s3_info
            
        except Exception as e:
            print(f"{SYMBOLS['error']} S3 extraction failed: {e}")
            print(f"{SYMBOLS['info']} S3 uploads will be skipped")
            return None
    
    def validate_configuration(self, model_name: str, bucket_alias: str) -> bool:
        """Validate that the specified model and bucket exist and are accessible"""
        print(f"\n{SYMBOLS['gear']} Validating Configuration...")
        print("="*70)
        
        validation_passed = True
        
        print(f"\n{SYMBOLS['database']} DynamoDB Model: {model_name}")
        
        if not self.table_info:
            print(f"  {SYMBOLS['error']} Table info not extracted yet")
            validation_passed = False
        else:
            table_name = self.table_info.get('table_name')
            if table_name:
                print(f"  {SYMBOLS['success']} Table: {table_name}")
                print(f"  {SYMBOLS['info']} Region: {self.table_info.get('region')}")
                
                try:
                    self.dynamodb_client.describe_table(TableName=table_name)
                    print(f"  {SYMBOLS['success']} Table is accessible")
                except Exception as e:
                    print(f"  {SYMBOLS['error']} Cannot access table: {e}")
                    validation_passed = False
            else:
                print(f"  {SYMBOLS['error']} Table name not found")
                validation_passed = False
        
        print(f"\n{SYMBOLS['cloud']} S3 Bucket: {bucket_alias}")
        
        if not self.s3_info:
            print(f"  {SYMBOLS['warning']} S3 info not found (uploads will be skipped)")
        else:
            bucket_name = self.s3_info.get('bucket_name')
            if bucket_name:
                print(f"  {SYMBOLS['success']} Bucket: {bucket_name}")
                print(f"  {SYMBOLS['info']} Region: {self.s3_info.get('region')}")
                
                try:
                    self.s3_client.head_bucket(Bucket=bucket_name)
                    print(f"  {SYMBOLS['success']} Bucket is accessible")
                except Exception as e:
                    print(f"  {SYMBOLS['error']} Cannot access bucket: {e}")
                    print(f"  {SYMBOLS['info']} S3 uploads will fail")
            else:
                print(f"  {SYMBOLS['warning']} Bucket name not found")
        
        print("\n" + "="*70)
        
        if validation_passed:
            print(f"{SYMBOLS['success']} Configuration validated successfully")
        else:
            print(f"{SYMBOLS['error']} Configuration validation failed")
            print(f"{SYMBOLS['info']} Check your amplify_outputs.dart file")
        
        return validation_passed
    
    def initialize_aws_clients(self, region: str):
        try:
            print(f"{SYMBOLS['cloud']} Initializing AWS clients...")
            
            self.dynamodb_resource = boto3.resource('dynamodb', region_name=region)
            self.dynamodb_client = boto3.client('dynamodb', region_name=region)
            self.s3_client = boto3.client('s3', region_name=region)
            
            print(f"{SYMBOLS['success']} AWS clients ready")
        except Exception as e:
            print(f"{SYMBOLS['error']} Client init failed: {e}")
            raise
    
    def upload_structured_directory_to_s3(self, local_base_dir: str, bucket_name: str) -> Tuple[bool, Dict]:
        try:
            local_path = Path(local_base_dir)
            if not local_path.exists():
                return False, {}
            
            print(f"{SYMBOLS['upload']} Uploading to S3...")
            
            if not self.s3_client:
                region = self.s3_info.get('region', 'us-east-1') if self.s3_info else 'us-east-1'
                self.initialize_aws_clients(region)
            
            all_files = list(local_path.rglob('*.json'))
            
            if not all_files:
                return True, {}
            
            print(f"{SYMBOLS['info']} Found {len(all_files)} files")
            
            upload_results = {
                'successful_uploads': 0,
                'failed_uploads': 0,
                'uploaded_files': [],
                'failed_files': [],
                'total_size': 0
            }
            
            for i, file_path in enumerate(all_files):
                try:
                    relative_path = file_path.relative_to(local_path)
                    s3_key = f"public/assets/data/questions/{relative_path}".replace('\\', '/')
                    
                    file_size = file_path.stat().st_size
                    upload_results['total_size'] += file_size
                    
                    with open(file_path, 'rb') as file:
                        self.s3_client.upload_fileobj(file, bucket_name, s3_key)
                        self.stats.add_aws_api_call()
                        self.stats.add_s3_upload()
                    
                    upload_results['successful_uploads'] += 1
                    upload_results['uploaded_files'].append({
                        'local_path': str(file_path),
                        's3_key': s3_key,
                        'size': file_size
                    })
                    
                    if (i + 1) % 10 == 0:
                        print(f"  Uploaded {i + 1}/{len(all_files)} files...")
                        
                except Exception as e:
                    upload_results['failed_uploads'] += 1
                    upload_results['failed_files'].append({
                        'local_path': str(file_path),
                        'error': str(e)
                    })
            
            print(f"\n{SYMBOLS['success']} Upload complete")
            print(f"  Successful: {upload_results['successful_uploads']}, Failed: {upload_results['failed_uploads']}")
            
            total_mb = upload_results['total_size'] / (1024 * 1024)
            print(f"  Total size: {total_mb:.2f} MB")
            
            return upload_results['failed_uploads'] == 0, upload_results
        except Exception as e:
            print(f"{SYMBOLS['error']} Upload error: {e}")
            return False, {}
    
    def batch_write_to_dynamodb(self, items: List[Dict], table_name: str) -> Tuple[bool, Dict]:
        try:
            print(f"\n{SYMBOLS['database']} Writing to DynamoDB...")
            
            if not self.dynamodb_resource:
                print(f"{SYMBOLS['error']} DynamoDB client not initialized")
                return False, {}
            
            table = self.dynamodb_resource.Table(table_name)
            
            results = {
                'successful_writes': 0,
                'failed_writes': 0,
                'total_items': len(items),
                'failed_items': []
            }
            
            batch_size = 25
            
            for i in range(0, len(items), batch_size):
                batch = items[i:i + batch_size]
                
                try:
                    with table.batch_writer() as batch_writer:
                        for item in batch:
                            if 'createdAt' not in item:
                                item['createdAt'] = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3] + 'Z'
                            if 'updatedAt' not in item:
                                item['updatedAt'] = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3] + 'Z'
                            
                            batch_writer.put_item(Item=item)
                            results['successful_writes'] += 1
                            self.stats.add_aws_api_call()
                            self.stats.add_dynamodb_write()
                    
                    if (i + batch_size) % 100 == 0:
                        print(f"  Written {min(i + batch_size, len(items))}/{len(items)} items...")
                        
                except ClientError as e:
                    error_code = e.response['Error']['Code']
                    error_msg = e.response['Error']['Message']
                    print(f"{SYMBOLS['error']} Batch write failed: {error_code} - {error_msg}")
                    
                    for item in batch:
                        results['failed_writes'] += 1
                        results['failed_items'].append({
                            'pK': item.get('pK', 'unknown'),
                            'sK': item.get('sK', 'unknown'),
                            'error': error_msg
                        })
                except Exception as e:
                    print(f"{SYMBOLS['error']} Unexpected error: {e}")
                    for item in batch:
                        results['failed_writes'] += 1
                        results['failed_items'].append({
                            'pK': item.get('pK', 'unknown'),
                            'sK': item.get('sK', 'unknown'),
                            'error': str(e)
                        })
            
            print(f"\n{SYMBOLS['success']} DynamoDB write complete")
            print(f"  Successful: {results['successful_writes']}, Failed: {results['failed_writes']}")
            
            if results['failed_items']:
                print(f"\n{SYMBOLS['warning']} Failed items:")
                for failed in results['failed_items'][:5]:
                    print(f"    {failed['pK']}#{failed['sK']}: {failed['error']}")
                if len(results['failed_items']) > 5:
                    print(f"    ... and {len(results['failed_items']) - 5} more")
            
            return results['failed_writes'] == 0, results
            
        except Exception as e:
            print(f"{SYMBOLS['error']} DynamoDB write error: {e}")
            return False, {}
    
    def move_directory_contents(self, source_dir: str, destination_dir: str) -> bool:
        try:
            source_path = Path(source_dir)
            dest_path = Path(destination_dir)
            
            if not source_path.exists():
                return True
            
            dest_path.mkdir(parents=True, exist_ok=True)
            
            items_to_move = list(source_path.iterdir())
            
            if not items_to_move:
                return True
            
            print(f"{SYMBOLS['gear']} Moving {len(items_to_move)} items to archive...")
            
            for item_path in items_to_move:
                try:
                    destination_item = dest_path / item_path.name
                    
                    counter = 1
                    original_dest = destination_item
                    while destination_item.exists():
                        if item_path.is_file():
                            stem = original_dest.stem
                            suffix = original_dest.suffix
                            destination_item = dest_path / f"{stem}_{counter}{suffix}"
                        else:
                            destination_item = dest_path / f"{original_dest.name}_{counter}"
                        counter += 1
                    
                    item_path.rename(destination_item)
                    self.stats.add_file_move()
                except Exception as e:
                    self.logger.error(f"Failed to move {item_path}: {e}")
            
            print(f"{SYMBOLS['success']} Files archived")
            
            try:
                if not any(source_path.iterdir()):
                    source_path.rmdir()
            except:
                pass
            
            return True
        except Exception as e:
            print(f"{SYMBOLS['error']} Move error: {e}")
            return False
    
    def run_full_pipeline(self, amplify_config_file: str, 
                        delta_json_path: str = "output/ref_data_delta.json",
                        ref_data_path: str = "output/ref_data.json",
                        model_name: str = "RemRefDataEvent", 
                        bucket_alias: str = "remRefDataEvents") -> Optional[Dict]:
        try:
            self.print_header("Multi-Category Pipeline with Optional Context")
            print(f"{SYMBOLS['rocket']} Starting pipeline...")
            print(f"{SYMBOLS['info']} Categories: Trivia, Academic, Exam, Cert")
            print(f"{SYMBOLS['flashcard']} Fields: explanation, hint, tags, related_info")
            if self.question_generator.context_loader:
                print(f"{SYMBOLS['book']} Context: ENABLED")
            else:
                print(f"{SYMBOLS['info']} Context: DISABLED")
            print(f"{SYMBOLS['check']} Model: {self.question_generator.model}")
            
            self.print_step(1, "AWS Credentials Validation")
            is_valid, message = self.validate_aws_credentials()
            if not is_valid:
                print(f"{SYMBOLS['error']} {message}")
                return None
            
            self.print_step(2, "Amplify Configuration")
            config = self.parse_amplify_config(amplify_config_file)
            
            self.print_step(3, "Extract Configuration")
            table_info = self.get_table_info_from_config(config, model_name)
            s3_info = self.get_s3_info_from_config(config, bucket_alias)
            
            self.print_step(4, "AWS Client Initialization")
            self.initialize_aws_clients(table_info['region'])
            
            self.print_step("4.5", "Validate Configuration")
            if not self.validate_configuration(model_name, bucket_alias):
                print(f"\n{SYMBOLS['error']} Configuration validation failed!")
                print(f"{SYMBOLS['info']} Cannot proceed with invalid configuration")
                return None
            
            self.print_step(5, "Merge Delta")
            merge_success = self.merge_json_files(ref_data_path, delta_json_path)
            
            if not merge_success:
                print(f"{SYMBOLS['warning']} Merge failed, continuing...")
            
            self.print_step(6, "Generate Questions")
            question_results, all_succeeded = self.generate_questions_from_delta(delta_json_path)
            
            if not all_succeeded or not question_results:
                print(f"\n{SYMBOLS['error']} Question generation had failures!")
                print(f"{SYMBOLS['warning']} Pipeline halted - delta file NOT moved")
                print(f"{SYMBOLS['info']} Review errors above and try again")
                
                if self.stats.failed_items:
                    print(f"\n{SYMBOLS['error']} Failed items:")
                    for failure in self.stats.failed_items:
                        print(f"  • {failure['item']} ({failure['language']}): {failure['reason']}")
                
                self.stats.display_summary()
                
                return {
                    'merge_success': merge_success,
                    'question_generation': False,
                    'questions_generated': question_results,
                    'all_succeeded': False,
                    'failed_items': self.stats.failed_items,
                    'error': 'Question generation had failures - pipeline halted'
                }
            
            print(f"\n{SYMBOLS['success']} All questions generated successfully!")
            
            results = {
                'merge_success': merge_success,
                'question_generation': question_results,
                'questions_generated': question_results,
                'all_succeeded': True,
                'success_rate': 100.0
            }
            
            self.print_step("6.5", "Write to DynamoDB")
            
            with open(delta_json_path, 'r', encoding='utf-8') as f:
                delta_items = json.load(f)
            
            if delta_items and isinstance(delta_items, list):
                dynamo_success, dynamo_results = self.batch_write_to_dynamodb(
                    delta_items, 
                    table_info['table_name']
                )
                results['dynamodb_write'] = {
                    'success': dynamo_success,
                    'results': dynamo_results
                }
                
                if not dynamo_success:
                    print(f"{SYMBOLS['warning']} DynamoDB write had failures, but continuing...")
            else:
                print(f"{SYMBOLS['info']} No items to write to DynamoDB")
            
            self.print_step(7, "Upload to S3")
            
            if s3_info and s3_info.get('bucket_name'):
                print(f"{SYMBOLS['bullet']} Uploading ref_data.json...")
                ref_data_s3_key = f"data-ref/{os.path.basename(ref_data_path)}"
                try:
                    with open(ref_data_path, 'rb') as f:
                        self.s3_client.upload_fileobj(f, s3_info['bucket_name'], ref_data_s3_key)
                        self.stats.add_s3_upload()
                    print(f"{SYMBOLS['success']} Uploaded: {ref_data_s3_key}")
                    results['ref_data_s3_location'] = f"s3://{s3_info['bucket_name']}/{ref_data_s3_key}"
                except Exception as e:
                    print(f"{SYMBOLS['error']} Upload failed: {e}")
                
                print(f"{SYMBOLS['bullet']} Uploading question files...")
                data_directory = "public/assets/data/questions"
                if os.path.exists(data_directory):
                    success, upload_results = self.upload_structured_directory_to_s3(
                        data_directory, s3_info['bucket_name']
                    )
                    
                    if success and os.path.exists(data_directory):
                        self.print_step(8, "Archive Files")
                        self.move_directory_contents(data_directory, "moved_data")
            else:
                print(f"{SYMBOLS['info']} No S3 config, skipping upload")
            
            self.print_step(9, "Archive Delta")
            print(f"{SYMBOLS['success']} All questions generated - moving delta file")
            self.move_file_to_moved_data(delta_json_path, "moved_data")
            
            self.stats.display_summary()
            
            print(f"\n{SYMBOLS['file']} OPERATION SUMMARY:")
            print(f"  Merge: {'✅' if merge_success else '❌'}")
            
            if 'dynamodb_write' in results:
                dynamo = results['dynamodb_write']
                if dynamo['success']:
                    print(f"  DynamoDB: ✅ {dynamo['results']['successful_writes']} items written")
                else:
                    print(f"  DynamoDB: ⚠️ {dynamo['results']['successful_writes']}/{dynamo['results']['total_items']} written")
            
            if question_results:
                print(f"  Questions Generated:")
                for lang, data in question_results.items():
                    lang_name = self.question_generator.get_language_name(lang)
                    print(f"    {lang_name}: {data['questions']} questions in {data['files']} files")
            
            if self.stats.content_categories:
                print(f"\n  By Category:")
                for cat, count in self.stats.content_categories.items():
                    print(f"    {cat}: {count} questions")
            
            print(f"\n{SYMBOLS['flashcard']} Flashcard Fields:")
            print(f"  • explanation (required)")
            print(f"  • hint (optional)")
            print(f"  • tags (required)")
            print(f"  • related_info (optional)")
            
            if self.question_generator.context_loader:
                total_items = self.stats.chapters_with_context + self.stats.chapters_without_context
                if total_items > 0:
                    print(f"\n{SYMBOLS['book']} Context Usage:")
                    print(f"  With: {self.stats.chapters_with_context}")
                    print(f"  Without: {self.stats.chapters_without_context}")
            
            return results
            
        except KeyboardInterrupt:
            print(f"\n\n{SYMBOLS['warning']} Interrupted")
            self.stats.display_summary()
            return None
        except Exception as e:
            print(f"\n{SYMBOLS['error']} Pipeline error: {e}")
            self.logger.error(f"Pipeline error: {e}")
            self.stats.display_summary()
            return None


def print_usage():
    print("="*80)
    print(f"{SYMBOLS['rocket']} ENHANCED QUESTION GENERATOR")
    print(f"{SYMBOLS['flashcard']} WITH FLASHCARD FIELDS & OPTIONAL CONTEXT")
    print(f"{SYMBOLS['check']} FIXED: Works with both config formats")
    print("="*80)
    print(f"\nUsage:")
    print("  python enhanced_trivia_generator.py <amplify_config> [options]")
    print(f"\nFlags:")
    print("  --openai                : Use OpenAI instead of Perplexity")
    print("  --context-local DIR     : Enable local context (default: context_output)")
    print("  --context-s3 BUCKET     : Enable S3 context")
    print(f"\nFeatures:")
    print("  • Works with amplify_outputs.dart directly")
    print("  • Auto-converts amplify_extracted.json if present")
    print("  • Improved table discovery with multiple strategies")
    print("  • Configuration validation before processing")
    print("  • Salvages valid questions from broken JSON")
    print("  • Only moves delta on complete success")
    print(f"\nExamples:")
    print("  # Basic (Perplexity, no context)")
    print("  export PERPLEXITY_API_KEY='your-key'")
    print("  python enhanced_trivia_generator.py lib/amplify_outputs.dart")
    print("")
    print("  # With local context")
    print("  python enhanced_trivia_generator.py lib/amplify_outputs.dart --context-local context_output")
    print("="*80)


def main():
    try:
        use_perplexity = '--openai' not in sys.argv
        if not use_perplexity:
            sys.argv.remove('--openai')
        
        context_local_dir = None
        context_s3_bucket = None
        context_s3_prefix = "admin-data"
        
        if '--context-local' in sys.argv:
            idx = sys.argv.index('--context-local')
            if idx + 1 < len(sys.argv):
                context_local_dir = sys.argv[idx + 1]
                sys.argv.pop(idx)
                sys.argv.pop(idx)
        
        if '--context-s3' in sys.argv:
            idx = sys.argv.index('--context-s3')
            if idx + 1 < len(sys.argv):
                context_s3_bucket = sys.argv[idx + 1]
                sys.argv.pop(idx)
                sys.argv.pop(idx)
        
        if '--context-s3-prefix' in sys.argv:
            idx = sys.argv.index('--context-s3-prefix')
            if idx + 1 < len(sys.argv):
                context_s3_prefix = sys.argv[idx + 1]
                sys.argv.pop(idx)
                sys.argv.pop(idx)
        
        if not context_local_dir and not context_s3_bucket:
            if Path('context_output').exists():
                context_local_dir = 'context_output'
                print(f"{SYMBOLS['info']} Auto-detected context_output directory")
        
        api_provider = "Perplexity" if use_perplexity else "OpenAI"
        api_key_var = "PERPLEXITY_API_KEY" if use_perplexity else "OPENAI_API_KEY"
        
        print("="*80)
        print(f"{SYMBOLS['rocket']} ENHANCED QUESTION GENERATOR")
        print(f"{SYMBOLS['flashcard']} WITH FLASHCARD FIELDS & CONTEXT")
        print(f"{SYMBOLS['info']} API Provider: {api_provider}")
        print(f"{SYMBOLS['check']} FIXED: Works with both config formats")
        
        if context_local_dir or context_s3_bucket:
            print(f"{SYMBOLS['book']} Context: ENABLED")
            if context_local_dir:
                print(f"  • Local: {context_local_dir}")
            if context_s3_bucket:
                print(f"  • S3: s3://{context_s3_bucket}/{context_s3_prefix}")
        else:
            print(f"{SYMBOLS['info']} Context: DISABLED")
        
        print("="*80)
        
        if len(sys.argv) < 2:
            print_usage()
            return 1
        
        amplify_config_file = sys.argv[1]
        delta_json_path = sys.argv[2] if len(sys.argv) > 2 else "output/ref_data_delta.json"
        ref_data_path = sys.argv[3] if len(sys.argv) > 3 else "output/ref_data.json"
        model_name = sys.argv[4] if len(sys.argv) > 4 else "RemRefDataEvent"
        bucket_alias = sys.argv[5] if len(sys.argv) > 5 else "remRefDataEvents"
        
        print(f"\n{SYMBOLS['config']} Configuration:")
        print(f"  API Provider: {api_provider}")
        print(f"  Amplify config: {amplify_config_file}")
        print(f"  Delta JSON: {delta_json_path}")
        print(f"  Model: {model_name}")
        print(f"  Bucket: {bucket_alias}")
        
        api_key = os.getenv(api_key_var)
        if not api_key:
            print(f"\n{SYMBOLS['error']} No API key found!")
            print(f"  Please set {api_key_var} environment variable:")
            print(f"  export {api_key_var}='your-api-key-here'")
            return 1
        
        if not os.path.exists(amplify_config_file):
            print(f"{SYMBOLS['error']} Config not found: {amplify_config_file}")
            return 1
        
        if not os.path.exists(delta_json_path):
            print(f"{SYMBOLS['error']} Delta not found: {delta_json_path}")
            return 1
        
        print(f"\n{SYMBOLS['gear']} Initializing...")
        uploader = AmplifyDynamoDBUploader(
            use_perplexity=use_perplexity,
            context_local_dir=context_local_dir,
            context_s3_bucket=context_s3_bucket,
            context_s3_prefix=context_s3_prefix
        )
        
        results = uploader.run_full_pipeline(
            amplify_config_file=amplify_config_file,
            delta_json_path=delta_json_path,
            ref_data_path=ref_data_path,
            model_name=model_name,
            bucket_alias=bucket_alias
        )
        
        if results and results.get('all_succeeded'):
            print(f"\n{SYMBOLS['rocket']} PIPELINE COMPLETE!")
            print(f"\n{SYMBOLS['stats']} Final Results:")
            print(f"  Total questions: {uploader.stats.questions_generated}")
            print(f"  Question files: {uploader.stats.question_files_created}")
            print(f"  S3 uploads: {uploader.stats.s3_uploads}")
            print(f"  Total time: {uploader.stats.get_duration():.2f}s")
            print(f"\n{SYMBOLS['success']} Delta file moved - ready for next batch!")
            return 0
        else:
            print(f"\n{SYMBOLS['error']} Pipeline had failures!")
            if results and results.get('failed_items'):
                print(f"\n{SYMBOLS['warning']} Failed items remain in delta file")
                print(f"{SYMBOLS['info']} Fix issues and re-run to process them")
            return 1
    
    except KeyboardInterrupt:
        print(f"\n\nInterrupted by user")
        return 1
    except Exception as e:
        print(f"\n{SYMBOLS['error']} Error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
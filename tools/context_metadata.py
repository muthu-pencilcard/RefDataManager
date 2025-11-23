#!/usr/bin/env python3
"""
Enhanced Batch Document Processor with Generator Integration
- Auto-discovers all documents in context_input/ hierarchy
- Outputs to paths expected by enhanced_trivia_generator.py
- Creates searchable index for O(1) context lookups
- Validates chapter quality (0-100 score)
- Generates manifest for pipeline integration
- Maintains PK/SK context throughout processing
"""

import json
import sys
import os
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, List, Tuple, Optional
import subprocess
import argparse
import re

SYMBOLS = {
    'success': '✅', 'error': '❌', 'warning': '⚠️', 'info': 'ℹ️',
    'folder': '📂', 'file': '📄', 'arrow': '→', 'bullet': '•',
    'processing': '⚙️', 'stats': '📊', 'clock': '⏱️', 'index': '📇',
    'book': '📚', 'quality': '⭐', 'target': '🎯'
}

# Supported file formats
SUPPORTED_FORMATS = {'.pdf', '.docx', '.doc', '.epub', '.txt', '.md', '.html', '.htm'}


class ContextIndex:
    """Maintains searchable index of all available context"""
    
    def __init__(self, index_path: str = "output/context_index.json"):
        self.index_path = Path(index_path)
        self.index = self.load_index()
    
    def load_index(self) -> Dict:
        """Load existing index or create new"""
        if self.index_path.exists():
            try:
                with open(self.index_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                print(f"{SYMBOLS['warning']} Failed to load index: {e}")
        
        return {
            'version': '2.0',
            'created_at': datetime.now(timezone.utc).isoformat() + 'Z',
            'last_updated': None,
            'contexts': {},
            'statistics': {
                'total_contexts': 0,
                'total_chapters': 0,
                'total_topics': 0,
                'average_quality': 0.0,
                'by_pk': {},
                'by_content_category': {},
                'quality_distribution': {
                    'excellent': 0,  # 80-100
                    'good': 0,       # 60-80
                    'fair': 0,       # 40-60
                    'poor': 0        # 0-40
                }
            }
        }
    
    def add_context(self, pk: str, sk: str, chapter_data: Dict, file_path: str):
        """Add chapter to index with quality validation"""
        context_key = f"{pk}:{sk}"
        
        if context_key not in self.index['contexts']:
            self.index['contexts'][context_key] = {
                'pk': pk,
                'sk': sk,
                'chapters': [],
                'source_files': [],
                'total_topics': 0,
                'average_quality': 0.0
            }
        
        # Calculate quality score
        quality_score = self._calculate_quality_score(chapter_data)
        
        # Add chapter info
        chapter_entry = {
            'ulid': chapter_data.get('ulid'),
            'chapter_name': chapter_data.get('chapter_name'),
            'chapter_number': chapter_data.get('chapter_number'),
            'path': str(file_path),
            'topics': chapter_data.get('topics', []),
            'topics_count': len(chapter_data.get('topics', [])),
            'has_summary': bool(chapter_data.get('summary')),
            'summary_length': len(chapter_data.get('summary', '')),
            'has_learning_outcomes': bool(chapter_data.get('learning_outcomes')),
            'learning_outcomes_count': len(chapter_data.get('learning_outcomes', [])),
            'has_tags': bool(chapter_data.get('tags')),
            'tags_count': len(chapter_data.get('tags', [])),
            'has_strategies': bool(chapter_data.get('strategies')),
            'quality_score': quality_score,
            'quality_grade': self._get_quality_grade(quality_score),
            'indexed_at': datetime.now(timezone.utc).isoformat() + 'Z'
        }
        
        self.index['contexts'][context_key]['chapters'].append(chapter_entry)
        
        # Update context-level stats
        context = self.index['contexts'][context_key]
        context['total_topics'] += chapter_entry['topics_count']
        
        # Recalculate average quality for this context
        qualities = [ch['quality_score'] for ch in context['chapters']]
        context['average_quality'] = round(sum(qualities) / len(qualities), 1)
        
        # Update global statistics
        self._update_statistics(pk, sk, quality_score)
    
    def _calculate_quality_score(self, chapter_data: Dict) -> float:
        """
        Calculate quality score for context (0-100)
        
        Scoring breakdown:
        - Essential fields (40 points): name, summary, topics
        - Enhanced fields (30 points): outcomes, tags, strategies
        - Content richness (30 points): quantity and depth
        """
        score = 0
        
        # Essential fields (40 points total)
        if chapter_data.get('chapter_name'):
            score += 15
        
        summary = chapter_data.get('summary', '')
        if summary:
            score += 10
            # Bonus for detailed summary
            if len(summary) > 500:
                score += 5
            elif len(summary) > 200:
                score += 2
        
        topics = chapter_data.get('topics', [])
        if topics:
            score += 10
        
        # Enhanced fields (30 points total)
        outcomes = chapter_data.get('learning_outcomes', [])
        if outcomes:
            score += 10
            # Bonus for multiple outcomes
            if len(outcomes) >= 5:
                score += 2
        
        tags = chapter_data.get('tags', [])
        if tags:
            score += 8
            # Bonus for comprehensive tagging
            if len(tags) >= 10:
                score += 2
        
        strategies = chapter_data.get('strategies', [])
        if strategies:
            score += 10
        
        # Content richness (30 points total)
        # Topics depth
        if len(topics) >= 10:
            score += 10
        elif len(topics) >= 5:
            score += 7
        elif len(topics) >= 3:
            score += 4
        
        # Learning outcomes depth
        if len(outcomes) >= 5:
            score += 10
        elif len(outcomes) >= 3:
            score += 7
        elif len(outcomes) >= 1:
            score += 4
        
        # Comprehensive tagging
        if len(tags) >= 15:
            score += 10
        elif len(tags) >= 10:
            score += 7
        elif len(tags) >= 5:
            score += 4
        
        return round(min(score, 100), 1)
    
    def _get_quality_grade(self, score: float) -> str:
        """Get quality grade from score"""
        if score >= 80:
            return 'excellent'
        elif score >= 60:
            return 'good'
        elif score >= 40:
            return 'fair'
        else:
            return 'poor'
    
    def _update_statistics(self, pk: str, sk: str, quality_score: float):
        """Update index statistics"""
        stats = self.index['statistics']
        stats['total_contexts'] = len(self.index['contexts'])
        stats['total_chapters'] = sum(
            len(ctx['chapters']) 
            for ctx in self.index['contexts'].values()
        )
        stats['total_topics'] = sum(
            ctx['total_topics']
            for ctx in self.index['contexts'].values()
        )
        
        # By PK
        if pk not in stats['by_pk']:
            stats['by_pk'][pk] = {'count': 0, 'average_quality': 0.0}
        stats['by_pk'][pk]['count'] += 1
        
        # Recalculate average quality by PK
        pk_contexts = [
            ctx for ctx in self.index['contexts'].values()
            if ctx['pk'] == pk
        ]
        if pk_contexts:
            pk_qualities = [
                ch['quality_score']
                for ctx in pk_contexts
                for ch in ctx['chapters']
            ]
            stats['by_pk'][pk]['average_quality'] = round(
                sum(pk_qualities) / len(pk_qualities), 1
            )
        
        # Quality distribution
        grade = self._get_quality_grade(quality_score)
        stats['quality_distribution'][grade] += 1
        
        # Global average quality
        all_qualities = [
            ch['quality_score']
            for ctx in self.index['contexts'].values()
            for ch in ctx['chapters']
        ]
        if all_qualities:
            stats['average_quality'] = round(sum(all_qualities) / len(all_qualities), 1)
        
        # Content category (extract from PK)
        category = self._extract_category_from_pk(pk)
        if category:
            if category not in stats['by_content_category']:
                stats['by_content_category'][category] = 0
            stats['by_content_category'][category] += 1
    
    def _extract_category_from_pk(self, pk: str) -> Optional[str]:
        """Extract content category from PK"""
        # Format: questions#{category}_... or questions#academic-...
        if '#' not in pk:
            return None
        
        parts = pk.split('#')[1].split('_')[0]
        
        if parts.startswith('academic-'):
            return 'academic'
        elif '-' in parts:
            return parts.split('-')[0]
        else:
            return parts
    
    def find_chapters_for_context(self, pk: str, sk: str) -> List[Dict]:
        """Fast lookup of chapters for given PK/SK"""
        context_key = f"{pk}:{sk}"
        context = self.index['contexts'].get(context_key)
        return context['chapters'] if context else []
    
    def get_chapter_by_ulid(self, ulid: str) -> Optional[Dict]:
        """Find chapter by ULID across all contexts"""
        for context in self.index['contexts'].values():
            for chapter in context['chapters']:
                if chapter['ulid'] == ulid:
                    return chapter
        return None
    
    def get_quality_stats(self) -> Dict:
        """Get quality statistics"""
        stats = self.index['statistics']
        dist = stats['quality_distribution']
        total = sum(dist.values())
        
        if total == 0:
            return {}
        
        return {
            'average_quality': stats['average_quality'],
            'distribution': {
                'excellent': f"{dist['excellent']} ({dist['excellent']/total*100:.1f}%)",
                'good': f"{dist['good']} ({dist['good']/total*100:.1f}%)",
                'fair': f"{dist['fair']} ({dist['fair']/total*100:.1f}%)",
                'poor': f"{dist['poor']} ({dist['poor']/total*100:.1f}%)"
            },
            'by_category': stats.get('by_content_category', {})
        }
    
    def save(self):
        """Save index to disk"""
        self.index['last_updated'] = datetime.now(timezone.utc).isoformat() + 'Z'
        self.index_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(self.index_path, 'w', encoding='utf-8') as f:
            json.dump(self.index, f, indent=2, ensure_ascii=False)
        
        print(f"{SYMBOLS['success']} Index saved: {self.index_path}")
    
    def print_statistics(self):
        """Print comprehensive index statistics"""
        stats = self.index['statistics']
        
        print(f"\n{SYMBOLS['stats']} Context Index Statistics:")
        print(f"  {SYMBOLS['folder']} Total contexts: {stats['total_contexts']}")
        print(f"  {SYMBOLS['book']} Total chapters: {stats['total_chapters']}")
        print(f"  {SYMBOLS['bullet']} Total topics: {stats['total_topics']}")
        print(f"  {SYMBOLS['quality']} Average quality: {stats['average_quality']}/100")
        
        # Quality distribution
        dist = stats['quality_distribution']
        total = sum(dist.values())
        if total > 0:
            print(f"\n  {SYMBOLS['quality']} Quality Distribution:")
            print(f"    Excellent (80-100): {dist['excellent']} ({dist['excellent']/total*100:.1f}%)")
            print(f"    Good (60-80):       {dist['good']} ({dist['good']/total*100:.1f}%)")
            print(f"    Fair (40-60):       {dist['fair']} ({dist['fair']/total*100:.1f}%)")
            print(f"    Poor (0-40):        {dist['poor']} ({dist['poor']/total*100:.1f}%)")
        
        # By PK
        if stats['by_pk']:
            print(f"\n  {SYMBOLS['folder']} By Primary Key:")
            for pk, pk_stats in sorted(stats['by_pk'].items()):
                print(f"    {pk}: {pk_stats['count']} chapters (avg quality: {pk_stats['average_quality']}/100)")
        
        # By category
        if stats.get('by_content_category'):
            print(f"\n  {SYMBOLS['target']} By Content Category:")
            for cat, count in sorted(stats['by_content_category'].items()):
                print(f"    {cat}: {count} chapters")


class EnhancedBatchProcessor:
    """Enhanced processor with generator integration"""
    
    def __init__(self, input_base: str = "context_input", 
                 output_base: str = "output/source"):
        self.input_base = Path(input_base)
        self.output_base = Path(output_base)
        self.context_index = ContextIndex()
        self.discovered_files = []
        self.processing_results = []
        self.total_processed = 0
        self.total_failed = 0
        self.total_chapters = 0
    
    def _sanitize_path(self, text: str) -> str:
        """Sanitize PK/SK for folder names (matches generator logic)"""
        if not text:
            return "unknown"
        # Replace special characters
        sanitized = text.replace('#', '_').replace('=', '_')
        sanitized = sanitized.replace('/', '_').replace('\\', '_')
        # Remove any other non-alphanumeric except dash, underscore, dot
        sanitized = re.sub(r'[^\w\-\.]', '_', sanitized)
        return sanitized.strip('_')
    
    def discover_files(self) -> List[Dict]:
        """Discover all processable files in context_input hierarchy"""
        print(f"\n{SYMBOLS['info']} Discovering files in {self.input_base}...")
        
        if not self.input_base.exists():
            print(f"{SYMBOLS['error']} Input directory not found: {self.input_base}")
            print(f"{SYMBOLS['info']} Create it with: mkdir -p {self.input_base}/{{pk}}/{{sk}}/files")
            return []
        
        discovered = []
        
        # Walk through PK directories
        for pk_dir in self.input_base.iterdir():
            if not pk_dir.is_dir() or pk_dir.name.startswith('.'):
                continue
            
            # Walk through SK directories
            for sk_dir in pk_dir.iterdir():
                if not sk_dir.is_dir() or sk_dir.name.startswith('.'):
                    continue
                
                # Look for files directory
                files_dir = sk_dir / "files"
                if not files_dir.exists():
                    continue
                
                # Find all supported files
                for file_path in files_dir.rglob('*'):
                    if file_path.is_file() and file_path.suffix.lower() in SUPPORTED_FORMATS:
                        
                        # Check for batch_chapters.json in metadata
                        metadata_dir = sk_dir / "metadata"
                        batch_file = metadata_dir / "batch_chapters.json"
                        
                        # Create output path matching generator expectations
                        # Pattern: output/source/{pk_sanitized}/{sk_sanitized}/details/chapter/
                        pk_clean = self._sanitize_path(pk_dir.name)
                        sk_clean = self._sanitize_path(sk_dir.name)
                        output_dir = self.output_base / pk_clean / sk_clean / "details" / "chapter"
                        
                        file_info = {
                            'file_path': file_path,
                            'pk': pk_dir.name,
                            'sk': sk_dir.name,
                            'pk_clean': pk_clean,
                            'sk_clean': sk_clean,
                            'pk_sk_path': sk_dir,
                            'batch_file': batch_file if batch_file.exists() else None,
                            'output_dir': output_dir,
                            'file_size': file_path.stat().st_size,
                            'file_format': file_path.suffix.lower()
                        }
                        
                        discovered.append(file_info)
        
        self.discovered_files = discovered
        print(f"{SYMBOLS['success']} Discovered {len(discovered)} files to process")
        
        return discovered
    
    def print_discovery_summary(self):
        """Print summary of discovered files"""
        if not self.discovered_files:
            print(f"{SYMBOLS['warning']} No files discovered")
            return
        
        print(f"\n{SYMBOLS['folder']} Discovered Files by Context:")
        print("=" * 80)
        
        # Group by PK/SK
        by_context = {}
        for file_info in self.discovered_files:
            key = (file_info['pk'], file_info['sk'])
            if key not in by_context:
                by_context[key] = []
            by_context[key].append(file_info)
        
        for (pk, sk), files in sorted(by_context.items()):
            print(f"\n{SYMBOLS['bullet']} {pk} / {sk}")
            print(f"   Files: {len(files)}")
            for f in files:
                batch_indicator = f" {SYMBOLS['target']}[BATCH]" if f['batch_file'] else " [INTERACTIVE]"
                size_mb = f['file_size'] / (1024 * 1024)
                print(f"   {SYMBOLS['arrow']} {f['file_path'].name} ({size_mb:.1f}MB){batch_indicator}")
                print(f"      Output: {f['output_dir']}")
    
    def process_file(self, file_info: Dict, script_path: str = "pdf_to_index_generator.py") -> Dict:
        """Process a single file using the index generator script"""
        file_path = file_info['file_path']
        batch_file = file_info['batch_file']
        output_dir = file_info['output_dir']
        
        print(f"\n{SYMBOLS['processing']} Processing: {file_path.name}")
        print(f"   Context: {file_info['pk']} / {file_info['sk']}")
        print(f"   Output: {output_dir}")
        
        # Prepare command
        cmd = [
            sys.executable,
            script_path,
            str(file_path),
            '--output', str(output_dir)
        ]
        
        # Add batch file if available
        if batch_file:
            cmd.extend(['--batch', str(batch_file)])
            print(f"   Mode: {SYMBOLS['target']} Batch (using {batch_file.name})")
        else:
            print(f"   Mode: Interactive (will prompt for chapters)")
        
        result = {
            'file': str(file_path),
            'pk': file_info['pk'],
            'sk': file_info['sk'],
            'status': 'unknown',
            'start_time': datetime.now(timezone.utc).isoformat() + 'Z',
            'chapters_created': 0,
            'average_quality': 0.0,
            'error': None
        }
        
        try:
            start_time = datetime.now()
            
            if batch_file:
                # Batch mode - can run non-interactively
                process = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=300  # 5 minute timeout
                )
                
                if process.returncode == 0:
                    result['status'] = 'success'
                    
                    # Index generated chapters
                    self._index_generated_chapters(file_info, output_dir, result)
                    
                    quality_emoji = self._get_quality_emoji(result['average_quality'])
                    print(f"{SYMBOLS['success']} Completed: {result['chapters_created']} chapters {quality_emoji}")
                    print(f"   Average quality: {result['average_quality']}/100")
                else:
                    result['status'] = 'failed'
                    result['error'] = process.stderr or process.stdout
                    print(f"{SYMBOLS['error']} Failed: {file_path.name}")
                    if result['error']:
                        # Print first 200 chars of error
                        error_preview = result['error'][:200].replace('\n', ' ')
                        print(f"   Error: {error_preview}...")
            else:
                # Interactive mode - need user input
                print(f"{SYMBOLS['info']} Starting interactive mode...")
                print(f"   You will be prompted to define chapters")
                process = subprocess.run(cmd)
                
                if process.returncode == 0:
                    result['status'] = 'success'
                    self._index_generated_chapters(file_info, output_dir, result)
                    quality_emoji = self._get_quality_emoji(result['average_quality'])
                    print(f"{SYMBOLS['success']} Completed: {result['chapters_created']} chapters {quality_emoji}")
                    print(f"   Average quality: {result['average_quality']}/100")
                else:
                    result['status'] = 'failed'
                    print(f"{SYMBOLS['error']} Failed: {file_path.name}")
            
            end_time = datetime.now()
            result['end_time'] = end_time.isoformat() + 'Z'
            result['duration_seconds'] = (end_time - start_time).total_seconds()
            
        except subprocess.TimeoutExpired:
            result['status'] = 'timeout'
            result['error'] = 'Processing timeout (5 minutes)'
            print(f"{SYMBOLS['error']} Timeout: {file_path.name}")
        
        except FileNotFoundError:
            result['status'] = 'failed'
            result['error'] = f'Script not found: {script_path}'
            print(f"{SYMBOLS['error']} Script not found: {script_path}")
            print(f"   Make sure pdf_to_index_generator.py exists in current directory")
        
        except Exception as e:
            result['status'] = 'failed'
            result['error'] = str(e)
            print(f"{SYMBOLS['error']} Error: {e}")
        
        return result
    
    def _get_quality_emoji(self, quality: float) -> str:
        """Get emoji for quality score"""
        if quality >= 80:
            return "⭐⭐⭐"
        elif quality >= 60:
            return "⭐⭐"
        elif quality >= 40:
            return "⭐"
        else:
            return "⚠️"
    
    def _index_generated_chapters(self, file_info: Dict, output_dir: Path, result: Dict):
        """Add generated chapters to searchable index"""
        if not output_dir.exists():
            print(f"{SYMBOLS['warning']} Output directory not found: {output_dir}")
            return
        
        pk = file_info['pk']
        sk = file_info['sk']
        
        chapter_files = list(output_dir.glob('*.json'))
        
        if not chapter_files:
            print(f"{SYMBOLS['warning']} No chapter files found in {output_dir}")
            return
        
        qualities = []
        
        for chapter_file in chapter_files:
            try:
                with open(chapter_file, 'r', encoding='utf-8') as f:
                    chapter_data = json.load(f)
                
                # Add to index
                self.context_index.add_context(pk, sk, chapter_data, str(chapter_file))
                result['chapters_created'] += 1
                self.total_chapters += 1
                
                # Track quality for this file
                quality = self.context_index._calculate_quality_score(chapter_data)
                qualities.append(quality)
                
            except json.JSONDecodeError as e:
                print(f"{SYMBOLS['warning']} Invalid JSON in {chapter_file.name}: {e}")
            except Exception as e:
                print(f"{SYMBOLS['warning']} Failed to index {chapter_file.name}: {e}")
        
        # Calculate average quality for this file
        if qualities:
            result['average_quality'] = round(sum(qualities) / len(qualities), 1)
    
    def process_all(self, script_path: str = "pdf_to_index_generator.py", 
                    batch_only: bool = False, interactive_only: bool = False):
        """Process all discovered files"""
        if not self.discovered_files:
            print(f"{SYMBOLS['warning']} No files to process")
            return
        
        # Filter files based on mode
        files_to_process = self.discovered_files
        
        if batch_only:
            files_to_process = [f for f in files_to_process if f['batch_file']]
            print(f"\n{SYMBOLS['info']} Batch-only mode: Processing {len(files_to_process)} files with batch_chapters.json")
        elif interactive_only:
            files_to_process = [f for f in files_to_process if not f['batch_file']]
            print(f"\n{SYMBOLS['info']} Interactive-only mode: Processing {len(files_to_process)} files")
        
        if not files_to_process:
            print(f"{SYMBOLS['warning']} No files match the selected mode")
            return
        
        print(f"\n{SYMBOLS['clock']} Starting batch processing...")
        print(f"Total files: {len(files_to_process)}")
        print("=" * 80)
        
        for i, file_info in enumerate(files_to_process, 1):
            print(f"\n{'='*80}")
            print(f"[{i}/{len(files_to_process)}]")
            
            result = self.process_file(file_info, script_path)
            self.processing_results.append(result)
            
            if result['status'] == 'success':
                self.total_processed += 1
            elif result['status'] in ['failed', 'timeout']:
                self.total_failed += 1
            
            # Small delay between files
            if i < len(files_to_process):
                print(f"\n{SYMBOLS['arrow']} Moving to next file...")
        
        # Save index after processing
        print(f"\n{SYMBOLS['index']} Saving context index...")
        self.context_index.save()
    
    def generate_manifest(self) -> Path:
        """Generate manifest for trivia generator integration"""
        manifest_path = Path("output/context_manifest.json")
        
        manifest = {
            'version': '1.0',
            'generated_at': datetime.now(timezone.utc).isoformat() + 'Z',
            'base_path': str(self.output_base),
            'index_path': 'output/context_index.json',
            'total_files_processed': len(self.discovered_files),
            'total_chapters_generated': self.total_chapters,
            'contexts': []
        }
        
        # Add context info
        for result in self.processing_results:
            if result['status'] == 'success' and result['chapters_created'] > 0:
                manifest['contexts'].append({
                    'pk': result['pk'],
                    'sk': result['sk'],
                    'chapters_available': result['chapters_created'],
                    'average_quality': result['average_quality'],
                    'context_available': True,
                    'processed_at': result.get('end_time')
                })
        
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        with open(manifest_path, 'w', encoding='utf-8') as f:
            json.dump(manifest, f, indent=2, ensure_ascii=False)
        
        print(f"\n{SYMBOLS['success']} Manifest created: {manifest_path}")
        print(f"   Contexts: {len(manifest['contexts'])}")
        print(f"   Total chapters: {self.total_chapters}")
        
        return manifest_path
    
    def save_processing_report(self) -> Path:
        """Save comprehensive processing report"""
        report_path = Path("batch_processing_report.json")
        
        report = {
            'session': {
                'started_at': self.processing_results[0]['start_time'] if self.processing_results else None,
                'completed_at': datetime.now(timezone.utc).isoformat() + 'Z',
                'input_base': str(self.input_base),
                'output_base': str(self.output_base)
            },
            'summary': {
                'total_discovered': len(self.discovered_files),
                'total_processed': self.total_processed,
                'total_failed': self.total_failed,
                'total_chapters': self.total_chapters,
                'success_rate': round(self.total_processed / len(self.processing_results) * 100, 2) if self.processing_results else 0
            },
            'quality_stats': self.context_index.get_quality_stats(),
            'results': self.processing_results
        }
        
        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        
        print(f"\n{SYMBOLS['success']} Report saved: {report_path}")
        return report_path
    
    def print_summary(self):
        """Print comprehensive processing summary"""
        print(f"\n{'=' * 80}")
        print(f"{SYMBOLS['stats']} BATCH PROCESSING SUMMARY")
        print(f"{'=' * 80}")
        
        print(f"\n{SYMBOLS['file']} Processing Results:")
        print(f"  {SYMBOLS['bullet']} Total Files Discovered: {len(self.discovered_files)}")
        print(f"  {SYMBOLS['success']} Successfully Processed: {self.total_processed}")
        print(f"  {SYMBOLS['error']} Failed: {self.total_failed}")
        print(f"  {SYMBOLS['book']} Total Chapters Generated: {self.total_chapters}")
        
        if self.processing_results:
            success_rate = round(self.total_processed / len(self.processing_results) * 100, 2)
            print(f"  {SYMBOLS['stats']} Success Rate: {success_rate}%")
        
        # Print quality statistics
        quality_stats = self.context_index.get_quality_stats()
        if quality_stats:
            print(f"\n{SYMBOLS['quality']} Quality Statistics:")
            print(f"  Average Quality: {quality_stats['average_quality']}/100")
            print(f"\n  Distribution:")
            for grade, value in quality_stats['distribution'].items():
                emoji = self._get_quality_emoji_by_grade(grade)
                print(f"    {emoji} {grade.capitalize()}: {value}")
            
            if quality_stats.get('by_category'):
                print(f"\n  By Content Category:")
                for cat, count in quality_stats['by_category'].items():
                    print(f"    {cat}: {count} chapters")
        
        # Print context index statistics
        self.context_index.print_statistics()
        
        # Show failed files if any
        if self.total_failed > 0:
            print(f"\n{SYMBOLS['error']} Failed Files:")
            for result in self.processing_results:
                if result['status'] in ['failed', 'timeout']:
                    print(f"  {SYMBOLS['arrow']} {Path(result['file']).name}")
                    print(f"     Context: {result['pk']} / {result['sk']}")
                    if result.get('error'):
                        error_preview = result['error'][:150].replace('\n', ' ')
                        print(f"     Error: {error_preview}")
        
        print(f"\n{SYMBOLS['index']} Generated Files:")
        print(f"  {SYMBOLS['file']} Context Index: output/context_index.json")
        print(f"  {SYMBOLS['file']} Manifest: output/context_manifest.json")
        print(f"  {SYMBOLS['file']} Report: batch_processing_report.json")
        print(f"  {SYMBOLS['folder']} Chapters: {self.output_base}/[pk]/[sk]/details/chapter/")
        
        print(f"\n{SYMBOLS['target']} Integration with Generator:")
        print(f"  1. Context index enables O(1) chapter lookups")
        print(f"  2. Manifest lists all available contexts")
        print(f"  3. Quality scores help filter low-quality context")
        print(f"  4. Paths match generator expectations exactly")
        
        print(f"\n{'=' * 80}\n")
    
    def _get_quality_emoji_by_grade(self, grade: str) -> str:
        """Get emoji for quality grade"""
        emojis = {
            'excellent': '⭐⭐⭐',
            'good': '⭐⭐',
            'fair': '⭐',
            'poor': '⚠️'
        }
        return emojis.get(grade, '•')


def print_usage():
    """Print comprehensive usage information"""
    print("=" * 80)
    print(f"{SYMBOLS['target']} ENHANCED BATCH DOCUMENT PROCESSOR")
    print(f"{SYMBOLS['index']} With Generator Integration & Quality Validation")
    print("=" * 80)
    
    print(f"\n{SYMBOLS['info']} Features:")
    print("  ✅ Auto-discovers documents in context_input/ hierarchy")
    print("  ✅ Outputs to paths expected by enhanced_trivia_generator.py")
    print("  ✅ Creates searchable index for O(1) lookups")
    print("  ✅ Validates chapter quality (0-100 score)")
    print("  ✅ Generates integration manifest")
    print("  ✅ Supports batch & interactive modes")
    
    print(f"\n{SYMBOLS['folder']} Directory Structure:")
    print("  Input:")
    print("    context_input/")
    print("      {pk}/                    # e.g., questions_movies_IND")
    print("        {sk}/                  # e.g., actor_Rajinikanth")
    print("          files/               # Place your PDFs here")
    print("            textbook.pdf")
    print("          metadata/            # Optional batch config")
    print("            batch_chapters.json")
    print("")
    print("  Output:")
    print("    output/")
    print("      source/")
    print("        {pk_sanitized}/")
    print("          {sk_sanitized}/")
    print("            details/")
    print("              chapter/")
    print("                {ulid}.json    # Generated chapters")
    print("      context_index.json       # Searchable index")
    print("      context_manifest.json    # Integration manifest")
    
    print(f"\n{SYMBOLS['arrow']} Usage:")
    print("  python context_metadata.py [options]")
    
    print(f"\n{SYMBOLS['gear']} Options:")
    print("  --input-base DIR         Input directory (default: context_input)")
    print("  --output-base DIR        Output directory (default: output/source)")
    print("  --script PATH            Processing script (default: pdf_to_index_generator.py)")
    print("  --discover               Only discover and list files, don't process")
    print("  --all                    Process all discovered files")
    print("  --batch-only             Only process files with batch_chapters.json")
    print("  --interactive-only       Only process files without batch config")
    print("  --pk PK                  Process only specific PK")
    print("  --sk SK                  Process only specific SK")
    print("  --help, -h               Show this help")
    
    print(f"\n{SYMBOLS['target']} Batch Mode (Recommended):")
    print("  Create batch_chapters.json in metadata/ directory:")
    print("  {")
    print('    "version": "1.0",')
    print('    "source_file": "textbook.pdf",')
    print('    "chapters": [')
    print("      {")
    print('        "chapter_number": 1,')
    print('        "chapter_name": "Introduction to Algebra",')
    print('        "start_page": 1,')
    print('        "end_page": 25')
    print("      }")
    print("    ]")
    print("  }")
    
    print(f"\n{SYMBOLS['rocket']} Examples:")
    print("")
    print("  # 1. Discover available files")
    print("  python context_metadata.py --discover")
    print("")
    print("  # 2. Process all batch-mode files (non-interactive)")
    print("  python context_metadata.py --batch-only")
    print("")
    print("  # 3. Process all files (includes interactive prompts)")
    print("  python context_metadata.py --all")
    print("")
    print("  # 4. Process specific context")
    print("  python context_metadata.py --all \\")
    print("    --pk questions_academic-cbse-english-medium_IND \\")
    print("    --sk year10-math-mcq")
    print("")
    print("  # 5. Custom paths")
    print("  python context_metadata.py --all \\")
    print("    --input-base my_docs \\")
    print("    --output-base my_output")
    
    print(f"\n{SYMBOLS['quality']} Quality Scoring:")
    print("  Excellent (80-100): Comprehensive context with all fields")
    print("  Good (60-80):       Good context, some fields missing")
    print("  Fair (40-60):       Basic context, many fields missing")
    print("  Poor (0-40):        Minimal context, needs improvement")
    
    print(f"\n{SYMBOLS['info']} Integration with Question Generator:")
    print("  1. Run this script to generate context index")
    print("  2. Generator automatically uses index for fast lookups")
    print("  3. Quality scores help filter low-quality context")
    print("  4. No additional configuration needed!")
    
    print(f"\n{SYMBOLS['warning']} Prerequisites:")
    print("  • pdf_to_index_generator.py must exist in current directory")
    print("  • PyPDF2 or similar PDF processing library installed")
    print("  • Files must be in supported formats: PDF, DOCX, TXT, MD, etc.")
    
    print("\n" + "=" * 80 + "\n")


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description='Enhanced Batch Document Processor with Generator Integration',
        add_help=False
    )
    
    parser.add_argument('--input-base', default='context_input',
                       help='Base input directory (default: context_input)')
    parser.add_argument('--output-base', default='output/source',
                       help='Base output directory (default: output/source)')
    parser.add_argument('--script', default='pdf_to_index_generator.py',
                       help='Path to processing script')
    parser.add_argument('--discover', action='store_true',
                       help='Only discover and list files, do not process')
    parser.add_argument('--all', action='store_true',
                       help='Process all discovered files')
    parser.add_argument('--batch-only', action='store_true',
                       help='Only process files with batch_chapters.json (non-interactive)')
    parser.add_argument('--interactive-only', action='store_true',
                       help='Only process files without batch_chapters.json')
    parser.add_argument('--pk', help='Process only specific PK')
    parser.add_argument('--sk', help='Process only specific SK')
    parser.add_argument('--help', '-h', action='store_true',
                       help='Show help message')
    
    args = parser.parse_args()
    
    if args.help:
        print_usage()
        return 0
    
    try:
        print(f"{SYMBOLS['rocket']} Enhanced Batch Document Processor")
        print(f"{SYMBOLS['index']} Version 2.0 - Generator Integration Edition")
        print("=" * 80)
        
        # Initialize processor
        processor = EnhancedBatchProcessor(args.input_base, args.output_base)
        
        # Discover files
        discovered = processor.discover_files()
        
        if not discovered:
            print(f"\n{SYMBOLS['warning']} No files found to process")
            print(f"\n{SYMBOLS['info']} Setup Instructions:")
            print(f"  1. Create directory structure:")
            print(f"     mkdir -p {args.input_base}/{{pk}}/{{sk}}/files")
            print(f"  2. Place your documents in files/ directory")
            print(f"  3. Optionally create batch_chapters.json in metadata/")
            print(f"  4. Run: python context_metadata.py --discover")
            return 1
        
        # Print discovery summary
        processor.print_discovery_summary()
        
        # Check if only discovery mode
        if args.discover:
            print(f"\n{SYMBOLS['info']} Discovery complete.")
            print(f"{SYMBOLS['arrow']} Next steps:")
            print(f"  • Use --all to process all files")
            print(f"  • Use --batch-only to process only batch-mode files")
            print(f"  • Use --interactive-only to process only interactive files")
            return 0
        
        # Filter by PK/SK if specified
        if args.pk or args.sk:
            original_count = len(discovered)
            filtered = []
            for f in discovered:
                if args.pk and f['pk'] != args.pk:
                    continue
                if args.sk and f['sk'] != args.sk:
                    continue
                filtered.append(f)
            
            processor.discovered_files = filtered
            print(f"\n{SYMBOLS['info']} Filtered: {original_count} → {len(filtered)} files")
            
            if not filtered:
                print(f"{SYMBOLS['warning']} No files match the specified PK/SK")
                return 1
        
        # Process files
        if args.all or args.batch_only or args.interactive_only:
            mode_desc = "all files"
            if args.batch_only:
                mode_desc = "batch-mode files only"
            elif args.interactive_only:
                mode_desc = "interactive-mode files only"
            
            print(f"\n{SYMBOLS['target']} About to process {mode_desc}")
            print(f"   Total files: {len(processor.discovered_files)}")
            
            confirm = input(f"\n{SYMBOLS['arrow']} Continue? (y/n): ").strip().lower()
            
            if confirm != 'y':
                print(f"{SYMBOLS['warning']} Processing cancelled")
                return 0
            
            # Process all files
            processor.process_all(
                script_path=args.script,
                batch_only=args.batch_only,
                interactive_only=args.interactive_only
            )
            
            # Generate manifest
            processor.generate_manifest()
            
            # Save report
            processor.save_processing_report()
            
            # Print comprehensive summary
            processor.print_summary()
            
            # Final message
            if processor.total_failed == 0:
                print(f"{SYMBOLS['success']} {SYMBOLS['rocket']} All files processed successfully!")
            else:
                print(f"{SYMBOLS['warning']} Processing completed with {processor.total_failed} failures")
                print(f"{SYMBOLS['info']} Check batch_processing_report.json for details")
            
            print(f"\n{SYMBOLS['target']} Next Steps:")
            print(f"  1. Review context_index.json to see all generated chapters")
            print(f"  2. Run enhanced_trivia_generator.py - it will auto-use the index")
            print(f"  3. Check quality scores to identify chapters needing improvement")
            
            return 0
        else:
            print(f"\n{SYMBOLS['info']} No processing mode specified")
            print(f"{SYMBOLS['arrow']} Use one of: --all, --batch-only, --interactive-only")
            return 0
    
    except KeyboardInterrupt:
        print(f"\n\n{SYMBOLS['warning']} Processing interrupted by user")
        if hasattr(processor, 'processing_results') and processor.processing_results:
            print(f"{SYMBOLS['info']} Saving partial results...")
            processor.context_index.save()
            processor.save_processing_report()
            processor.print_summary()
        return 1
    
    except Exception as e:
        print(f"\n{SYMBOLS['error']} Fatal error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == '__main__':
    sys.exit(main())
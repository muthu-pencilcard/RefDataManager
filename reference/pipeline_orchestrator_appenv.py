#!/usr/bin/env python3
"""
Smart Pipeline Orchestrator with Auto-Configuration and Discovery
Automatically extracts AND discovers active DynamoDB tables and S3 buckets from amplify_outputs.dart
No manual configuration needed!

Enhanced with --app and --env parameters for easy config selection
"""

import sys
import os
import argparse
import json
import re
import boto3
from pathlib import Path
from typing import Optional, Dict, List, Tuple
from datetime import datetime, timezone

# Import from existing modules
try:
    from enhanced_trivia_generator import AmplifyDynamoDBUploader
    from enhanced_prompt_multilang import UnifiedPromptGenerator
except ImportError:
    sys.path.append(os.path.dirname(os.path.abspath(__file__)))
    from enhanced_trivia_generator import AmplifyDynamoDBUploader
    from enhanced_prompt_multilang import UnifiedPromptGenerator

# Complete symbol set for the orchestrator
SYMBOLS = {
    'target': '🎯', 'success': '✅', 'error': '❌', 'warning': '⚠️', 'info': 'ℹ️',
    'stats': '📊', 'file': '📄', 'folder': '📂', 'arrow': '→', 'bullet': '•',
    'rocket': '🚀', 'gear': '⚙️', 'cloud': '☁️', 'database': '🗄️', 'clock': '⏱️',
    'check': '✔', 'cross': '✗', 'upload': '📤', 'config': '⚙️', 'merge': '🔀',
    'light': '💡', 'question': '❓', 'academic': '🎓', 'flashcard': '🃏', 'book': '📚',
    'search': '🔍', 'robot': '🤖', 'brain': '🧠'
}


def resolve_amplify_path(app_name: str = None, env_name: str = None, direct_path: str = None) -> str:
    """
    Resolve amplify_outputs.dart path from app/env names or direct path
    
    Priority:
    1. Direct path if provided
    2. App + Env names to construct path
    
    Args:
        app_name: Application name (e.g., 'App1')
        env_name: Environment name (e.g., 'Dev', 'Prod')
        direct_path: Direct path to amplify_outputs.dart
    
    Returns:
        Path to amplify_outputs.dart file
    """
    # If direct path provided, use it
    if direct_path:
        if not os.path.exists(direct_path):
            raise FileNotFoundError(f"Amplify config not found: {direct_path}")
        return direct_path
    
    # If app/env provided, construct path
    if app_name and env_name:
        # Try .dart first, then .json
        dart_path = f"config/{app_name}/{env_name}/amplify_outputs.dart"
        json_path = f"config/{app_name}/{env_name}/amplify_outputs.json"
        
        if os.path.exists(dart_path):
            print(f"{SYMBOLS['success']} Found config: {dart_path}")
            return dart_path
        elif os.path.exists(json_path):
            print(f"{SYMBOLS['success']} Found config: {json_path}")
            return json_path
        else:
            raise FileNotFoundError(
                f"No amplify config found for App={app_name}, Env={env_name}\n"
                f"  Tried: {dart_path}\n"
                f"  Tried: {json_path}"
            )
    
    raise ValueError("Must provide either (app + env) or direct path to amplify_outputs")


class AmplifyAutoConfig:
    """
    Auto-extracts EVERYTHING from amplify_outputs.dart
    No manual configuration needed!
    """
    
    def __init__(self, dart_path: str):
        self.dart_path = dart_path
        self.config = self._parse_dart_file()
        self.region = self._extract_region()
        self.api_id = self._extract_api_id()
        self.models = self._extract_models()
        self.buckets = self._extract_buckets()
    
    def _parse_dart_file(self) -> Dict:
        """Parse amplify_outputs.dart"""
        with open(self.dart_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        json_start = content.find('{')
        json_end = content.rfind('}') + 1
        
        if json_start == -1 or json_end == 0:
            raise ValueError("Could not find JSON in Dart file")
        
        json_str = content[json_start:json_end]
        return json.loads(json_str)
    
    def _extract_region(self) -> str:
        """Extract AWS region"""
        return (
            self.config.get('data', {}).get('aws_region') or
            self.config.get('auth', {}).get('aws_region') or
            self.config.get('storage', {}).get('aws_region') or
            'us-east-1'
        )
    
    def _extract_api_id(self) -> str:
        """Extract AppSync API ID from GraphQL URL"""
        api_url = self.config.get('data', {}).get('url', '')
        match = re.search(r'https://([a-z0-9]+)\.appsync-api', api_url)
        return match.group(1) if match else 'unknown'
    
    def _extract_models(self) -> Dict[str, Dict]:
        """Extract all DynamoDB models"""
        models = {}
        model_introspection = self.config.get('data', {}).get('model_introspection', {})
        raw_models = model_introspection.get('models', {})
        
        for model_name, model_data in raw_models.items():
            pk_info = model_data.get('primaryKeyInfo', {})
            
            models[model_name] = {
                'name': model_name,
                'primary_key': pk_info.get('primaryKeyFieldName', 'id'),
                'sort_keys': pk_info.get('sortKeyFieldNames', []),
                'fields': list(model_data.get('fields', {}).keys())
            }
        
        return models
    
    def _extract_buckets(self) -> Dict[str, Dict]:
        """Extract all S3 buckets"""
        storage = self.config.get('storage', {})
        region = storage.get('aws_region', self.region)
        
        buckets = {}
        for bucket in storage.get('buckets', []):
            alias = bucket.get('name')
            buckets[alias] = {
                'alias': alias,
                'bucket_name': bucket.get('bucket_name'),
                'region': bucket.get('aws_region', region)
            }
        
        return buckets
    
    def get_all_models(self) -> Dict[str, Dict]:
        """Get all models (compatibility method)"""
        return self.models
    
    def get_all_buckets(self) -> Dict[str, Dict]:
        """Get all buckets (compatibility method)"""
        return self.buckets
    
    def print_summary(self):
        """Print what was discovered"""
        print(f"\n{SYMBOLS['config']} AUTO-DISCOVERED CONFIGURATION")
        print("=" * 70)
        print(f"\n{SYMBOLS['bullet']} Region: {self.region}")
        print(f"{SYMBOLS['bullet']} API ID: {self.api_id}")
        
        print(f"\n{SYMBOLS['database']} DynamoDB Models ({len(self.models)}):")
        for name, info in self.models.items():
            print(f"  • {name}")
            print(f"    PK: {info['primary_key']}, SK: {', '.join(info['sort_keys']) if info['sort_keys'] else 'None'}")
        
        print(f"\n{SYMBOLS['cloud']} S3 Buckets ({len(self.buckets)}):")
        for alias, info in self.buckets.items():
            print(f"  • {alias} → {info['bucket_name']}")
        
        print("=" * 70)


class SmartTableDiscovery:
    """
    Discovers the correct DynamoDB table automatically
    No user input needed!
    """
    
    def __init__(self, region: str):
        self.region = region
        self.dynamodb = boto3.client('dynamodb', region_name=region)
        self.cache_file = Path("table_mapping.json")
    
    def load_cached_table(self, model_name: str, api_id: str) -> Optional[str]:
        """Load cached table mapping"""
        if not self.cache_file.exists():
            return None
        
        try:
            with open(self.cache_file, 'r') as f:
                mappings = json.load(f)
            
            key = f"{model_name}_{api_id}"
            if key in mappings:
                table_name = mappings[key]['table_name']
                
                # Verify table exists
                try:
                    self.dynamodb.describe_table(TableName=table_name)
                    print(f"{SYMBOLS['success']} Using cached table: {table_name}")
                    return table_name
                except:
                    print(f"{SYMBOLS['warning']} Cached table no longer exists")
        except:
            pass
        
        return None
    
    def save_table_mapping(self, model_name: str, table_name: str, api_id: str):
        """Save discovered table for future use"""
        try:
            mappings = {}
            if self.cache_file.exists():
                with open(self.cache_file, 'r') as f:
                    mappings = json.load(f)
            
            key = f"{model_name}_{api_id}"
            mappings[key] = {
                'table_name': table_name,
                'discovered_at': datetime.now().isoformat(),
                'api_id': api_id,
                'model_name': model_name
            }
            
            with open(self.cache_file, 'w') as f:
                json.dump(mappings, f, indent=2)
            
            print(f"{SYMBOLS['success']} Saved mapping for future runs")
        except Exception as e:
            print(f"{SYMBOLS['warning']} Could not save mapping: {e}")
    
    def analyze_table_activity(self, table_name: str) -> Dict:
        """Analyze table to determine if it's active"""
        try:
            desc = self.dynamodb.describe_table(TableName=table_name)
            table_info = desc['Table']
            
            item_count = table_info.get('ItemCount', 0)
            table_size = table_info.get('TableSizeBytes', 0)
            creation_date = table_info.get('CreationDateTime')
            
            # Calculate activity score
            score = 0
            
            # Heavy weight on item count (most important indicator)
            if item_count > 0:
                score += item_count * 10
            
            # Table size contributes
            score += table_size / 1000
            
            # Recent tables score higher
            days_old = None
            if creation_date:
                days_old = (datetime.now(creation_date.tzinfo) - creation_date).days
                if days_old < 7:
                    score += 1000
                elif days_old < 30:
                    score += 500
                else:
                    score += 100
            
            return {
                'score': score,
                'item_count': item_count,
                'size_kb': table_size / 1024,
                'days_old': days_old,
                'has_items': item_count > 0,
                'is_recent': days_old < 30 if days_old else False
            }
        except Exception as e:
            return {'score': 0, 'error': str(e)}
    
    def discover_active_table(self, model_name: str, api_id: str) -> Optional[str]:
        """
        Discover which table is actually being used
        Returns the most likely active table
        """
        # List all tables
        all_tables = []
        paginator = self.dynamodb.get_paginator('list_tables')
        for page in paginator.paginate():
            all_tables.extend(page['TableNames'])
        
        # Find matching tables
        model_lower = model_name.lower()
        matching_tables = [
            t for t in all_tables
            if t.lower().startswith(model_lower) and t.lower().endswith('-none')
        ]
        
        if not matching_tables:
            print(f"{SYMBOLS['error']} No tables found for model: {model_name}")
            return None
        
        if len(matching_tables) == 1:
            print(f"{SYMBOLS['success']} Found table: {matching_tables[0]}")
            return matching_tables[0]
        
        # Multiple tables - analyze activity
        print(f"\n{SYMBOLS['info']} Found {len(matching_tables)} tables, analyzing...")
        
        table_scores = {}
        for table_name in matching_tables:
            activity = self.analyze_table_activity(table_name)
            table_scores[table_name] = activity
            
            print(f"\n  📋 {table_name}:")
            print(f"     Items: {activity.get('item_count', 0):,}")
            print(f"     Size: {activity.get('size_kb', 0):.2f} KB")
            if activity.get('days_old'):
                print(f"     Age: {activity['days_old']} days")
            print(f"     Score: {activity.get('score', 0):.0f}")
        
        # Select best table
        best_table = max(table_scores.items(), key=lambda x: x[1].get('score', 0))[0]
        best_info = table_scores[best_table]
        
        confidence = 'HIGH' if best_info['score'] > 1000 else 'MEDIUM' if best_info['score'] > 100 else 'LOW'
        
        print(f"\n{SYMBOLS['success']} AUTO-SELECTED: {best_table}")
        print(f"{SYMBOLS['info']} Confidence: {confidence}")
        
        if best_info.get('has_items'):
            print(f"{SYMBOLS['check']} Reason: Has {best_info['item_count']:,} items (active)")
        elif best_info.get('is_recent'):
            print(f"{SYMBOLS['check']} Reason: Most recent table")
        
        return best_table


class SmartPipelineOrchestrator:
    """
    Smart orchestrator that auto-configures and auto-discovers from amplify_outputs.dart
    """
    
    def __init__(self, use_perplexity: bool = True, 
                 context_local_dir: Optional[str] = None,
                 context_s3_bucket: Optional[str] = None,
                 context_s3_prefix: str = "admin-data"):
        self.use_perplexity = use_perplexity
        self.context_local_dir = context_local_dir
        self.context_s3_bucket = context_s3_bucket
        self.context_s3_prefix = context_s3_prefix
        
        # Will be initialized on demand
        self.prompt_generator = None
        self.uploader = None
        self.amplify_config = None
        self.table_discovery = None
        
        # Cache for discovered resources
        self.discovered_table = None
        self.selected_model = None
        self.selected_bucket = None
    
    def load_amplify_config(self, amplify_path: str) -> AmplifyAutoConfig:
        """Load and cache amplify configuration"""
        if not self.amplify_config:
            print(f"\n{SYMBOLS['config']} Loading Amplify configuration...")
            self.amplify_config = AmplifyAutoConfig(amplify_path)
            self.amplify_config.print_summary()
        return self.amplify_config
    
    def initialize_table_discovery(self):
        """Initialize table discovery if needed"""
        if not self.table_discovery and self.amplify_config:
            self.table_discovery = SmartTableDiscovery(
                region=self.amplify_config.region
            )
    
    def discover_table_for_model(self, model_name: str) -> Optional[str]:
        """Discover actual DynamoDB table name"""
        self.initialize_table_discovery()
        
        print(f"\n{SYMBOLS['search']} Discovering table for {model_name}...")
        
        # Check cache first
        cached = self.table_discovery.load_cached_table(
            model_name,
            self.amplify_config.api_id
        )
        
        if cached:
            return cached
        
        # Auto-discover
        table_name = self.table_discovery.discover_active_table(
            model_name,
            self.amplify_config.api_id
        )
        
        if table_name:
            # Save for future
            self.table_discovery.save_table_mapping(
                model_name,
                table_name,
                self.amplify_config.api_id
            )
        
        return table_name
    
    def auto_select_model_and_bucket(self, amplify_path: str) -> Tuple[Optional[str], Optional[str]]:
        """Automatically select the best model and bucket"""
        config = self.load_amplify_config(amplify_path)
        
        # Get all available models and buckets
        models = config.get_all_models()
        buckets = config.get_all_buckets()
        
        # Print what was found
        print(f"\n{SYMBOLS['info']} Auto-discovered resources:")
        print(f"  Models: {len(models)}")
        print(f"  Buckets: {len(buckets)}")
        
        # Select model (prefer RemRefDataEvent, or first available)
        model_name = None
        if 'RemRefDataEvent' in models:
            model_name = 'RemRefDataEvent'
            print(f"  {SYMBOLS['success']} Selected model: {model_name} (default)")
        elif models:
            model_name = list(models.keys())[0]
            print(f"  {SYMBOLS['info']} Selected model: {model_name} (first available)")
        else:
            print(f"  {SYMBOLS['error']} No models found in configuration!")
            return None, None
        
        # Select bucket (prefer remRefDataEvents, or first available)
        bucket_alias = None
        if 'remRefDataEvents' in buckets:
            bucket_alias = 'remRefDataEvents'
            print(f"  {SYMBOLS['success']} Selected bucket: {bucket_alias} (default)")
        elif buckets:
            bucket_alias = list(buckets.keys())[0]
            print(f"  {SYMBOLS['info']} Selected bucket: {bucket_alias} (first available)")
        else:
            print(f"  {SYMBOLS['warning']} No buckets found - S3 uploads will be skipped")
        
        # Store selections
        self.selected_model = model_name
        self.selected_bucket = bucket_alias
        
        # Discover actual table name
        if model_name:
            self.discovered_table = self.discover_table_for_model(model_name)
            if self.discovered_table:
                print(f"\n{SYMBOLS['database']} Target Table: {self.discovered_table}")
        
        if bucket_alias:
            bucket_info = buckets[bucket_alias]
            print(f"{SYMBOLS['cloud']} Target Bucket: {bucket_info['bucket_name']}")
        
        return model_name, bucket_alias
    
    def print_banner(self):
        """Print welcome banner"""
        print("\n" + "="*80)
        print(f"{SYMBOLS['rocket']} SMART PIPELINE ORCHESTRATOR v2.0")
        print(f"{SYMBOLS['brain']} AI-Powered + Auto-Configuration + Auto-Discovery")
        print("="*80)
        print(f"\n{SYMBOLS['info']} This pipeline:")
        print(f"  ✓ Auto-extracts config from amplify_outputs.dart")
        print(f"  ✓ Auto-discovers active DynamoDB tables")
        print(f"  ✓ Auto-detects S3 buckets")
        print(f"  ✓ AI-powered metadata generation")
        print(f"  ✓ Multi-category question generation")
        print(f"  ✓ Complete AWS deployment")
        print("="*80)
    
    def print_mode_selection(self):
        """Print mode selection menu"""
        print(f"\n{SYMBOLS['target']} SELECT WORKFLOW MODE:")
        print("\n" + "─"*80)
        
        print(f"\n  1. {SYMBOLS['rocket']} FULL PIPELINE (Recommended)")
        print(f"     ├─ Generate metadata (AI or manual)")
        print(f"     ├─ Generate questions")
        print(f"     ├─ Upload to AWS")
        print(f"     └─ Archive files")
        print(f"     {SYMBOLS['info']} Best for: Complete end-to-end workflow")
        
        print(f"\n  2. {SYMBOLS['brain']} METADATA ONLY")
        print(f"     ├─ Generate metadata (AI or manual)")
        print(f"     └─ Create/update delta file")
        print(f"     {SYMBOLS['info']} Best for: Building metadata batches")
        
        print(f"\n  3. {SYMBOLS['question']} QUESTIONS ONLY")
        print(f"     ├─ Use existing delta file")
        print(f"     ├─ Generate questions")
        print(f"     ├─ Upload to AWS")
        print(f"     └─ Archive files")
        print(f"     {SYMBOLS['info']} Best for: Delta ready, just need questions")
        
        print("\n" + "─"*80)
    
    def get_mode_choice(self) -> int:
        """Get user's mode choice"""
        while True:
            try:
                choice = input(f"\n{SYMBOLS['target']} Enter mode (1-3): ").strip()
                mode = int(choice)
                if 1 <= mode <= 3:
                    return mode
                print(f"{SYMBOLS['error']} Please enter 1, 2, or 3")
            except ValueError:
                print(f"{SYMBOLS['error']} Invalid input. Please enter a number (1-3)")
            except KeyboardInterrupt:
                print(f"\n{SYMBOLS['info']} Cancelled by user")
                sys.exit(0)
    
    def run_metadata_generation(self) -> bool:
        """Run metadata generation (step 1)"""
        print("\n" + "="*80)
        print(f"{SYMBOLS['brain']} STEP 1: METADATA GENERATION")
        print("="*80)
        
        if not self.prompt_generator:
            self.prompt_generator = UnifiedPromptGenerator(
                use_perplexity=self.use_perplexity,
                enable_llm=True
            )
        
        # Check if delta already exists
        delta_path = Path("output/ref_data_delta.json")
        if delta_path.exists():
            print(f"\n{SYMBOLS['warning']} Delta file already exists!")
            print(f"{SYMBOLS['info']} File: {delta_path}")
            
            choice = input(f"\n{SYMBOLS['target']} Add to existing delta? (yes/no): ").strip().lower()
            if choice not in ['yes', 'y']:
                print(f"{SYMBOLS['info']} Using existing delta file")
                return True
        
        # Run the prompt generator
        try:
            self.prompt_generator.run()
            
            # Check if delta was created
            if delta_path.exists():
                print(f"\n{SYMBOLS['success']} Metadata generation complete!")
                print(f"{SYMBOLS['file']} Delta file: {delta_path}")
                return True
            else:
                print(f"\n{SYMBOLS['warning']} No delta file created")
                return False
        except Exception as e:
            print(f"\n{SYMBOLS['error']} Metadata generation failed: {e}")
            return False
    
    def run_question_generation(self, amplify_config: str, 
                               delta_path: str = "output/ref_data_delta.json",
                               ref_data_path: str = "output/ref_data.json",
                               model_name: Optional[str] = None,
                               bucket_alias: Optional[str] = None) -> Optional[Dict]:
        """Run question generation and AWS upload (steps 2-4)"""
        print("\n" + "="*80)
        print(f"{SYMBOLS['question']} STEP 2: QUESTION GENERATION & AWS UPLOAD")
        print("="*80)
        
        # Check if delta exists
        if not Path(delta_path).exists():
            print(f"{SYMBOLS['error']} Delta file not found: {delta_path}")
            return None
        
        # Auto-select model and bucket if not provided
        if not model_name or not bucket_alias:
            print(f"\n{SYMBOLS['gear']} Auto-detecting and discovering resources...")
            auto_model, auto_bucket = self.auto_select_model_and_bucket(amplify_config)
            
            model_name = model_name or auto_model
            bucket_alias = bucket_alias or auto_bucket
            
            if not model_name:
                print(f"{SYMBOLS['error']} Could not determine model name")
                return None
        elif not self.discovered_table:
            # Model was provided but table not discovered yet
            self.load_amplify_config(amplify_config)
            self.discovered_table = self.discover_table_for_model(model_name)
        
        # Verify we have a discovered table
        if not self.discovered_table:
            print(f"\n{SYMBOLS['error']} Could not discover DynamoDB table for {model_name}")
            print(f"{SYMBOLS['info']} Please check your AWS credentials and table exists")
            return None
        
        # Initialize uploader if needed
        if not self.uploader:
            print(f"\n{SYMBOLS['gear']} Initializing AWS uploader...")
            self.uploader = AmplifyDynamoDBUploader(
                use_perplexity=self.use_perplexity,
                context_local_dir=self.context_local_dir,
                context_s3_bucket=self.context_s3_bucket,
                context_s3_prefix=self.context_s3_prefix
            )
        
        # Inject discovered table name into uploader
        # The uploader will use this during table discovery
        self.uploader._override_table_name = self.discovered_table
        print(f"{SYMBOLS['database']} Using discovered table: {self.discovered_table}")
        
        try:
            # Run the full pipeline
            results = self.uploader.run_full_pipeline(
                amplify_config_file=amplify_config,
                delta_json_path=delta_path,
                ref_data_path=ref_data_path,
                model_name=model_name,
                bucket_alias=bucket_alias
            )
            
            return results
            
        finally:
            # Clean up override
            if hasattr(self.uploader, '_override_table_name'):
                delattr(self.uploader, '_override_table_name')
        
        return results
    
    def run_full_pipeline(self, amplify_config: str,
                         delta_path: str = "output/ref_data_delta.json",
                         ref_data_path: str = "output/ref_data.json",
                         model_name: Optional[str] = None,
                         bucket_alias: Optional[str] = None) -> bool:
        """Run the complete pipeline"""
        self.print_banner()
        
        # Step 1: Generate metadata
        print(f"\n{SYMBOLS['arrow']} Starting Step 1: Metadata Generation")
        if not self.run_metadata_generation():
            print(f"\n{SYMBOLS['error']} Pipeline halted: Metadata generation failed")
            return False
        
        # Confirm before continuing
        print(f"\n{SYMBOLS['check']} Metadata generation complete!")
        choice = input(f"\n{SYMBOLS['target']} Continue to question generation? (yes/no): ").strip().lower()
        
        if choice not in ['yes', 'y']:
            print(f"\n{SYMBOLS['info']} Pipeline stopped after metadata generation")
            print(f"{SYMBOLS['info']} You can resume later with mode 3 (Questions Only)")
            return True
        
        # Step 2-4: Generate questions and upload
        print(f"\n{SYMBOLS['arrow']} Starting Steps 2-4: Questions + AWS Upload")
        results = self.run_question_generation(
            amplify_config=amplify_config,
            delta_path=delta_path,
            ref_data_path=ref_data_path,
            model_name=model_name,
            bucket_alias=bucket_alias
        )
        
        if results and results.get('all_succeeded'):
            print(f"\n{SYMBOLS['rocket']} FULL PIPELINE COMPLETE!")
            return True
        else:
            print(f"\n{SYMBOLS['error']} Pipeline completed with failures")
            return False
    
    def run_interactive(self, amplify_config: Optional[str] = None,
                       delta_path: str = "output/ref_data_delta.json",
                       ref_data_path: str = "output/ref_data.json") -> bool:
        """Run in interactive mode"""
        self.print_banner()
        self.print_mode_selection()
        
        mode = self.get_mode_choice()
        
        if mode == 1:
            # Full pipeline
            print(f"\n{SYMBOLS['rocket']} Running FULL PIPELINE")
            if not amplify_config:
                amplify_config = input(f"\n{SYMBOLS['target']} Enter path to amplify_outputs.dart: ").strip()
            
            return self.run_full_pipeline(
                amplify_config=amplify_config,
                delta_path=delta_path,
                ref_data_path=ref_data_path
            )
        
        elif mode == 2:
            # Metadata only
            print(f"\n{SYMBOLS['brain']} Running METADATA ONLY")
            success = self.run_metadata_generation()
            
            if success:
                print(f"\n{SYMBOLS['success']} Metadata generation complete!")
                print(f"\n{SYMBOLS['info']} Next steps:")
                print(f"  1. Review delta file: {delta_path}")
                print(f"  2. Run mode 3 to generate questions and upload")
            
            return success
        
        elif mode == 3:
            # Questions only
            print(f"\n{SYMBOLS['question']} Running QUESTIONS ONLY")
            
            if not amplify_config:
                amplify_config = input(f"\n{SYMBOLS['target']} Enter path to amplify_outputs.dart: ").strip()
            
            # Check if delta exists
            if not Path(delta_path).exists():
                print(f"\n{SYMBOLS['error']} Delta file not found: {delta_path}")
                print(f"{SYMBOLS['info']} Please run mode 2 first to generate metadata")
                return False
            
            results = self.run_question_generation(
                amplify_config=amplify_config,
                delta_path=delta_path,
                ref_data_path=ref_data_path
            )
            
            if results and results.get('all_succeeded'):
                print(f"\n{SYMBOLS['success']} Questions generated and uploaded!")
                return True
            else:
                print(f"\n{SYMBOLS['error']} Question generation had failures")
                return False
        
        return False


def print_usage():
    """Print usage information"""
    print("\n" + "="*80)
    print(f"{SYMBOLS['rocket']} SMART PIPELINE ORCHESTRATOR v2.0 - USAGE")
    print("="*80)
    
    print(f"\n{SYMBOLS['info']} INTERACTIVE MODE (Recommended):")
    print("  python3 pipeline_orchestrator_new.py")
    print("  python3 pipeline_orchestrator_new.py --interactive")
    
    print(f"\n{SYMBOLS['gear']} COMMAND-LINE MODE (App/Env):")
    print("\n  Full Pipeline:")
    print("    python3 pipeline_orchestrator_new.py --app App1 --env Dev --mode full")
    print("    python3 pipeline_orchestrator_new.py --app App1 --env Prod --mode full")
    
    print("\n  Metadata Only:")
    print("    python3 pipeline_orchestrator_new.py --mode metadata")
    
    print("\n  Questions Only:")
    print("    python3 pipeline_orchestrator_new.py --app App1 --env Dev --mode questions")
    
    print(f"\n{SYMBOLS['gear']} COMMAND-LINE MODE (Direct Path):")
    print("\n  Full Pipeline:")
    print('    python3 pipeline_orchestrator_new.py "config/amplify_outputs.dart" --mode full')
    
    print("\n  Questions Only:")
    print('    python3 pipeline_orchestrator_new.py "config/amplify_outputs.dart" --mode questions')
    
    print(f"\n{SYMBOLS['bullet']} OPTIONS:")
    print("  --app APP_NAME          : Application name (e.g., App1)")
    print("  --env ENV_NAME          : Environment name (e.g., Dev, Prod)")
    print("  --mode MODE             : full, metadata, or questions")
    print("  --delta PATH            : Delta JSON path (default: output/ref_data_delta.json)")
    print("  --ref-data PATH         : Reference data path (default: output/ref_data.json)")
    print("  --openai                : Use OpenAI instead of Perplexity")
    print("  --context-local DIR     : Enable local context directory")
    print("  --context-s3 BUCKET     : Enable S3 context bucket")
    print("  --interactive           : Force interactive mode")
    
    print(f"\n{SYMBOLS['light']} KEY FEATURES:")
    print("  ✓ Auto-extracts config from amplify_outputs.dart")
    print("  ✓ Auto-discovers active DynamoDB tables")
    print("  ✓ Caches table mappings for fast subsequent runs")
    print("  ✓ Auto-detects S3 buckets")
    print("  ✓ Smart defaults with manual override if needed")
    
    print(f"\n{SYMBOLS['light']} EXAMPLES:")
    
    print("\n  1. Interactive mode (easiest):")
    print("     export PERPLEXITY_API_KEY='your-key'")
    print("     python3 pipeline_orchestrator_new.py")
    
    print("\n  2. Full pipeline with app/env (NEW - RECOMMENDED):")
    print("     python3 pipeline_orchestrator_new.py --app App1 --env Dev --mode full")
    
    print("\n  3. Switch environments easily:")
    print("     python3 pipeline_orchestrator_new.py --app App1 --env Prod --mode full")
    
    print("\n  4. Generate metadata only:")
    print("     python3 pipeline_orchestrator_new.py --mode metadata")
    
    print("\n  5. Generate questions from existing delta:")
    print("     python3 pipeline_orchestrator_new.py --app App1 --env Dev --mode questions")
    
    print(f"\n{SYMBOLS['info']} CONFIG PATH RESOLUTION:")
    print("  When using --app and --env:")
    print("    Looks for: config/{app}/{env}/amplify_outputs.dart")
    print("    Or:        config/{app}/{env}/amplify_outputs.json")
    print("\n  Example:")
    print("    --app App1 --env Dev")
    print("    → config/App1/Dev/amplify_outputs.dart")
    
    print(f"\n{SYMBOLS['info']} HOW AUTO-DISCOVERY WORKS:")
    print("  First run:")
    print("    • Lists all DynamoDB tables")
    print("    • Analyzes each table (item count, size, age)")
    print("    • Selects most active table automatically")
    print("    • Saves choice to table_mapping.json")
    
    print("\n  Subsequent runs:")
    print("    • Uses cached table (instant!)")
    print("    • No more prompts or waiting")
    
    print("\n" + "="*80)


def main():
    # Check for help first
    if '-h' in sys.argv or '--help' in sys.argv:
        print_usage()
        return 0
    
    parser = argparse.ArgumentParser(
        description="Smart Pipeline Orchestrator with Auto-Configuration and Discovery",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        add_help=False
    )
    
    # NEW: Add app and env parameters
    parser.add_argument("--app", 
                       help="Application name (e.g., App1)")
    parser.add_argument("--env", 
                       help="Environment name (e.g., Dev, Prod)")
    
    # Keep original parameter for backward compatibility
    parser.add_argument("amplify_outputs", nargs='?', default=None,
                       help="Path to amplify_outputs.dart (or use --app/--env)")
    
    parser.add_argument("--mode", choices=['full', 'metadata', 'questions'],
                       help="Pipeline mode: full, metadata, or questions")
    parser.add_argument("--delta", default="output/ref_data_delta.json",
                       help="Path to delta JSON file")
    parser.add_argument("--ref-data", default="output/ref_data.json",
                       help="Path to reference data JSON file")
    parser.add_argument("--openai", action="store_true",
                       help="Use OpenAI instead of Perplexity")
    parser.add_argument("--context-local",
                       help="Enable local context directory")
    parser.add_argument("--context-s3",
                       help="Enable S3 context bucket")
    parser.add_argument("--context-s3-prefix", default="admin-data",
                       help="S3 context prefix")
    parser.add_argument("--interactive", action="store_true",
                       help="Force interactive mode")
    parser.add_argument("-h", "--help", action="store_true",
                       help="Show help message")
    
    # Parse args with proper handling of spaces in paths
    args, unknown = parser.parse_known_args()
    
    # If there are unknown args and no amplify_outputs, it might be a path with spaces
    if unknown and not args.amplify_outputs:
        # Try to reconstruct the path
        potential_path = ' '.join([args.amplify_outputs or ''] + unknown).strip()
        if os.path.exists(potential_path):
            args.amplify_outputs = potential_path
        else:
            print(f"{SYMBOLS['error']} Unrecognized arguments or invalid path")
            print(f"  Try quoting paths with spaces: \"path with spaces\"")
            return 1
    
    # Show help if requested
    if args.help:
        print_usage()
        return 0
    
    # NEW: Resolve amplify config path
    amplify_config_path = None
    try:
        if args.app or args.env:
            # Validate both are provided
            if not (args.app and args.env):
                print(f"\n{SYMBOLS['error']} Both --app and --env required when using app/env mode")
                print(f"  Got: app={args.app}, env={args.env}")
                return 1
            
            amplify_config_path = resolve_amplify_path(
                app_name=args.app,
                env_name=args.env,
                direct_path=args.amplify_outputs
            )
        elif args.amplify_outputs:
            amplify_config_path = resolve_amplify_path(
                direct_path=args.amplify_outputs
            )
    except (FileNotFoundError, ValueError) as e:
        print(f"\n{SYMBOLS['error']} {e}")
        return 1
    
    # Validate arguments based on mode
    if args.mode in ['full', 'questions'] and not amplify_config_path:
        print(f"\n{SYMBOLS['error']} Amplify config required for '{args.mode}' mode")
        print(f"\n{SYMBOLS['info']} Usage options:")
        print(f"  Option 1: python3 pipeline_orchestrator_new.py --app App1 --env Dev --mode {args.mode}")
        print(f"  Option 2: python3 pipeline_orchestrator_new.py \"<path>\" --mode {args.mode}")
        return 1
    
    # Check for API key
    use_perplexity = not args.openai
    api_key_var = "PERPLEXITY_API_KEY" if use_perplexity else "OPENAI_API_KEY"
    
    # API key only needed for metadata/full modes
    if args.mode in ['metadata', 'full', None] and not os.getenv(api_key_var):
        print(f"\n{SYMBOLS['error']} No API key found!")
        print(f"  Please set {api_key_var} environment variable:")
        print(f"  export {api_key_var}='your-api-key-here'")
        return 1
    
    # Check AWS credentials for questions/full modes
    if args.mode in ['questions', 'full']:
        try:
            import boto3
            # Quick check to see if credentials are configured
            boto3.client('sts').get_caller_identity()
        except Exception as e:
            print(f"\n{SYMBOLS['error']} AWS credentials not configured!")
            print(f"  Please configure AWS credentials:")
            print(f"  aws configure")
            print(f"  or set AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY")
            return 1
    
    # Initialize orchestrator
    orchestrator = SmartPipelineOrchestrator(
        use_perplexity=use_perplexity,
        context_local_dir=args.context_local,
        context_s3_bucket=args.context_s3,
        context_s3_prefix=args.context_s3_prefix
    )
    
    # Determine if interactive mode
    interactive = args.interactive or (not args.mode and not amplify_config_path)
    
    if interactive:
        # Interactive mode
        success = orchestrator.run_interactive(
            amplify_config=amplify_config_path,
            delta_path=args.delta,
            ref_data_path=args.ref_data
        )
    else:
        # Command-line mode
        if args.mode == 'metadata':
            # Metadata only
            orchestrator.print_banner()
            success = orchestrator.run_metadata_generation()
            
            if success:
                print(f"\n{SYMBOLS['success']} Metadata generation complete!")
                print(f"\n{SYMBOLS['info']} Next steps:")
                print(f"  1. Review delta file: {args.delta}")
                print(f"  2. Run with --mode questions to generate questions and upload")
            
        elif args.mode == 'questions':
            # Questions only
            if not amplify_config_path:
                print(f"{SYMBOLS['error']} Amplify config required for questions mode")
                print(f"\n{SYMBOLS['info']} Usage:")
                print(f'  python3 pipeline_orchestrator_new.py --app App1 --env Dev --mode questions')
                return 1
            
            orchestrator.print_banner()
            
            # Check if delta exists
            if not Path(args.delta).exists():
                print(f"\n{SYMBOLS['error']} Delta file not found: {args.delta}")
                print(f"{SYMBOLS['info']} Please run with --mode metadata first")
                return 1
            
            results = orchestrator.run_question_generation(
                amplify_config=amplify_config_path,
                delta_path=args.delta,
                ref_data_path=args.ref_data
            )
            success = results and results.get('all_succeeded')
            
            if success:
                print(f"\n{SYMBOLS['success']} Questions generated and uploaded!")
            else:
                print(f"\n{SYMBOLS['error']} Question generation had failures")
            
        elif args.mode == 'full':
            # Full pipeline
            if not amplify_config_path:
                print(f"{SYMBOLS['error']} Amplify config required for full mode")
                print(f"\n{SYMBOLS['info']} Usage:")
                print(f'  python3 pipeline_orchestrator_new.py --app App1 --env Dev --mode full')
                return 1
            
            success = orchestrator.run_full_pipeline(
                amplify_config=amplify_config_path,
                delta_path=args.delta,
                ref_data_path=args.ref_data
            )
        else:
            # No mode specified and no interactive flag
            print(f"{SYMBOLS['error']} No mode specified")
            print_usage()
            return 1
    
    # Print final summary
    if success:
        print(f"\n{'='*80}")
        print(f"{SYMBOLS['rocket']} PIPELINE COMPLETED SUCCESSFULLY!")
        print(f"{'='*80}")
        
        # Show discovered resources if available
        if orchestrator.discovered_table:
            print(f"\n{SYMBOLS['database']} DynamoDB Table: {orchestrator.discovered_table}")
        if orchestrator.selected_bucket and orchestrator.amplify_config:
            bucket_info = orchestrator.amplify_config.buckets.get(orchestrator.selected_bucket, {})
            if bucket_info:
                print(f"{SYMBOLS['cloud']} S3 Bucket: {bucket_info.get('bucket_name', 'N/A')}")
        
        print(f"\n{SYMBOLS['info']} Table mapping cached for future runs")
        print(f"{SYMBOLS['check']} Next run will be instant!\n")
    
    return 0 if success else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print(f"\n\n{SYMBOLS['warning']} Interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n{SYMBOLS['error']} Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
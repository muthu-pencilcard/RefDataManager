#!/usr/bin/env python3
"""
Smart Pipeline Orchestrator with Auto-Configuration
Automatically extracts DynamoDB models and S3 buckets from amplify_outputs.dart
No need to specify --model or --bucket flags!
"""

import sys
import os
import argparse
from pathlib import Path
from typing import Optional, Dict, List

# Import from existing modules
try:
    from enhanced_trivia_generator import AmplifyDynamoDBUploader
    from enhanced_prompt_multilang import UnifiedPromptGenerator
    from improved_config import AmplifyConfigAutoLoader
except ImportError:
    sys.path.append(os.path.dirname(os.path.abspath(__file__)))
    from enhanced_trivia_generator import AmplifyDynamoDBUploader
    from enhanced_prompt_multilang import UnifiedPromptGenerator
    from improved_config import AmplifyConfigAutoLoader

# Complete symbol set for the orchestrator
SYMBOLS = {
    'target': '🎯', 'success': '✅', 'error': '❌', 'warning': '⚠️', 'info': 'ℹ️',
    'stats': '📊', 'file': '📄', 'folder': '📂', 'arrow': '→', 'bullet': '•',
    'rocket': '🚀', 'gear': '⚙️', 'cloud': '☁️', 'database': '🗄️', 'clock': '⏱️',
    'check': '✓', 'cross': '✗', 'upload': '📤', 'config': '⚙️', 'merge': '🔀',
    'light': '💡', 'question': '❓', 'academic': '🎓', 'flashcard': '🃏', 'book': '📚',
    'search': '🔍', 'robot': '🤖', 'brain': '🧠'
}


class SmartPipelineOrchestrator:
    """
    Smart orchestrator that auto-configures from amplify_outputs.dart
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
    
    def load_amplify_config(self, amplify_path: str) -> AmplifyConfigAutoLoader:
        """Load and cache amplify configuration"""
        if not self.amplify_config:
            print(f"\n{SYMBOLS['config']} Loading Amplify configuration...")
            self.amplify_config = AmplifyConfigAutoLoader(amplify_path)
            print(f"{SYMBOLS['success']} Configuration loaded")
        return self.amplify_config
    
    def auto_select_model_and_bucket(self, amplify_path: str) -> tuple:
        """Automatically select the best model and bucket"""
        config = self.load_amplify_config(amplify_path)
        
        # Get all available models and buckets
        models = config.get_all_models()
        buckets = config.get_all_buckets()
        
        # Print what was found
        print(f"\n{SYMBOLS['info']} Auto-discovered configuration:")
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
        
        return model_name, bucket_alias
    
    def print_banner(self):
        """Print welcome banner"""
        print("\n" + "="*80)
        print(f"{SYMBOLS['rocket']} SMART PIPELINE ORCHESTRATOR")
        print(f"{SYMBOLS['brain']} AI-Powered + Auto-Configuration")
        print("="*80)
        print(f"\n{SYMBOLS['info']} This pipeline:")
        print(f"  ✓ Auto-detects DynamoDB models")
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
            print(f"\n{SYMBOLS['gear']} Auto-detecting configuration...")
            auto_model, auto_bucket = self.auto_select_model_and_bucket(amplify_config)
            
            model_name = model_name or auto_model
            bucket_alias = bucket_alias or auto_bucket
            
            if not model_name:
                print(f"{SYMBOLS['error']} Could not determine model name")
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
        
        # Run the full pipeline
        results = self.uploader.run_full_pipeline(
            amplify_config_file=amplify_config,
            delta_json_path=delta_path,
            ref_data_path=ref_data_path,
            model_name=model_name,
            bucket_alias=bucket_alias
        )
        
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
    print(f"{SYMBOLS['rocket']} SMART PIPELINE ORCHESTRATOR - USAGE")
    print("="*80)
    
    print(f"\n{SYMBOLS['info']} INTERACTIVE MODE (Recommended):")
    print("  python3 pipeline_orchestrator.py")
    print("  python3 pipeline_orchestrator.py --interactive")
    
    print(f"\n{SYMBOLS['gear']} COMMAND-LINE MODE:")
    print("\n  Full Pipeline:")
    print("    python3 pipeline_orchestrator.py <amplify_outputs.dart> --mode full")
    
    print("\n  Metadata Only:")
    print("    python3 pipeline_orchestrator.py --mode metadata")
    
    print("\n  Questions Only:")
    print("    python3 pipeline_orchestrator.py <amplify_outputs.dart> --mode questions")
    
    print(f"\n{SYMBOLS['bullet']} OPTIONS:")
    print("  --mode MODE              : full, metadata, or questions")
    print("  --delta PATH            : Delta JSON path (default: output/ref_data_delta.json)")
    print("  --ref-data PATH         : Reference data path (default: output/ref_data.json)")
    print("  --openai                : Use OpenAI instead of Perplexity")
    print("  --context-local DIR     : Enable local context directory")
    print("  --context-s3 BUCKET     : Enable S3 context bucket")
    print("  --interactive           : Force interactive mode")
    
    print(f"\n{SYMBOLS['light']} KEY FEATURES:")
    print("  ✓ Auto-detects DynamoDB models from amplify config")
    print("  ✓ Auto-detects S3 buckets from amplify config")
    print("  ✓ No need to specify --model or --bucket flags!")
    print("  ✓ Smart defaults with manual override if needed")
    
    print(f"\n{SYMBOLS['light']} EXAMPLES:")
    
    print("\n  1. Interactive mode (easiest):")
    print("     export PERPLEXITY_API_KEY='your-key'")
    print("     python3 pipeline_orchestrator.py")
    
    print("\n  2. Full pipeline (auto-config):")
    print('     python3 pipeline_orchestrator.py "config/amplify_outputs.dart" --mode full')
    
    print("\n  3. Generate metadata only:")
    print("     python3 pipeline_orchestrator.py --mode metadata")
    
    print("\n  4. Generate questions from existing delta (auto-config):")
    print('     python3 pipeline_orchestrator.py "config/amplify_outputs.dart" --mode questions')
    
    print("\n  5. With context:")
    print('     python3 pipeline_orchestrator.py "config/amplify_outputs.dart" \\')
    print("       --mode full --context-local context_output")
    
    print("\n" + "="*80)


def main():
    # Check for help first
    if '-h' in sys.argv or '--help' in sys.argv:
        print_usage()
        return 0
    
    parser = argparse.ArgumentParser(
        description="Smart Pipeline Orchestrator with Auto-Configuration",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        add_help=False
    )
    
    parser.add_argument("amplify_outputs", nargs='?', default=None,
                       help="Path to amplify_outputs.dart (optional for metadata mode)")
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
    
    # Validate arguments based on mode
    if args.mode in ['full', 'questions'] and not args.amplify_outputs:
        print(f"\n{SYMBOLS['error']} amplify_outputs path required for '{args.mode}' mode")
        print(f"\n{SYMBOLS['info']} Usage:")
        if args.mode == 'full':
            print(f'  python3 pipeline_orchestrator.py "<amplify_outputs.dart>" --mode full')
        else:
            print(f'  python3 pipeline_orchestrator.py "<amplify_outputs.dart>" --mode questions')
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
    
    # Initialize orchestrator
    orchestrator = SmartPipelineOrchestrator(
        use_perplexity=use_perplexity,
        context_local_dir=args.context_local,
        context_s3_bucket=args.context_s3,
        context_s3_prefix=args.context_s3_prefix
    )
    
    # Determine if interactive mode
    interactive = args.interactive or (not args.mode and not args.amplify_outputs)
    
    if interactive:
        # Interactive mode
        success = orchestrator.run_interactive(
            amplify_config=args.amplify_outputs,
            delta_path=args.delta,
            ref_data_path=args.ref_data
        )
    else:
        # Command-line mode
        if args.mode == 'metadata':
            # Metadata only
            orchestrator.print_banner()
            success = orchestrator.run_metadata_generation()
            
        elif args.mode == 'questions':
            # Questions only
            if not args.amplify_outputs:
                print(f"{SYMBOLS['error']} amplify_outputs path required for questions mode")
                print(f"\n{SYMBOLS['info']} Usage:")
                print(f'  python3 pipeline_orchestrator.py "<amplify_outputs.dart>" --mode questions')
                return 1
            
            orchestrator.print_banner()
            results = orchestrator.run_question_generation(
                amplify_config=args.amplify_outputs,
                delta_path=args.delta,
                ref_data_path=args.ref_data
            )
            success = results and results.get('all_succeeded')
            
        elif args.mode == 'full':
            # Full pipeline
            if not args.amplify_outputs:
                print(f"{SYMBOLS['error']} amplify_outputs path required for full mode")
                print(f"\n{SYMBOLS['info']} Usage:")
                print(f'  python3 pipeline_orchestrator.py "<amplify_outputs.dart>" --mode full')
                return 1
            
            success = orchestrator.run_full_pipeline(
                amplify_config=args.amplify_outputs,
                delta_path=args.delta,
                ref_data_path=args.ref_data
            )
        else:
            # No mode specified and no interactive flag
            print(f"{SYMBOLS['error']} No mode specified")
            print_usage()
            return 1
    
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
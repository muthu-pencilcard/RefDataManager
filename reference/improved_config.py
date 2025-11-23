#!/usr/bin/env python3
"""
Improved Configuration Loader
Automatically extracts all Amplify config from amplify_outputs.dart
Eliminates redundant config in pipeline_config.json
"""

import json
import re
from pathlib import Path
from typing import Dict, Any, Optional

class AmplifyConfigAutoLoader:
    """
    Automatically loads and extracts all necessary values from amplify_outputs.dart
    No need to hardcode model_name, bucket_alias, or app_id
    """
    
    def __init__(self, amplify_dart_path: str):
        self.dart_path = amplify_dart_path
        self.config = self._load_and_parse()
        self.app_id = self._extract_app_id()
    
    def _load_and_parse(self) -> Dict[str, Any]:
        """Load and parse amplify_outputs.dart"""
        with open(self.dart_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Extract JSON from Dart file
        json_start = content.find('{')
        json_end = content.rfind('}') + 1
        
        if json_start == -1 or json_end == 0:
            raise ValueError("Could not find JSON in Dart file")
        
        json_str = content[json_start:json_end]
        return json.loads(json_str)
    
    def _extract_app_id(self) -> str:
        """
        Extract Amplify App ID from bucket name
        Pattern: amplify-{APP_ID}-...
        Example: amplify-dqix59wru3ml7-mai-... → dqix59wru3ml7
        """
        bucket_name = self.config.get('storage', {}).get('bucket_name', '')
        match = re.search(r'amplify-([a-z0-9]+)-', bucket_name)
        
        if match:
            return match.group(1)
        
        # Fallback: try from any bucket
        buckets = self.config.get('storage', {}).get('buckets', [])
        for bucket in buckets:
            bucket_name = bucket.get('bucket_name', '')
            match = re.search(r'amplify-([a-z0-9]+)-', bucket_name)
            if match:
                return match.group(1)
        
        return 'unknown'
    
    def get_region(self) -> str:
        """Get AWS region"""
        return (
            self.config.get('data', {}).get('aws_region') or 
            self.config.get('auth', {}).get('aws_region') or 
            self.config.get('storage', {}).get('aws_region') or
            'us-east-1'
        )
    
    def get_all_models(self) -> Dict[str, Dict]:
        """
        Get all DynamoDB models
        Returns: {
            'RemRefDataEvent': {...model_info...},
            'RemUserDataEvent': {...model_info...},
            'RemAdminDataEvent': {...model_info...}
        }
        """
        models = {}
        model_introspection = self.config.get('data', {}).get('model_introspection', {})
        raw_models = model_introspection.get('models', {})
        
        for model_name, model_data in raw_models.items():
            pk_info = model_data.get('primaryKeyInfo', {})
            
            models[model_name] = {
                'table_name': f"{model_name}-{self.app_id}-NONE",
                'primary_key': pk_info.get('primaryKeyFieldName', 'id'),
                'sort_keys': pk_info.get('sortKeyFieldNames', []),
                'plural_name': model_data.get('pluralName'),
                'fields': list(model_data.get('fields', {}).keys()),
                'has_custom_pk': pk_info.get('isCustomPrimaryKey', False)
            }
        
        return models
    
    def get_all_buckets(self) -> Dict[str, Dict]:
        """
        Get all S3 buckets with their aliases
        Returns: {
            'remRefDataEvents': {
                'bucket_name': 'amplify-...',
                'region': 'us-east-1',
                'alias': 'remRefDataEvents'
            },
            ...
        }
        """
        storage = self.config.get('storage', {})
        region = storage.get('aws_region', 'us-east-1')
        
        buckets = {}
        for bucket in storage.get('buckets', []):
            alias = bucket.get('name')
            buckets[alias] = {
                'bucket_name': bucket.get('bucket_name'),
                'region': bucket.get('aws_region', region),
                'alias': alias
            }
        
        return buckets
    
    def get_model_info(self, model_name: str) -> Optional[Dict]:
        """Get specific model information"""
        models = self.get_all_models()
        return models.get(model_name)
    
    def get_bucket_info(self, bucket_alias: str) -> Optional[Dict]:
        """Get specific bucket information"""
        buckets = self.get_all_buckets()
        return buckets.get(bucket_alias)
    
    def get_appsync_info(self) -> Dict:
        """Get AppSync API information"""
        data = self.config.get('data', {})
        return {
            'url': data.get('url'),
            'region': data.get('aws_region'),
            'api_key': data.get('api_key'),
            'default_auth': data.get('default_authorization_type'),
            'auth_types': data.get('authorization_types', [])
        }
    
    def get_cognito_info(self) -> Dict:
        """Get Cognito authentication information"""
        auth = self.config.get('auth', {})
        return {
            'user_pool_id': auth.get('user_pool_id'),
            'user_pool_client_id': auth.get('user_pool_client_id'),
            'identity_pool_id': auth.get('identity_pool_id'),
            'region': auth.get('aws_region'),
            'mfa_enabled': auth.get('mfa_configuration') != 'NONE'
        }
    
    def print_summary(self):
        """Print comprehensive configuration summary"""
        print("="*80)
        print("AMPLIFY CONFIGURATION (AUTO-EXTRACTED)")
        print("="*80)
        
        print(f"\n📱 APP INFO:")
        print(f"  App ID: {self.app_id}")
        print(f"  Region: {self.get_region()}")
        
        print(f"\n🗄️  DYNAMODB MODELS:")
        models = self.get_all_models()
        for model_name, info in models.items():
            print(f"\n  ✓ {model_name}")
            print(f"    Table: {info['table_name']}")
            print(f"    Primary Key: {info['primary_key']}")
            if info['sort_keys']:
                print(f"    Sort Keys: {', '.join(info['sort_keys'])}")
            print(f"    Fields: {len(info['fields'])}")
        
        print(f"\n📦 S3 BUCKETS:")
        buckets = self.get_all_buckets()
        for alias, info in buckets.items():
            print(f"\n  ✓ {alias}")
            print(f"    Bucket: {info['bucket_name']}")
            print(f"    Region: {info['region']}")
        
        print(f"\n🔌 APPSYNC API:")
        appsync = self.get_appsync_info()
        print(f"  URL: {appsync['url']}")
        print(f"  Region: {appsync['region']}")
        print(f"  Default Auth: {appsync['default_auth']}")
        
        print("="*80)


class ImprovedPipelineConfig:
    """
    Improved pipeline config that auto-loads from amplify_outputs.dart
    """
    
    def __init__(self, amplify_dart_path: str, pipeline_config_path: str = "pipeline_config.json"):
        self.amplify = AmplifyConfigAutoLoader(amplify_dart_path)
        self.pipeline_config = self._load_pipeline_config(pipeline_config_path)
        self._merge_configs()
    
    def _load_pipeline_config(self, path: str) -> Dict:
        """Load pipeline-specific config (non-Amplify settings)"""
        if Path(path).exists():
            with open(path, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {}
    
    def _merge_configs(self):
        """Merge Amplify auto-extracted config with pipeline config"""
        # Auto-populate amplify section
        self.config = self.pipeline_config.copy()
        
        # Remove redundant manual amplify config if exists
        if 'amplify' in self.config:
            print("⚠️  Warning: 'amplify' section in pipeline_config.json is redundant")
            print("   All values are now auto-extracted from amplify_outputs.dart")
        
        # Create dynamic amplify config
        self.config['amplify'] = {
            'app_id': self.amplify.app_id,
            'region': self.amplify.get_region(),
            'models': self.amplify.get_all_models(),
            'buckets': self.amplify.get_all_buckets(),
            'appsync': self.amplify.get_appsync_info(),
            'cognito': self.amplify.get_cognito_info()
        }
    
    def get_model_config(self, model_name: str = 'RemRefDataEvent') -> Dict:
        """Get configuration for a specific model"""
        model_info = self.amplify.get_model_info(model_name)
        
        if not model_info:
            raise ValueError(f"Model '{model_name}' not found in amplify config")
        
        return {
            'model_name': model_name,
            'table_name': model_info['table_name'],
            'region': self.amplify.get_region(),
            'primary_key': model_info['primary_key'],
            'sort_keys': model_info['sort_keys']
        }
    
    def get_bucket_config(self, bucket_alias: str = 'remRefDataEvents') -> Dict:
        """Get configuration for a specific S3 bucket"""
        bucket_info = self.amplify.get_bucket_info(bucket_alias)
        
        if not bucket_info:
            raise ValueError(f"Bucket '{bucket_alias}' not found in amplify config")
        
        return bucket_info
    
    def get_for_generator(self, model_name: str = 'RemRefDataEvent', 
                         bucket_alias: str = 'remRefDataEvents') -> Dict:
        """
        Get configuration formatted for enhanced_trivia_generator.py
        Returns exactly what the generator needs
        """
        return {
            'amplify_config_path': self.pipeline_config['paths']['amplify_config'],
            'model': self.get_model_config(model_name),
            'bucket': self.get_bucket_config(bucket_alias),
            'region': self.amplify.get_region(),
            'app_id': self.amplify.app_id
        }
    
    def list_available_models(self) -> list:
        """List all available DynamoDB models"""
        return list(self.amplify.get_all_models().keys())
    
    def list_available_buckets(self) -> list:
        """List all available S3 bucket aliases"""
        return list(self.amplify.get_all_buckets().keys())
    
    def save_extracted_config(self, output_path: str = "amplify_extracted.json"):
        """Save extracted config for inspection"""
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(self.config['amplify'], f, indent=2)
        print(f"✅ Extracted config saved to: {output_path}")


# Example Usage
def main():
    """Demonstrate improved config loading"""
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python improved_config_loader.py <amplify_outputs.dart>")
        print("\nExample:")
        print("  python improved_config_loader.py /path/to/amplify_outputs.dart")
        sys.exit(1)
    
    amplify_dart = sys.argv[1]
    
    print("🚀 IMPROVED CONFIGURATION LOADER")
    print("="*80)
    
    # Load configuration
    print("\n1️⃣  Loading amplify_outputs.dart...")
    config = ImprovedPipelineConfig(amplify_dart)
    
    # Display what was found
    print("\n2️⃣  Auto-extracted configuration:")
    config.amplify.print_summary()
    
    # Show available resources
    print("\n3️⃣  Available Resources:")
    print(f"\n  📊 Models:")
    for model in config.list_available_models():
        print(f"    • {model}")
    
    print(f"\n  🪣 Buckets:")
    for bucket in config.list_available_buckets():
        print(f"    • {bucket}")
    
    # Get config for specific use case
    print("\n4️⃣  Configuration for Generator:")
    print("\n  For RemRefDataEvent:")
    ref_config = config.get_model_config('RemRefDataEvent')
    print(f"    Table: {ref_config['table_name']}")
    print(f"    Region: {ref_config['region']}")
    print(f"    PK: {ref_config['primary_key']}")
    print(f"    SK: {', '.join(ref_config['sort_keys'])}")
    
    print("\n  For remRefDataEvents bucket:")
    bucket_config = config.get_bucket_config('remRefDataEvents')
    print(f"    Bucket: {bucket_config['bucket_name']}")
    print(f"    Region: {bucket_config['region']}")
    
    # Save for inspection
    print("\n5️⃣  Saving extracted config...")
    config.save_extracted_config()
    
    print("\n✅ Configuration loading complete!")
    print("="*80)


if __name__ == "__main__":
    main()
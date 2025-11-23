import json
import re
import os
from pathlib import Path
from typing import Dict, Any, Optional

class ImprovedPipelineConfig:
    """
    Parses amplify_outputs.dart and extracts configuration for the pipeline.
    """
    def __init__(self, config_path: str):
        self.config_path = Path(config_path)
        self.config = self._load_config()

    def _load_config(self) -> Dict[str, Any]:
        if not self.config_path.exists():
            raise FileNotFoundError(f"Config file not found: {self.config_path}")

        # Handle JSON files directly
        if self.config_path.suffix.lower() == '.json':
            with open(self.config_path, 'r', encoding='utf-8') as f:
                raw_config = json.load(f)
            return self._normalize_config(raw_config)

        # Handle Dart files
        with open(self.config_path, 'r', encoding='utf-8') as f:
            content = f.read()

        # Basic parsing of Dart map to JSON-like structure
        # This is a simplified parser assuming standard Amplify output format
        
        # Extract the Map content
        match = re.search(r'const amplifyConfig = (\{[\s\S]*?\});', content)
        if not match:
             # Try finding just the JSON-like part if variable name differs
            match = re.search(r'(\{[\s\S]*\})', content)
            
        if not match:
            raise ValueError("Could not find config map in dart file")

        dart_map = match.group(1)
        
        # Convert Dart syntax to JSON
        # 1. Quote keys
        json_str = re.sub(r'(\w+):', r'"\1":', dart_map)
        # 2. Quote string values (if not already quoted) - simplified
        # This might need more robust regex for complex strings, but works for typical config
        # Actually, Amplify dart usually has quoted strings already.
        # We need to handle single quotes to double quotes
        json_str = json_str.replace("'", '"')
        # 3. Remove trailing commas
        json_str = re.sub(r',\s*\}', '}', json_str)
        json_str = re.sub(r',\s*\]', ']', json_str)

        try:
            raw_config = json.loads(json_str)
        except json.JSONDecodeError as e:
            print(f"Warning: JSON parse failed, attempting manual extraction. Error: {e}")
            # Fallback or more complex parsing could go here
            # For now, return a structure based on regex extraction for key fields
            return self._manual_regex_extraction(content)

        return self._normalize_config(raw_config)

    def _manual_regex_extraction(self, content: str) -> Dict[str, Any]:
        """Fallback extraction using regex for specific known fields"""
        config = {"amplify": {"appsync": {}, "cognito": {}, "buckets": {}, "models": {}}}
        
        # Region
        region = re.search(r'region":\s*"([^"]+)"', content)
        if region:
            config["amplify"]["region"] = region.group(1)
            config["amplify"]["cognito"]["region"] = region.group(1)

        # AppSync
        url = re.search(r'url":\s*"([^"]+)"', content)
        if url: config["amplify"]["appsync"]["url"] = url.group(1)
        
        api_key = re.search(r'api_key":\s*"([^"]+)"', content)
        if api_key: config["amplify"]["appsync"]["api_key"] = api_key.group(1)
        
        auth_type = re.search(r'default_authorization_type":\s*"([^"]+)"', content)
        if auth_type: config["amplify"]["appsync"]["default_auth"] = auth_type.group(1)

        # Cognito
        user_pool = re.search(r'user_pool_id":\s*"([^"]+)"', content)
        if user_pool: config["amplify"]["cognito"]["user_pool_id"] = user_pool.group(1)
        
        app_client = re.search(r'app_client_id":\s*"([^"]+)"', content)
        if app_client: config["amplify"]["cognito"]["app_client_id"] = app_client.group(1)
        
        # App ID (often in comments or specific field)
        app_id = re.search(r'app_id":\s*"([^"]+)"', content)
        if app_id: config["amplify"]["app_id"] = app_id.group(1)
        else: config["amplify"]["app_id"] = "unknown_app_id"

        # Buckets (simplified)
        bucket = re.search(r'bucket_name":\s*"([^"]+)"', content)
        if bucket:
            config["amplify"]["buckets"]["default"] = {
                "bucket_name": bucket.group(1),
                "region": config["amplify"].get("region", "us-east-1")
            }

        return config

    def _normalize_config(self, raw_config: Dict) -> Dict[str, Any]:
        """Normalize the config structure to what our tools expect"""
        # This depends on the exact structure of amplify_outputs.dart
        # Assuming a structure similar to what we see in typical Gen 2 outputs
        
        normalized = {"amplify": {}}
        
        # Extract core fields
        version = raw_config.get("version", "1")
        normalized["amplify"]["version"] = version
        
        # Auth
        auth = raw_config.get("auth", {})
        normalized["amplify"]["cognito"] = {
            "user_pool_id": auth.get("user_pool_id"),
            "app_client_id": auth.get("user_pool_client_id"),
            "region": auth.get("aws_region")
        }
        
        # Data
        data = raw_config.get("data", {})
        normalized["amplify"]["appsync"] = {
            "url": data.get("url"),
            "api_key": data.get("api_key"),
            "default_auth": data.get("default_authorization_type")
        }
        normalized["amplify"]["region"] = data.get("aws_region")
        
        # Storage
        storage = raw_config.get("storage", {})
        normalized["amplify"]["buckets"] = {}
        if "bucket_name" in storage:
             normalized["amplify"]["buckets"]["default"] = {
                "bucket_name": storage["bucket_name"],
                "region": storage.get("aws_region")
            }
        
        # Models (DynamoDB tables) - often not in dart config directly but we might infer or it might be there
        # For now, we'll leave models empty or try to find them if they exist in a specific format
        normalized["amplify"]["models"] = {}
        
        # App ID might not be in the config map, use placeholder if missing
        normalized["amplify"]["app_id"] = raw_config.get("app_id", "unknown")

        return normalized

    def save_extracted_config(self, output_path: str):
        """Saves the parsed config to a JSON file"""
        out_file = Path(output_path)
        out_file.parent.mkdir(parents=True, exist_ok=True)
        with open(out_file, 'w', encoding='utf-8') as f:
            json.dump(self.config, f, indent=2)
        print(f"✅ Config extracted to {output_path}")

if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Usage: python improved_config.py <path_to_amplify_outputs.dart>")
        sys.exit(1)
    
    config_path = sys.argv[1]
    try:
        loader = ImprovedPipelineConfig(config_path)
        # Save to default output location
        # Save to default output location relative to this script
        # This ensures it works regardless of where the script is called from
        output_path = Path(__file__).parent.parent / "output/amplify_extracted.json"
        loader.save_extracted_config(str(output_path))
    except Exception as e:
        print(f"❌ Error: {e}")
        sys.exit(1)

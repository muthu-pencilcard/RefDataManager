#!/bin/bash
# Wrapper script for config extraction

CONFIG_FILE="$1"

# If no argument provided, try default locations
if [ -z "$CONFIG_FILE" ]; then
    if [ -f "config/amplify_outputs.dart" ]; then
        CONFIG_FILE="config/amplify_outputs.dart"
    elif [ -f "config/amplify_outputs.json" ]; then
        CONFIG_FILE="config/amplify_outputs.json"
    else
        echo "❌ No config file found (checked config/amplify_outputs.dart and .json)"
        echo "Usage: ./scripts/extract-config.sh <path-to-config-file>"
        exit 1
    fi
fi

if [ ! -f "$CONFIG_FILE" ]; then
    echo "❌ Config file not found: $CONFIG_FILE"
    exit 1
fi

echo "🔧 Extracting configuration from $CONFIG_FILE..."
python3 tools/improved_config.py "$CONFIG_FILE"

if [ $? -eq 0 ]; then
    echo "✅ Configuration extracted successfully"
    
    # Create simplified .env file for GitHub Actions
    if [ -f "output/amplify_extracted.json" ]; then
        echo ""
        echo "📝 Generating amplify_config.env..."
        
        python3 << 'EOF'
import json
try:
    with open('output/amplify_extracted.json', 'r') as f:
        config = json.load(f)

    with open('config/amplify_config.env', 'w') as f:
        amplify = config.get('amplify', {})
        f.write(f"AWS_REGION={amplify.get('region', '')}\n")
        f.write(f"API_ID={amplify.get('app_id', '')}\n")
        
        appsync = amplify.get('appsync', {})
        f.write(f"APPSYNC_URL={appsync.get('url', '')}\n")
        
        buckets = amplify.get('buckets', {})
        if buckets:
            # Get first bucket
            first_bucket = list(buckets.values())[0]
            f.write(f"S3_BUCKET={first_bucket.get('bucket_name', '')}\n")
        
        models = amplify.get('models', {})
        if models:
            first_model = list(models.keys())[0]
            table_name = models[first_model].get('table_name', '')
            f.write(f"DYNAMODB_TABLE={table_name}\n")

    print("✅ Created config/amplify_config.env")
except Exception as e:
    print(f"❌ Error generating env file: {e}")
    exit(1)
EOF
    fi
else
    echo "❌ Configuration extraction failed"
    exit 1
fi

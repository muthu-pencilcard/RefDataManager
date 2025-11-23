const amplifyConfig = {
  "version": "1",
  "region": "us-east-1",
  "auth": {
    "user_pool_id": "us-east-1_XXXXX",
    "user_pool_client_id": "client_id_xxxxx",
    "aws_region": "us-east-1"
  },
  "data": {
    "url": "https://example.appsync-api.us-east-1.amazonaws.com/graphql",
    "api_key": "da2-xxxxxxxxxxxxxxxxxxxxxxxxxx",
    "default_authorization_type": "API_KEY",
    "aws_region": "us-east-1"
  },
  "storage": {
    "bucket_name": "ref-data-bucket-dev",
    "aws_region": "us-east-1"
  },
  "app_id": "d1234567890"
};

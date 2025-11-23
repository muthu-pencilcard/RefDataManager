const amplifyConfig = r'''{
  "auth": {
    "user_pool_id": "us-east-1_BILprJxT3",
    "aws_region": "us-east-1",
    "user_pool_client_id": "1vaavnsniuorg93h4vos6uje4p",
    "identity_pool_id": "us-east-1:85d81d04-e848-494a-a6e9-5e23523f081e",
    "mfa_methods": [],
    "standard_required_attributes": [
      "email"
    ],
    "username_attributes": [
      "email"
    ],
    "user_verification_types": [
      "email"
    ],
    "groups": [],
    "mfa_configuration": "NONE",
    "password_policy": {
      "min_length": 8,
      "require_lowercase": true,
      "require_numbers": true,
      "require_symbols": true,
      "require_uppercase": true
    },
    "oauth": {
      "identity_providers": [],
      "redirect_sign_in_uri": [
        "triviacard://race/"
      ],
      "redirect_sign_out_uri": [
        "triviacard://signout/"
      ],
      "response_type": "code",
      "scopes": [
        "phone",
        "email",
        "openid",
        "profile",
        "aws.cognito.signin.user.admin"
      ],
      "domain": "99f9c4c6e9d1713bdca5.auth.us-east-1.amazoncognito.com"
    },
    "unauthenticated_identities_enabled": true
  },
  "data": {
    "url": "https://vjgbucyqzngxlhhvn5wmp3fsua.appsync-api.us-east-1.amazonaws.com/graphql",
    "aws_region": "us-east-1",
    "api_key": "da2-733mr4bcbrhjpbqj4uusomai4a",
    "default_authorization_type": "AMAZON_COGNITO_USER_POOLS",
    "authorization_types": [
      "API_KEY",
      "AWS_IAM"
    ],
    "model_introspection": {
      "version": 1,
      "models": {
        "RemUserDataEvent": {
          "name": "RemUserDataEvent",
          "fields": {
            "pK": {
              "name": "pK",
              "isArray": false,
              "type": "ID",
              "isRequired": true,
              "attributes": []
            },
            "sK": {
              "name": "sK",
              "isArray": false,
              "type": "String",
              "isRequired": true,
              "attributes": []
            },
            "eventType": {
              "name": "eventType",
              "isArray": false,
              "type": "String",
              "isRequired": false,
              "attributes": []
            },
            "status": {
              "name": "status",
              "isArray": false,
              "type": "String",
              "isRequired": false,
              "attributes": []
            },
            "primaryCat": {
              "name": "primaryCat",
              "isArray": false,
              "type": "String",
              "isRequired": false,
              "attributes": []
            },
            "subCategory": {
              "name": "subCategory",
              "isArray": false,
              "type": "String",
              "isRequired": false,
              "attributes": []
            },
            "path": {
              "name": "path",
              "isArray": false,
              "type": "String",
              "isRequired": false,
              "attributes": []
            },
            "desc": {
              "name": "desc",
              "isArray": false,
              "type": "AWSJSON",
              "isRequired": false,
              "attributes": []
            },
            "createdAt": {
              "name": "createdAt",
              "isArray": false,
              "type": "AWSDateTime",
              "isRequired": false,
              "attributes": []
            },
            "updatedAt": {
              "name": "updatedAt",
              "isArray": false,
              "type": "AWSDateTime",
              "isRequired": false,
              "attributes": []
            }
          },
          "syncable": true,
          "pluralName": "RemUserDataEvents",
          "attributes": [
            {
              "type": "model",
              "properties": {}
            },
            {
              "type": "key",
              "properties": {
                "fields": [
                  "pK",
                  "sK"
                ]
              }
            },
            {
              "type": "key",
              "properties": {
                "name": "EventTypeUpdatedAtIndex",
                "queryField": "listRemUserDataEventByEventTypeAndUpdatedAt",
                "fields": [
                  "eventType",
                  "updatedAt"
                ]
              }
            },
            {
              "type": "auth",
              "properties": {
                "rules": [
                  {
                    "provider": "userPools",
                    "ownerField": "owner",
                    "allow": "owner",
                    "operations": [
                      "create",
                      "read",
                      "update",
                      "delete"
                    ],
                    "identityClaim": "cognito:username"
                  }
                ]
              }
            }
          ],
          "primaryKeyInfo": {
            "isCustomPrimaryKey": true,
            "primaryKeyFieldName": "pK",
            "sortKeyFieldNames": [
              "sK"
            ]
          }
        },
        "RemRefDataEvent": {
          "name": "RemRefDataEvent",
          "fields": {
            "pK": {
              "name": "pK",
              "isArray": false,
              "type": "ID",
              "isRequired": true,
              "attributes": []
            },
            "sK": {
              "name": "sK",
              "isArray": false,
              "type": "String",
              "isRequired": true,
              "attributes": []
            },
            "eventType": {
              "name": "eventType",
              "isArray": false,
              "type": "String",
              "isRequired": false,
              "attributes": []
            },
            "status": {
              "name": "status",
              "isArray": false,
              "type": "String",
              "isRequired": false,
              "attributes": []
            },
            "primaryCat": {
              "name": "primaryCat",
              "isArray": false,
              "type": "String",
              "isRequired": false,
              "attributes": []
            },
            "subCategory": {
              "name": "subCategory",
              "isArray": false,
              "type": "String",
              "isRequired": false,
              "attributes": []
            },
            "path": {
              "name": "path",
              "isArray": false,
              "type": "String",
              "isRequired": false,
              "attributes": []
            },
            "desc": {
              "name": "desc",
              "isArray": false,
              "type": "AWSJSON",
              "isRequired": false,
              "attributes": []
            },
            "createdAt": {
              "name": "createdAt",
              "isArray": false,
              "type": "AWSDateTime",
              "isRequired": false,
              "attributes": []
            },
            "updatedAt": {
              "name": "updatedAt",
              "isArray": false,
              "type": "AWSDateTime",
              "isRequired": false,
              "attributes": []
            }
          },
          "syncable": true,
          "pluralName": "RemRefDataEvents",
          "attributes": [
            {
              "type": "model",
              "properties": {}
            },
            {
              "type": "key",
              "properties": {
                "fields": [
                  "pK",
                  "sK"
                ]
              }
            },
            {
              "type": "key",
              "properties": {
                "name": "EventTypeUpdatedAtIndex",
                "queryField": "listRemRefDataEventByEventTypeAndUpdatedAt",
                "fields": [
                  "eventType",
                  "updatedAt"
                ]
              }
            },
            {
              "type": "auth",
              "properties": {
                "rules": [
                  {
                    "allow": "public",
                    "provider": "apiKey",
                    "operations": [
                      "read"
                    ]
                  },
                  {
                    "allow": "private",
                    "operations": [
                      "create",
                      "update",
                      "delete",
                      "read"
                    ]
                  }
                ]
              }
            }
          ],
          "primaryKeyInfo": {
            "isCustomPrimaryKey": true,
            "primaryKeyFieldName": "pK",
            "sortKeyFieldNames": [
              "sK"
            ]
          }
        },
        "RemAdminDataEvent": {
          "name": "RemAdminDataEvent",
          "fields": {
            "pK": {
              "name": "pK",
              "isArray": false,
              "type": "ID",
              "isRequired": true,
              "attributes": []
            },
            "sK": {
              "name": "sK",
              "isArray": false,
              "type": "String",
              "isRequired": true,
              "attributes": []
            },
            "eventType": {
              "name": "eventType",
              "isArray": false,
              "type": "String",
              "isRequired": false,
              "attributes": []
            },
            "status": {
              "name": "status",
              "isArray": false,
              "type": "String",
              "isRequired": false,
              "attributes": []
            },
            "primaryCat": {
              "name": "primaryCat",
              "isArray": false,
              "type": "String",
              "isRequired": false,
              "attributes": []
            },
            "subCategory": {
              "name": "subCategory",
              "isArray": false,
              "type": "String",
              "isRequired": false,
              "attributes": []
            },
            "path": {
              "name": "path",
              "isArray": false,
              "type": "String",
              "isRequired": false,
              "attributes": []
            },
            "desc": {
              "name": "desc",
              "isArray": false,
              "type": "AWSJSON",
              "isRequired": false,
              "attributes": []
            },
            "createdAt": {
              "name": "createdAt",
              "isArray": false,
              "type": "AWSDateTime",
              "isRequired": false,
              "attributes": []
            },
            "updatedAt": {
              "name": "updatedAt",
              "isArray": false,
              "type": "AWSDateTime",
              "isRequired": false,
              "attributes": []
            }
          },
          "syncable": true,
          "pluralName": "RemAdminDataEvents",
          "attributes": [
            {
              "type": "model",
              "properties": {}
            },
            {
              "type": "key",
              "properties": {
                "fields": [
                  "pK",
                  "sK"
                ]
              }
            },
            {
              "type": "key",
              "properties": {
                "name": "EventTypeUpdatedAtIndex",
                "queryField": "listRemAdminDataEventByEventTypeAndUpdatedAt",
                "fields": [
                  "eventType",
                  "updatedAt"
                ]
              }
            },
            {
              "type": "auth",
              "properties": {
                "rules": [
                  {
                    "provider": "userPools",
                    "ownerField": "owner",
                    "allow": "owner",
                    "identityClaim": "cognito:username",
                    "operations": [
                      "create",
                      "update",
                      "delete",
                      "read"
                    ]
                  },
                  {
                    "allow": "private",
                    "operations": [
                      "read"
                    ]
                  }
                ]
              }
            }
          ],
          "primaryKeyInfo": {
            "isCustomPrimaryKey": true,
            "primaryKeyFieldName": "pK",
            "sortKeyFieldNames": [
              "sK"
            ]
          }
        }
      },
      "enums": {},
      "nonModels": {},
      "queries": {
        "generateTrivia": {
          "name": "generateTrivia",
          "isArray": false,
          "type": "AWSJSON",
          "isRequired": false,
          "arguments": {
            "questionData": {
              "name": "questionData",
              "isArray": false,
              "type": "AWSJSON",
              "isRequired": true
            }
          }
        }
      }
    }
  },
  "storage": {
    "aws_region": "us-east-1",
    "bucket_name": "amplify-d3hnagfrktf20r-ma-remrefdataeventsbucket44-uquo6lee7eus",
    "buckets": [
      {
        "name": "remRefDataEvents",
        "bucket_name": "amplify-d3hnagfrktf20r-ma-remrefdataeventsbucket44-uquo6lee7eus",
        "aws_region": "us-east-1",
        "paths": {
          "public/*": {
            "authenticated": [
              "get",
              "list"
            ]
          }
        }
      },
      {
        "name": "remUserDataEvents",
        "bucket_name": "amplify-d3hnagfrktf20r-ma-remuserdataeventsbucketf-b6tqy7p0gyim",
        "aws_region": "us-east-1",
        "paths": {
          "user-data/${cognito-identity.amazonaws.com:sub}/*": {
            "entityidentity": [
              "get",
              "list",
              "write",
              "delete"
            ]
          },
          "users/${cognito-identity.amazonaws.com:sub}/*": {
            "entityidentity": [
              "get",
              "list",
              "write",
              "delete"
            ]
          },
          "public/*": {
            "authenticated": [
              "get",
              "list"
            ]
          },
          "race-data/*": {
            "entityidentity": [
              "get",
              "list",
              "write"
            ]
          }
        }
      },
      {
        "name": "remAdminDataEvents",
        "bucket_name": "amplify-d3hnagfrktf20r-ma-remadmindataeventsbucket-5ewd40euwct8",
        "aws_region": "us-east-1",
        "paths": {
          "user-data/${cognito-identity.amazonaws.com:sub}/*": {
            "entityidentity": [
              "get",
              "list"
            ]
          },
          "users/${cognito-identity.amazonaws.com:sub}/*": {
            "entityidentity": [
              "get",
              "list"
            ]
          },
          "public/*": {
            "authenticated": [
              "get",
              "list"
            ]
          },
          "race-data/*": {
            "entityidentity": [
              "get",
              "list",
              "write"
            ]
          }
        }
      }
    ]
  },
  "version": "1.4"
}''';
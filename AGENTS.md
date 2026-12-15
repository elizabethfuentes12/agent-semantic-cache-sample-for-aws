# AGENTS.md

Sample: semantic cache for Strands agents on Amazon Bedrock AgentCore Runtime, in two independent tracks:
`cache-valkey/` (ElastiCache Valkey, VPC) and `cache-dynamodb/` (one DynamoDB table with a vector index, no VPC).

## Layout (each track)
- `01-cache-layers-*`: CDK stack with the cache backend, Lambdas, and the SSM parameters stack 02 reads.
- `02-production-agent`: CDK stack with two AgentCore runtimes (`agent_files/` has the agent code).
- `03-production-website`: web UI. `local/`, `notebooks/`: local demos.

## DynamoDB track
- Stack 01 (`DynamoCacheStack`) is self-contained. It writes `/dynamodb-cache/{table-name,vector-index-name,entry-type-gsi-name,cache-inventory-function-name,agent-model-id,embedding-model-id,duffel-secret-arn}` and creates the secret `dynamodb-cache/duffel-api-key` (value `REPLACE_ME`; set the real key with `aws secretsmanager put-secret-value`, never in code).
- Stack 02 (`DynamoProductionAgentStack`) `app.py` uses deploy-time SSM dynamic references, so `cdk synth` needs no AWS credentials. Deploy 01 before 02 (CloudFormation resolves the references when the change set is created). The secret grant is name-based (`...:secret:dynamodb-cache/duffel-api-key-??????`).
- Tests: `cd 01-cache-layers-dynamodb && python -m pytest`; `cd 02-production-agent && python -m pytest tests` (bare `pytest` also collects vendored `deployment_package/` tests).
- Deploy 01: install the ARM64 boto3 layer first (see its README). Deploy 02: `bash create_deployment_package.sh` (needs `uv`), then `cdk deploy`. No Docker.
- Env: `AWS_PROFILE` (set in the shell), region `us-east-1` by default. Never commit account IDs or keys.
- `02-production-agent/get_param.py` is unused.

## Notes
- Verified (2026-07, PR #2 review): synth without credentials, tests, deploy of 01 and 02, agent invoke, destroy and redeploy of 01 (fixed secret name is reusable).

# AGENTS.md

Sample: semantic caching of LLM agent reasoning for Strands agents on Amazon Bedrock AgentCore Runtime, in two independent tracks:
`cache-valkey/` (ElastiCache Valkey, VPC) and `cache-dynamodb/` (one DynamoDB table with a vector index, no VPC).

## Layout (each track)
- `01-cache-layers-*`: CDK stack with the cache backend, Lambdas and layers, and the SSM parameters stack 02 reads.
- `02-production-agent`: CDK stack with two AgentCore runtimes, deployed from a zip (`agent_files/` + `create_deployment_package.sh`). Runtime is `PYTHON_3_13` (`agentcore/agentcore_deployment.py`).
- `03-production-website`: demo website and backend. `local/`, `notebooks/`: local demos.

## Commands
- Package the agent (ARM64, no Docker): `bash create_deployment_package.sh` in `02-production-agent` (needs `uv`).
- Tests (dynamodb): `cd 01-cache-layers-dynamodb && python -m pytest`; in `02-production-agent`: `uv venv --python 3.13 .venv && uv pip install -r requirements.txt -r requirements-dev.txt && python -m pytest tests` (bare `pytest` also collects vendored `deployment_package/` tests).
- Tests (dynamodb website): in `03-production-website/backend` and `03-production-website/frontend`: `uv pip install -r requirements.txt -r requirements-dev.txt && python -m pytest tests/unit` (run from that folder).
- Synth/deploy: `cdk synth` / `cdk deploy`. Deploy 01 before 02. Valkey 02 fails to synth without the SSM parameters of its stack 01.
- Deploy 01 (dynamodb): install the ARM64 boto3 layer first (see its README).

## DynamoDB track
- Stack 01 (`DynamoCacheStack`) is self-contained. It writes `/dynamodb-cache/{table-name,vector-index-name,entry-type-gsi-name,cache-inventory-function-name,agent-model-id,embedding-model-id,duffel-secret-arn}` and creates the secret `dynamodb-cache/duffel-api-key` (value `REPLACE_ME`; set the real key with `aws secretsmanager put-secret-value`, never in code).
- Stack 02 (`DynamoProductionAgentStack`) `app.py` uses deploy-time SSM dynamic references, so `cdk synth` needs no AWS credentials. The secret grant is name-based (`...:secret:dynamodb-cache/duffel-api-key-??????`).
- `02-production-agent/get_param.py` is unused.

## Conventions
- Python 3.13 for Lambda layers, AgentCore runtimes and the zip build. The `--python-version` in the scripts must match the `runtime` value.
- Agent, layer and notebook dependencies are pinned (`==`); bump them together. `valkey` 6.2.0 and `matplotlib` 3.11.2 need Python >= 3.11 (local notebooks).
- Claude models: `global.anthropic.claude-haiku-4-5-20251001-v1:0` (backend, title generation); `global.anthropic.claude-sonnet-4-6` (DynamoDB local notebook).
- Env: `AWS_PROFILE` (set in the shell), region `us-east-1` by default. No Docker. Never commit account IDs, keys or profile names.

## Recent changes
- AgentCore runtimes moved from `PYTHON_3_11` to `PYTHON_3_13`; dependencies pinned; Claude 3.5 Haiku replaced by Haiku 4.5 in notebooks.
- DynamoDB vector table is a native `CfnTable` (aws-cdk-lib 2.279.0); the custom-resource `table_creator` is gone.
- Website: Events API uses Cognito and IAM only (no AppSync API key); Lambdas publish with SigV4; media bucket removed; site bucket enforces TLS; the dashboard is built with `dashboard/build.sh` before `cdk deploy` (no Docker).
- DynamoDB track no longer depends on the Valkey track: SSM parameters and the Duffel secret are created by stack 01; stack 02 synthesizes without credentials. Verified with a real deploy, invoke, destroy and redeploy of 01.

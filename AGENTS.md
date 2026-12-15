# agent-semantic-cache-sample-for-aws

Sample code for semantic caching of LLM agent reasoning on AWS. Two tracks: `cache-dynamodb/` (DynamoDB vector search, no VPC) and `cache-valkey/` (ElastiCache Valkey, VPC).

## Structure
- `cache-*/01-cache-layers-*`: CDK stack with the cache and Lambda layers.
- `cache-*/02-production-agent`: CDK stack that deploys the agent to AgentCore Runtime from a zip (`agent_files/` + `create_deployment_package.sh`). Runtime is `PYTHON_3_13` (`agentcore/agentcore_deployment.py`).
- `cache-*/03-production-website`: demo website and backend.
- `cache-*/notebooks`, `cache-*/local`: notebooks and local runs.

## Commands
- Package agent (ARM64, no Docker): `bash create_deployment_package.sh` in `02-production-agent` (needs `uv`).
- Tests (dynamodb 02): `uv venv --python 3.13 .venv && uv pip install -r requirements.txt -r requirements-dev.txt && pytest`.
- Synth/deploy: `cdk synth` / `cdk deploy`. Stack 02 reads SSM parameters written by stack 01 (valkey 02 fails to synth without them).

## Conventions
- Python 3.13 for Lambda layers, AgentCore runtimes and the zip build. The `--python-version` in the scripts must match the `runtime` value.
- Agent, layer and notebook dependencies are pinned (`==`); bump them together. `valkey` 6.2.0 and `matplotlib` 3.11.2 need Python >= 3.11 (local notebooks).
- Claude model for notebooks: `global.anthropic.claude-haiku-4-5-20251001-v1:0`.
- No Docker. No account IDs, keys or profile names in tracked files.

## Recent changes
- AgentCore runtimes moved from `PYTHON_3_11` to `PYTHON_3_13`; dependencies pinned; Claude 3.5 Haiku replaced by Haiku 4.5 in notebooks.

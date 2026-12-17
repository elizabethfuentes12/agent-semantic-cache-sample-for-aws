#!/usr/bin/env bash
set -euo pipefail

echo "==> Building dashboard..."
bash dashboard/generate_config.sh
bash dashboard/build.sh

echo "==> Deploying CDK stack..."
source .venv/bin/activate
cdk deploy SemanticCacheWebsiteStack --require-approval never

echo "==> Done!"

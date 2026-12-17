"""Synthesis tests for the DynamoDB cache-layers stack (stack 01).

Replaces the auto-generated `cdk init` template. Validates that the stack
synthesizes and exports the cross-stack SSM contract read by stack 02.
"""

from pathlib import Path

import aws_cdk as cdk
import aws_cdk.assertions as assertions
import pytest

from cache_layers_dynamodb.cache_layers_dynamodb_stack import CacheLayersDynamodbStack

SSM_CONTRACT = (
    "/dynamodb-cache/table-name",
    "/dynamodb-cache/vector-index-name",
    "/dynamodb-cache/entry-type-gsi-name",
    "/dynamodb-cache/cache-inventory-function-name",
    "/dynamodb-cache/agent-model-id",
    "/dynamodb-cache/embedding-model-id",
    "/dynamodb-cache/duffel-secret-arn",
)


@pytest.fixture(autouse=True)
def _layer_asset_dir():
    # The deps layer is built before deploy (gitignored); synth only needs the dir.
    (Path(__file__).parents[2] / "layers/deps/python").mkdir(parents=True, exist_ok=True)


def _template():
    app = cdk.App()
    stack = CacheLayersDynamodbStack(app, "TestDynamoCacheStack")
    return assertions.Template.from_stack(stack)


def test_stack_synthesizes():
    """The stack synthesizes without error."""
    assert _template() is not None


def test_exports_ssm_contract():
    """Stack 02 reads everything it needs from /dynamodb-cache/* only."""
    template = _template()
    for param_name in SSM_CONTRACT:
        template.has_resource_properties("AWS::SSM::Parameter", {"Name": param_name})
    template.resource_count_is("AWS::SSM::Parameter", len(SSM_CONTRACT))


def test_owns_duffel_secret():
    """The track creates its own Duffel secret, deleted with the stack."""
    template = _template()
    template.resource_count_is("AWS::SecretsManager::Secret", 1)
    template.has_resource("AWS::SecretsManager::Secret", {"DeletionPolicy": "Delete"})
    template.has_resource_properties("AWS::SecretsManager::Secret", {
        "Name": "dynamodb-cache/duffel-api-key",
        "SecretString": "REPLACE_ME",
    })


def test_creates_vector_table_natively():
    """The cache table is a native DynamoDB table with a vector index and TTL, deleted with the stack."""
    template = _template()
    template.resource_count_is("AWS::CloudFormation::CustomResource", 0)
    template.has_resource("AWS::DynamoDB::Table", {"DeletionPolicy": "Delete"})
    template.has_resource_properties("AWS::DynamoDB::Table", {
        "TableName": "agent-cache-dynamodb",
        "VectorIndexes": [assertions.Match.object_like({"IndexName": "embedding-index", "Dimensions": 1024})],
        "TimeToLiveSpecification": {"AttributeName": "ttl", "Enabled": True},
    })

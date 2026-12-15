"""Synthesis tests for the DynamoDB production-agent stack (stack 02).

Replaces the auto-generated `cdk init` template. Validates that the stack
synthesizes with deploy-time SSM references and provisions the production plus A1
AgentCore runtimes plus the SSM contract read by stack 03.
"""

import json

import aws_cdk as cdk
import aws_cdk.assertions as assertions

from production_agent_dynamodb.production_agent_dynamodb_stack import (
    ProductionAgentDynamoStack,
)

# Same deploy-time SSM references app.py passes to the stack.
_PARAMS = {
    name: cdk.CfnDynamicReference(
        cdk.CfnDynamicReferenceService.SSM, f"/dynamodb-cache/{name}"
    ).to_string()
    for name in ("table-name", "vector-index-name", "entry-type-gsi-name", "duffel-secret-arn")
}


def _template():
    app = cdk.App()
    stack = ProductionAgentDynamoStack(app, "TestDynamoProductionAgentStack", params=_PARAMS)
    return assertions.Template.from_stack(stack)


def test_stack_synthesizes():
    """The stack synthesizes without AWS credentials."""
    assert _template() is not None


def test_agent_runtimes():
    """Production + A1 (plan cache): two AgentCore runtimes."""
    _template().resource_count_is("AWS::BedrockAgentCore::Runtime", 2)


def test_exports_runtime_arn_ssm_contract():
    """Stack 03 reads the runtime ARNs from these SSM parameters."""
    template = _template()
    for param_name in (
        "/dynamodb-cache/agent-runtime-arn",
        "/dynamodb-cache/plan-cache-runtime-arn",
    ):
        template.has_resource_properties("AWS::SSM::Parameter", {"Name": param_name})


def test_role_reads_only_dynamodb_cache_contract():
    """The track is standalone: no /semantic-cache/* reads, secret ARN from SSM."""
    template = _template()
    policies = json.dumps(template.find_resources("AWS::IAM::Policy"))
    assert "semantic-cache" not in policies
    template.has_resource_properties("AWS::IAM::Policy", {
        "PolicyDocument": {"Statement": assertions.Match.array_with([{
            "Action": "secretsmanager:GetSecretValue",
            "Effect": "Allow",
            "Resource": "{{resolve:ssm:/dynamodb-cache/duffel-secret-arn}}",
        }])},
    })

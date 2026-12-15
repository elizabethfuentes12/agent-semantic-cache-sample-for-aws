import aws_cdk as cdk

from production_agent_dynamodb.production_agent_dynamodb_stack import ProductionAgentDynamoStack


def _param(name: str) -> str:
    """Deploy-time reference to an SSM param written by 01-cache-layers-dynamodb."""
    return cdk.CfnDynamicReference(
        cdk.CfnDynamicReferenceService.SSM, f"/dynamodb-cache/{name}"
    ).to_string()


params = {
    name: _param(name)
    for name in ("table-name", "vector-index-name", "entry-type-gsi-name", "duffel-secret-arn")
}

app = cdk.App()

ProductionAgentDynamoStack(
    app,
    "DynamoProductionAgentStack",
    params=params,
    description="DynamoDB-backed travel agent on AgentCore Runtime (no VPC required)",
)

app.synth()

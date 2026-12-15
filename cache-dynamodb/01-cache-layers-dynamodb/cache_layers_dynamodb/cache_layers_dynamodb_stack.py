"""DynamoDB cache infrastructure stack.

Stack name: DynamoCacheStack - does not conflict with SemanticCacheStack.
SSM prefix: /dynamodb-cache/  - does not conflict with /semantic-cache/

This stack provisions the single DynamoDB table used by all three agent caching
patterns (response cache, plan templates, tool result cache).  The table is
created via AwsCustomResource because CloudFormation does not support
VectorIndexes natively.

Downstream stack 02-production-agent reads table coordinates, model IDs and
the Duffel secret ARN from SSM, so this track needs no Valkey stack.
"""

import aws_cdk as cdk
from aws_cdk import (
    RemovalPolicy, SecretValue, Stack,
    aws_iam as iam, aws_logs as logs, aws_secretsmanager as sm, aws_ssm as ssm,
)
from constructs import Construct

from databases import Tables
from lambdas import Lambdas

AGENT_MODEL_ID = "us.amazon.nova-lite-v1:0"
EMBEDDING_MODEL_ID = "amazon.titan-embed-text-v2:0"
DUFFEL_SECRET_NAME = "dynamodb-cache/duffel-api-key"


class CacheLayersDynamodbStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        stk = Stack.of(self)
        account, region = stk.account, stk.region

        # ── Constructs ────────────────────────────────────────────────────────
        # Lambdas must be instantiated first so table_creator_fn can be passed
        # to Tables - the table creator Lambda carries the deps layer with
        # boto3 1.43.72 which supports VectorIndexes in CreateTable.
        fn = Lambdas(self, "Fn")
        tbl = Tables(self, "Tbl", table_creator_fn=fn.table_creator)

        # ── Wire: env vars ────────────────────────────────────────────────────
        fn.cache_inventory.add_environment("TABLE_NAME", tbl.table_name)
        fn.cache_inventory.add_environment("ENTRY_TYPE_GSI_NAME", tbl.entry_type_gsi_name)

        # ── Wire: IAM grants on the cache_inventory Lambda ────────────────────
        table_arn = f"arn:aws:dynamodb:{region}:{account}:table/{tbl.table_name}"
        fn.cache_inventory.add_to_role_policy(
            iam.PolicyStatement(
                actions=[
                    "dynamodb:Scan",
                    "dynamodb:Query",
                    "dynamodb:DeleteItem",
                    "dynamodb:BatchWriteItem",
                ],
                resources=[
                    table_arn,
                    f"{table_arn}/index/*",
                ],
            )
        )

        # Fixed name so stack 02's IAM grant survives a redeploy of this stack.
        # Placeholder only: set the key with put-secret-value (02-production-agent README).
        duffel = sm.Secret(
            self, "DuffelApiKey",
            secret_name=DUFFEL_SECRET_NAME,
            description="Duffel sandbox API key for the flight search tool",
            secret_string_value=SecretValue.unsafe_plain_text("REPLACE_ME"),
        )
        duffel.apply_removal_policy(RemovalPolicy.DESTROY)

        # ── SSM outputs - read by 02-production-agent ─────────────────────────
        ssm.StringParameter(
            self, "TableNameParam",
            parameter_name="/dynamodb-cache/table-name",
            string_value=tbl.table_name,
            description="DynamoDB agent cache table name",
        )
        ssm.StringParameter(
            self, "VectorIndexParam",
            parameter_name="/dynamodb-cache/vector-index-name",
            string_value=tbl.vector_index_name,
            description="DynamoDB vector index name for KNN cache lookups",
        )
        ssm.StringParameter(
            self, "EntryTypeGsiParam",
            parameter_name="/dynamodb-cache/entry-type-gsi-name",
            string_value=tbl.entry_type_gsi_name,
            description="DynamoDB GSI for querying items by cache pattern",
        )
        ssm.StringParameter(
            self, "CacheInventoryFnParam",
            parameter_name="/dynamodb-cache/cache-inventory-function-name",
            string_value=fn.cache_inventory.function_name,
            description="Lambda function name for cache stats/flush",
        )
        ssm.StringParameter(
            self, "AgentModelIdParam",
            parameter_name="/dynamodb-cache/agent-model-id",
            string_value=AGENT_MODEL_ID,
            description="Bedrock model ID for the agent",
        )
        ssm.StringParameter(
            self, "EmbeddingModelIdParam",
            parameter_name="/dynamodb-cache/embedding-model-id",
            string_value=EMBEDDING_MODEL_ID,
            description="Bedrock model ID for Titan embeddings",
        )
        ssm.StringParameter(
            self, "DuffelSecretArnParam",
            parameter_name="/dynamodb-cache/duffel-secret-arn",
            string_value=duffel.secret_arn,
            description="Secrets Manager ARN of the Duffel API key",
        )

        # ── CloudFormation outputs ─────────────────────────────────────────────
        cdk.CfnOutput(self, "TableName",
                      value=tbl.table_name,
                      description="DynamoDB agent cache table")
        cdk.CfnOutput(self, "VectorIndexName",
                      value=tbl.vector_index_name,
                      description="Vector index for KNN cache lookups")
        cdk.CfnOutput(self, "EntryTypeGsiName",
                      value=tbl.entry_type_gsi_name,
                      description="GSI for per-pattern queries")
        cdk.CfnOutput(self, "CacheInventoryFunctionName",
                      value=fn.cache_inventory.function_name,
                      description="Cache stats/flush Lambda")

        # ── Teardown ──────────────────────────────────────────────────────────
        # With @aws-cdk/aws-lambda:useCdkManagedLogGroup enabled (cdk.json), CDK
        # emits one AWS::Logs::LogGroup per Lambda and defaults it to RETAIN,
        # which leaves orphaned log groups behind after `cdk destroy`.  This is a
        # disposable sample, so the log groups go with the stack.
        for child in self.node.find_all():
            if isinstance(child, logs.CfnLogGroup):
                child.apply_removal_policy(RemovalPolicy.DESTROY)

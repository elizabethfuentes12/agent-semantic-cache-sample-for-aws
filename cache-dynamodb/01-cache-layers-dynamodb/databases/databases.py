"""DynamoDB agent cache table with native vector index.

CloudFormation supports VectorIndexes in AWS::DynamoDB::Table since aws-cdk-lib
2.279.0, so the table is a plain CfnTable and needs no custom resource.

One table handles all three cache patterns:
  response     - semantic response cache          (has embedding)
  plan         - plan template cache (reasoning)  (has embedding)
  tool_result  - tool result exact-match cache    (no embedding)

Items without an embedding attribute are stored normally and never appear in
search_vectors results.

Sources:
  https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/VectorSearch.html?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el
  https://docs.aws.amazon.com/boto3/latest/reference/services/dynamodb/client/search_vectors.html?trk=87c4c426-cddf-4799-a299-273337552ad8&sc_channel=el
"""

import aws_cdk as cdk
from aws_cdk import aws_dynamodb as dynamodb
from constructs import Construct

TABLE_NAME = "agent-cache-dynamodb"
VECTOR_INDEX_NAME = "embedding-index"
ENTRY_TYPE_GSI_NAME = "entry-type-index"


class Tables(Construct):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        self.table_name = TABLE_NAME
        self.vector_index_name = VECTOR_INDEX_NAME
        self.entry_type_gsi_name = ENTRY_TYPE_GSI_NAME

        table = dynamodb.CfnTable(
            self,
            "AgentCacheTable",
            table_name=TABLE_NAME,
            billing_mode="PAY_PER_REQUEST",
            attribute_definitions=[
                dynamodb.CfnTable.AttributeDefinitionProperty(attribute_name="entry_id", attribute_type="S"),
                dynamodb.CfnTable.AttributeDefinitionProperty(attribute_name="entry_type", attribute_type="S"),
                dynamodb.CfnTable.AttributeDefinitionProperty(attribute_name="created_at", attribute_type="N"),
                # SearchSchema INLINE_FILTER attributes must be in AttributeDefinitions
                dynamodb.CfnTable.AttributeDefinitionProperty(attribute_name="model_id", attribute_type="S"),
            ],
            key_schema=[dynamodb.CfnTable.KeySchemaProperty(attribute_name="entry_id", key_type="HASH")],
            global_secondary_indexes=[
                dynamodb.CfnTable.GlobalSecondaryIndexProperty(
                    index_name=ENTRY_TYPE_GSI_NAME,
                    key_schema=[
                        dynamodb.CfnTable.KeySchemaProperty(attribute_name="entry_type", key_type="HASH"),
                        dynamodb.CfnTable.KeySchemaProperty(attribute_name="created_at", key_type="RANGE"),
                    ],
                    projection=dynamodb.CfnTable.ProjectionProperty(projection_type="ALL"),
                )
            ],
            vector_indexes=[
                dynamodb.CfnTable.VectorIndexProperty(
                    index_name=VECTOR_INDEX_NAME,
                    vector_attribute=dynamodb.CfnTable.VectorAttributeProperty(attribute_name="embedding"),
                    dimensions=1024,
                    distance_function="COSINE",
                    projection=dynamodb.CfnTable.ProjectionProperty(projection_type="ALL"),
                    # entry_type and model_id as INLINE_FILTERs for scoped KNN searches
                    search_schema=[
                        dynamodb.CfnTable.SearchSchemaElementProperty(
                            attribute_name="entry_type", search_schema_element_type="INLINE_FILTER"
                        ),
                        dynamodb.CfnTable.SearchSchemaElementProperty(
                            attribute_name="model_id", search_schema_element_type="INLINE_FILTER"
                        ),
                    ],
                )
            ],
            time_to_live_specification=dynamodb.CfnTable.TimeToLiveSpecificationProperty(
                enabled=True, attribute_name="ttl"
            ),
        )
        table.apply_removal_policy(cdk.RemovalPolicy.DESTROY)

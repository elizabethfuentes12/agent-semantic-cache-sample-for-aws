import aws_cdk as cdk
import aws_cdk.assertions as assertions
from aws_cdk import aws_cognito

from apis.events_api import EventsAPI
from lambdas.project_lambdas import Lambdas


def _make_template():
    """Synthesize EventsAPI with a Cognito User Pool, a messages and a response namespace."""
    app = cdk.App()

    class _Stack(cdk.Stack):
        def __init__(self, scope, id, **kwargs):
            super().__init__(scope, id, **kwargs)
            pool = aws_cognito.UserPool(self, "TestPool")
            self.events_api = EventsAPI(self, "EventsAPI", cognito_user_pool=pool)
            self.lambdas = Lambdas(self, "Lambdas")
            self.events_api.add_channel_namespace(
                "messages", publish=self.lambdas.publish, pub_invoke_type="EVENT"
            )
            self.events_api.add_channel_namespace(
                "response", subscribe=self.lambdas.subscribe,
                publish_auth_modes=[cdk.aws_appsync.AppSyncAuthorizationType.IAM],
            )

    return assertions.Template.from_stack(_Stack(app, "EventsStack"))


def _event_config(template):
    (api,) = template.find_resources("AWS::AppSync::Api").values()
    return api["Properties"]["EventConfig"]


def _namespace(template, name):
    namespaces = template.find_resources("AWS::AppSync::ChannelNamespace").values()
    (ns,) = [n for n in namespaces if n["Properties"]["Name"] == name]
    return ns["Properties"]


class TestEventApiResource:
    """Validates: the Event API is named EventsAPI."""

    def test_event_api_exists_with_correct_name(self):
        _make_template().has_resource_properties("AWS::AppSync::Api", {"Name": "EventsAPI"})


class TestAuthModes:
    """Browsers use Cognito; Lambdas publish with IAM. API keys are never created."""

    def test_auth_providers_are_cognito_and_iam_only(self):
        template = _make_template()
        types = {p["AuthType"] for p in _event_config(template)["AuthProviders"]}
        assert types == {"AMAZON_COGNITO_USER_POOLS", "AWS_IAM"}
        template.resource_count_is("AWS::AppSync::ApiKey", 0)

    def test_default_modes_are_cognito_only(self):
        config = _event_config(_make_template())
        cognito = [{"AuthType": "AMAZON_COGNITO_USER_POOLS"}]
        assert config["ConnectionAuthModes"] == cognito
        assert config["DefaultPublishAuthModes"] == cognito
        assert config["DefaultSubscribeAuthModes"] == cognito

    def test_response_namespace_publish_is_iam(self):
        props = _namespace(_make_template(), "response")
        assert props["PublishAuthModes"] == [{"AuthType": "AWS_IAM"}]


class TestChannelNamespace:
    """Validates: messages publish handler is a Lambda data source."""

    def test_messages_namespace_has_lambda_publish_handler(self):
        template = _make_template()
        _namespace(template, "messages")
        template.has_resource_properties("AWS::AppSync::DataSource", {"Type": "AWS_LAMBDA"})

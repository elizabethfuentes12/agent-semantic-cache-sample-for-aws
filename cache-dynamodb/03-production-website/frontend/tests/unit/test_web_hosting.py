"""Tests for the WebHosting construct (webhosting/web_hosting.py).

Validates: TLS-only site bucket, zip asset deployment without Docker bundling.
"""

from unittest.mock import patch

import aws_cdk as cdk
import pytest
from aws_cdk import assertions

import config
from webhosting.web_hosting import WebHosting


@pytest.fixture(scope="module")
def template(tmp_path_factory):
    """Synthesize WebHosting with a stand-in for dashboard/dist (built by build.sh)."""
    assets = tmp_path_factory.mktemp("dist")
    (assets / "index.html").write_text("<html></html>")
    with patch.object(config, "WEBSITE_ASSETS_PATH", str(assets)):
        stack = cdk.Stack(cdk.App(), "TestStack")
        WebHosting(stack, "WebHosting")
        return assertions.Template.from_stack(stack)


def test_site_bucket_denies_insecure_transport(template):
    template.has_resource_properties(
        "AWS::S3::BucketPolicy",
        {
            "PolicyDocument": {
                "Statement": assertions.Match.array_with(
                    [
                        assertions.Match.object_like(
                            {
                                "Effect": "Deny",
                                "Condition": {"Bool": {"aws:SecureTransport": "false"}},
                            }
                        )
                    ]
                )
            }
        },
    )


def test_site_bucket_is_private(template):
    template.has_resource_properties(
        "AWS::S3::Bucket",
        {
            "PublicAccessBlockConfiguration": {
                "BlockPublicAcls": True,
                "BlockPublicPolicy": True,
                "IgnorePublicAcls": True,
                "RestrictPublicBuckets": True,
            }
        },
    )


def test_assets_deployed_without_docker_bundling(template):
    template.has_resource_properties(
        "Custom::CDKBucketDeployment",
        {"DistributionPaths": config.INVALIDATION_PATHS},
    )
    assert "DockerImage" not in str(template.to_json())

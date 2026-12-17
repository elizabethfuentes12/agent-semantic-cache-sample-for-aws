"""Tests for AppSync publish over IAM (lambdas/code/publish/appsync_service.py)."""

import importlib.util
import os
from unittest.mock import MagicMock, patch

import pytest

_MODULE_PATH = os.path.join(
    os.path.dirname(__file__), "..", "..", "lambdas", "code", "publish", "appsync_service.py"
)
_spec = importlib.util.spec_from_file_location("appsync_service", _MODULE_PATH)
appsync_service = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(appsync_service)

ENDPOINT = "abc123.appsync-api.us-east-1.amazonaws.com"


@pytest.fixture(autouse=True)
def _aws_credentials(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test-access-key")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test-secret-key")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")


def _response(status):
    response = MagicMock(status=status)
    response.read.return_value = b""
    return response


def test_publish_posts_sigv4_signed_request_without_api_key():
    with patch.object(appsync_service.urllib.request, "urlopen", return_value=_response(200)) as urlopen:
        ok = appsync_service.AppsyncService(ENDPOINT).publish_event("messages/u1/s1", ['{"a": 1}'])

    assert ok is True
    request = urlopen.call_args[0][0]
    assert request.full_url == f"https://{ENDPOINT}/event"
    assert request.get_method() == "POST"
    headers = {k.lower(): v for k, v in request.headers.items()}
    assert headers["authorization"].startswith("AWS4-HMAC-SHA256 Credential=test-access-key/")
    assert "/us-east-1/appsync/aws4_request" in headers["authorization"]
    assert "x-api-key" not in headers


def test_publish_returns_false_on_non_200():
    with patch.object(appsync_service.urllib.request, "urlopen", return_value=_response(403)):
        assert appsync_service.AppsyncService(ENDPOINT).publish_event("ch", []) is False


def test_publish_returns_false_on_exception():
    with patch.object(appsync_service.urllib.request, "urlopen", side_effect=OSError("boom")):
        assert appsync_service.AppsyncService(ENDPOINT).publish_event("ch", []) is False

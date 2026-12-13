from __future__ import annotations

from unittest import mock

import pytest

from contextdev_strands import config
from contextdev_strands.config import Settings


@pytest.fixture(autouse=True)
def _clear_cache():
    config._api_key_from_secrets_manager.cache_clear()


def _secrets_client(secret_string: str) -> mock.Mock:
    client = mock.Mock()
    client.get_secret_value.return_value = {"SecretString": secret_string}
    return client


def test_no_key_means_keyless():
    assert Settings.from_env().api_key is None


def test_env_key_wins(monkeypatch):
    monkeypatch.setenv("CONTEXT_DEV_API_KEY", "from-env")
    monkeypatch.setenv("CONTEXT_DEV_API_KEY_SECRET_ID", "ignored")
    assert Settings.from_env().api_key == "from-env"


@pytest.mark.parametrize("secret_string", ["plain-key", '{"api_key": "plain-key"}'])
def test_key_from_secrets_manager(monkeypatch, secret_string):
    monkeypatch.setenv("CONTEXT_DEV_API_KEY_SECRET_ID", "contextdev/api-key")
    sm = _secrets_client(secret_string)
    with mock.patch("boto3.client", return_value=sm) as boto_client:
        assert Settings.from_env().api_key == "plain-key"
    boto_client.assert_called_once_with("secretsmanager")
    sm.get_secret_value.assert_called_once_with(SecretId="contextdev/api-key")


def test_json_secret_without_api_key_field_is_an_error(monkeypatch):
    monkeypatch.setenv("CONTEXT_DEV_API_KEY_SECRET_ID", "contextdev/api-key")
    with (
        mock.patch("boto3.client", return_value=_secrets_client('{"other": "x"}')),
        pytest.raises(ValueError, match="api_key"),
    ):
        Settings.from_env()

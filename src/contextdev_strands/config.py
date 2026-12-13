"""Settings, read from environment variables.

The Context.dev API key is optional. Without one, web search and web scrape still work,
rate limited and never billed. With one, it comes from (in this order):

1. ``CONTEXT_DEV_API_KEY``, handy for local development.
2. ``CONTEXT_DEV_API_KEY_SECRET_ID``, the name or ARN of a secret in AWS Secrets Manager.
   This is the better choice on AWS, so the key never sits in code, a ``.env`` file or a
   container image. The secret's value can be the key itself, or JSON like
   ``{"api_key": "..."}``.
"""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, field
from functools import lru_cache

logger = logging.getLogger(__name__)

DEFAULT_BASE_URL = "https://api.context.dev/v1"


@dataclass(frozen=True)
class Settings:
    """How the client talks to Context.dev."""

    api_key: str | None = field(default=None, repr=False)  # repr=False keeps the key out of logs
    base_url: str = DEFAULT_BASE_URL
    timeout_seconds: float = 60.0
    max_retries: int = 2

    @classmethod
    def from_env(cls) -> Settings:
        return cls(
            api_key=_resolve_api_key(),
            base_url=os.environ.get("CONTEXT_DEV_BASE_URL", DEFAULT_BASE_URL),
            timeout_seconds=float(os.environ.get("CONTEXT_DEV_TIMEOUT_SECONDS", "60")),
            max_retries=int(os.environ.get("CONTEXT_DEV_MAX_RETRIES", "2")),
        )


def _resolve_api_key() -> str | None:
    key = os.environ.get("CONTEXT_DEV_API_KEY")
    if key:
        return key
    secret_id = os.environ.get("CONTEXT_DEV_API_KEY_SECRET_ID")
    if secret_id:
        return _api_key_from_secrets_manager(secret_id)
    logger.info("No Context.dev API key set, using keyless search and scrape")
    return None


@lru_cache(maxsize=8)
def _api_key_from_secrets_manager(secret_id: str) -> str:
    """Fetch the key once per process. Uses the standard AWS credential chain."""
    import boto3  # installed with strands-agents

    value = str(boto3.client("secretsmanager").get_secret_value(SecretId=secret_id)["SecretString"])
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        return value.strip()
    if isinstance(parsed, dict) and "api_key" in parsed:
        return str(parsed["api_key"])
    raise ValueError(f"Secret {secret_id} is JSON but has no 'api_key' field")

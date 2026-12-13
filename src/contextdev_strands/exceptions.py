"""Errors raised by the Context.dev client."""

from __future__ import annotations


class ContextDevError(RuntimeError):
    """Context.dev answered with an HTTP error.

    Attributes:
        status: The HTTP status code.
        error_code: Context.dev's error code, such as ``KEYLESS_LIMIT_REACHED``.
        request_id: The request ID to quote if you contact Context.dev support.
    """

    def __init__(self, status: int, error_code: str | None, message: str, request_id: str | None) -> None:
        self.status = status
        self.error_code = error_code
        self.request_id = request_id
        label = f"{status} {error_code}" if error_code else str(status)
        super().__init__(f"Context.dev {label}: {message}")

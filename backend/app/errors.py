"""Unified business error type.

Every API error response has the shape::

    {"error": {"code": "<STABLE_CODE>", "message": "<readable>", "details": [...]}}

`code` is machine-readable and stable (e.g. ``INSUFFICIENT_STOCK``);
`message` is human-readable (Chinese in this app).
"""
from typing import Any, Optional


class ApiError(Exception):
    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: Optional[list[Any]] = None,
    ):
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or []

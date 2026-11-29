"""Exceptions raised by the BandTools API client."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


class BandToolsError(Exception):
    """Base class for all client errors."""


@dataclass
class BandToolsAPIError(BandToolsError):
    """Raised when the API returns a non-successful HTTP response.

    Attributes:
        status_code: HTTP status code returned by the API.
        message: Human-readable error message extracted from the response.
        response: Parsed JSON response body when available.
        location: Location header, when the API provides a polling URL.
        retry_after: Retry-After header, when the API provides one.
    """

    status_code: int
    message: str
    response: dict[str, Any] | None = None
    location: str | None = None
    retry_after: str | None = None

    @property
    def code(self) -> str | None:
        """Return the machine-readable API error code when available."""

        error = (self.response or {}).get("error")
        code = error.get("code") if isinstance(error, dict) else None
        return code if isinstance(code, str) else None

    def __str__(self) -> str:
        """Return a concise display string for logs and CLI output."""

        return f"BandTools API error {self.status_code}: {self.message}"


class BandToolsConnectionError(BandToolsError):
    """Raised when the client cannot connect to the API."""

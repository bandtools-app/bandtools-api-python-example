"""Shared type aliases for the BandTools API example client.

The example client intentionally returns decoded JSON dictionaries rather than
model classes, so request and response payloads stay close to the OpenAPI
schema and the public API reference.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, TypedDict

JsonObject = dict[str, Any]
JsonArray = list[JsonObject]
QueryParams = dict[str, str | int | bool | Sequence[str] | None]


@dataclass(frozen=True)
class JsonResponse:
    """JSON response with the HTTP status and optional polling URL."""

    status_code: int
    location: str | None
    body: JsonObject


class DuplicateCandidate(TypedDict):
    """A file to look up in the media library before uploading it."""

    checksum: str
    byte_size: int
    content_type: str


class SocialLinks(TypedDict, total=False):
    """Account social profile links keyed by supported platform."""

    bandcamp: str | None
    bluesky: str | None
    facebook: str | None
    instagram: str | None
    soundcloud: str | None
    spotify: str | None
    tiktok: str | None
    x: str | None
    youtube: str | None

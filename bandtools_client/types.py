"""Shared type aliases for the BandTools API example client.

The example client intentionally returns decoded JSON dictionaries rather than
model classes, so request and response payloads stay close to the OpenAPI
schema and the public API reference.
"""

from __future__ import annotations

from typing import Any, TypedDict

JsonObject = dict[str, Any]
QueryParams = dict[str, str | int | bool | None]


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

"""Automatic newsletter resources."""

from __future__ import annotations

from bandtools_client.transport import Transport
from bandtools_client.types import JsonObject


class AutomaticNewslettersResource:
    """Operations for RSS or Atom powered automatic newsletters."""

    def __init__(self, transport: Transport) -> None:
        """Create an automatic-newsletter resource bound to the shared transport."""

        self._transport = transport

    def list(self) -> JsonObject:
        """Return configured automatic newsletters."""

        return self._transport.request_json("GET", "/automatic-newsletters")

    def create(self, data: JsonObject) -> JsonObject:
        """Create an automatic newsletter from feed settings."""

        return self._transport.request_json("POST", "/automatic-newsletters", json_body=data)

    def get(self, automatic_newsletter_id: str) -> JsonObject:
        """Return one automatic newsletter by slug or ID."""

        return self._transport.request_json(
            "GET",
            f"/automatic-newsletters/{automatic_newsletter_id}",
        )

    def update(self, automatic_newsletter_id: str, data: JsonObject) -> JsonObject:
        """Update one automatic newsletter by slug or ID."""

        return self._transport.request_json(
            "PATCH",
            f"/automatic-newsletters/{automatic_newsletter_id}",
            json_body=data,
        )

    def delete(self, automatic_newsletter_id: str) -> None:
        """Delete one automatic newsletter by slug or ID."""

        self._transport.request_none("DELETE", f"/automatic-newsletters/{automatic_newsletter_id}")

    def pause(self, automatic_newsletter_id: str) -> JsonObject:
        """Pause feed polling for an automatic newsletter."""

        return self._transport.request_json(
            "POST",
            f"/automatic-newsletters/{automatic_newsletter_id}/pause",
        )

    def resume(self, automatic_newsletter_id: str) -> JsonObject:
        """Resume feed polling for an automatic newsletter."""

        return self._transport.request_json(
            "POST",
            f"/automatic-newsletters/{automatic_newsletter_id}/resume",
        )

    def validate_feed(self, feed_url: str) -> JsonObject:
        """Validate a feed URL before creating or updating an automatic newsletter."""

        return self._transport.request_json(
            "POST",
            "/automatic-newsletters/validate",
            json_body={"feed_url": feed_url},
        )

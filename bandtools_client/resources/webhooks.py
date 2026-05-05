"""Webhook resources."""

from __future__ import annotations

from bandtools_client.transport import Transport
from bandtools_client.types import JsonObject


class WebhooksResource:
    """Operations for BandTools webhook subscriptions."""

    def __init__(self, transport: Transport) -> None:
        """Create a webhook resource bound to the shared transport."""

        self._transport = transport

    def list(self) -> JsonObject:
        """Return configured webhooks."""

        return self._transport.request_json("GET", "/webhooks")

    def create(self, data: JsonObject) -> JsonObject:
        """Create a webhook subscription."""

        return self._transport.request_json("POST", "/webhooks", json_body=data)

    def get(self, webhook_id: str) -> JsonObject:
        """Return one webhook by webhook ID."""

        return self._transport.request_json("GET", f"/webhooks/{webhook_id}")

    def update(self, webhook_id: str, data: JsonObject) -> JsonObject:
        """Update one webhook by webhook ID."""

        return self._transport.request_json("PATCH", f"/webhooks/{webhook_id}", json_body=data)

    def delete(self, webhook_id: str) -> None:
        """Delete one webhook by webhook ID."""

        self._transport.request_none("DELETE", f"/webhooks/{webhook_id}")

    def rotate_signing_secret(self, webhook_id: str) -> JsonObject:
        """Rotate and return a webhook signing secret."""

        return self._transport.request_json("POST", f"/webhooks/{webhook_id}/rotate-signing-secret")

"""Subscriber resources."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import cast

from bandtools_client.transport import FileUpload, Transport
from bandtools_client.types import JsonArray, JsonObject


class SubscribersResource:
    """Operations for newsletter subscribers and subscriber imports."""

    def __init__(self, transport: Transport) -> None:
        """Create a subscriber resource bound to the shared transport."""

        self._transport = transport

    def list(
        self,
        *,
        page: int | None = None,
        per_page: int | None = None,
        sort: str | None = None,
        filter: str | None = None,
        q: str | None = None,
    ) -> JsonObject:
        """Return a paginated list of subscribers.

        Args:
            page: Page number to fetch.
            per_page: Number of subscribers per page.
            sort: API-supported subscriber sort order.
            filter: Confirmation-status filter.
            q: Show only subscribers whose email address contains this text.
        """

        return self._transport.request_json(
            "GET",
            "/subscribers",
            query={"page": page, "per_page": per_page, "sort": sort, "filter": filter, "q": q},
        )

    def list_activity(
        self,
        *,
        page: int | None = None,
        per_page: int | None = None,
        action: str | None = None,
    ) -> JsonObject:
        """Return subscriber events, newest first.

        Args:
            page: Page number to fetch.
            per_page: Number of events per page.
            action: ``Subscribed``, ``Unsubscribed`` or ``Removed``.
        """

        return self._transport.request_json(
            "GET",
            "/subscribers/activity",
            query={"page": page, "per_page": per_page, "action": action},
        )

    def export(self, *, format: str = "json") -> JsonArray | str:
        """Download confirmed subscribers.

        Returns a list of subscriber objects for ``json`` or the file text for
        ``csv``. Limited to three exports per account per hour.
        """

        text = self._transport.request_text(
            "GET", "/subscribers/export", query={"format": format}
        )
        if format == "csv":
            return text
        return cast(JsonArray, json.loads(text))

    def add(self, email_address: str) -> JsonObject:
        """Add a subscriber by email address and return the API response."""

        return self._transport.request_json(
            "POST",
            "/subscribers",
            json_body={"email_address": email_address},
        )

    def delete_all(self) -> JsonObject:
        """Delete every subscriber after sending the required confirmation flag."""

        return self._transport.request_json("DELETE", "/subscribers", query={"confirm": "true"})

    def bulk_delete(self, subscriber_ids: Sequence[str]) -> JsonObject:
        """Remove up to 500 subscribers by ID.

        IDs that are not on the list are returned in ``data.not_found``.
        """

        return self._transport.request_json(
            "POST", "/subscribers/bulk-delete", json_body={"ids": list(subscriber_ids)}
        )

    def get(self, subscriber_id: str) -> JsonObject:
        """Return one subscriber by BandTools subscriber ID."""

        return self._transport.request_json("GET", f"/subscribers/{subscriber_id}")

    def delete(self, subscriber_id: str) -> None:
        """Delete one subscriber by BandTools subscriber ID."""

        self._transport.request_none("DELETE", f"/subscribers/{subscriber_id}")

    def list_deliveries(
        self,
        subscriber_id: str,
        *,
        page: int | None = None,
        per_page: int | None = None,
        sort: str | None = None,
    ) -> JsonObject:
        """Return the newsletters one subscriber has received.

        Args:
            subscriber_id: BandTools subscriber ID.
            page: Page number to fetch.
            per_page: Number of deliveries per page.
            sort: ``sent_desc`` (default) or ``sent_asc``.
        """

        return self._transport.request_json(
            "GET",
            f"/subscribers/{subscriber_id}/deliveries",
            query={"page": page, "per_page": per_page, "sort": sort},
        )

    def import_emails(self, email_addresses: Sequence[str]) -> JsonObject:
        """Queue a subscriber import from a sequence of email addresses."""

        return self._transport.request_json(
            "POST",
            "/subscribers/imports",
            json_body={"email_addresses": list(email_addresses)},
        )

    def import_csv(self, csv_path: str | Path) -> JsonObject:
        """Queue a subscriber import from a CSV file path."""

        return self._transport.request_json(
            "POST",
            "/subscribers/imports",
            file_upload=FileUpload("file", Path(csv_path), "text/csv"),
        )

    def get_import(self, import_id: str) -> JsonObject:
        """Return the status of a queued subscriber import."""

        return self._transport.request_json("GET", f"/subscribers/imports/{import_id}")

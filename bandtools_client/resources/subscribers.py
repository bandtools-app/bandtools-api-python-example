"""Subscriber resources."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from bandtools_client.transport import FileUpload, Transport
from bandtools_client.types import JsonObject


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
    ) -> JsonObject:
        """Return a paginated list of subscribers.

        Args:
            page: Page number to fetch.
            per_page: Number of subscribers per page.
            sort: API-supported subscriber sort order.
            filter: Confirmation-status filter.
        """

        return self._transport.request_json(
            "GET",
            "/subscribers",
            query={"page": page, "per_page": per_page, "sort": sort, "filter": filter},
        )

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

    def get(self, subscriber_id: str) -> JsonObject:
        """Return one subscriber by BandTools subscriber ID."""

        return self._transport.request_json("GET", f"/subscribers/{subscriber_id}")

    def delete(self, subscriber_id: str) -> None:
        """Delete one subscriber by BandTools subscriber ID."""

        self._transport.request_none("DELETE", f"/subscribers/{subscriber_id}")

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

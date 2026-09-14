"""Newsletter, collaboration, lock, shared newsletter, and attachment resources."""

from __future__ import annotations

from pathlib import Path

from bandtools_client.transport import FileUpload, Transport
from bandtools_client.types import JsonObject


class NewslettersResource:
    """Operations for newsletters, collaboration, locks, and attachments."""

    def __init__(self, transport: Transport) -> None:
        """Create a newsletter resource bound to the shared transport."""

        self._transport = transport

    def list(
        self,
        *,
        page: int | None = None,
        per_page: int | None = None,
        status: str | None = None,
    ) -> JsonObject:
        """Return a paginated list of newsletters.

        Args:
            page: Page number to fetch.
            per_page: Number of newsletters per page.
            status: Optional API-supported newsletter status filter.
        """

        return self._transport.request_json(
            "GET",
            "/newsletters",
            query={"page": page, "per_page": per_page, "status": status},
        )

    def create(self, data: JsonObject) -> JsonObject:
        """Create a draft newsletter and return the API response."""

        return self._transport.request_json("POST", "/newsletters", json_body=data)

    def get(self, newsletter_id: str) -> JsonObject:
        """Return one newsletter by newsletter ID."""

        return self._transport.request_json("GET", f"/newsletters/{newsletter_id}")

    def update(self, newsletter_id: str, data: JsonObject) -> JsonObject:
        """Update a draft newsletter by newsletter ID."""

        return self._transport.request_json(
            "PATCH",
            f"/newsletters/{newsletter_id}",
            json_body=data,
        )

    def delete(self, newsletter_id: str) -> None:
        """Delete a draft newsletter by newsletter ID."""

        self._transport.request_none("DELETE", f"/newsletters/{newsletter_id}")

    def add_to_archive(self, newsletter_id: str) -> JsonObject:
        """Add a sent newsletter to the public archive."""

        return self._transport.request_json("POST", f"/newsletters/{newsletter_id}/archive")

    def remove_from_archive(self, newsletter_id: str) -> JsonObject:
        """Remove a sent newsletter from the public archive."""

        return self._transport.request_json("DELETE", f"/newsletters/{newsletter_id}/archive")

    def duplicate(self, newsletter_id: str) -> JsonObject:
        """Create a new draft by duplicating an existing newsletter."""

        return self._transport.request_json("POST", f"/newsletters/{newsletter_id}/duplicate")

    def send_preview(self, newsletter_id: str, email_address: str) -> JsonObject:
        """Send a preview copy of a newsletter to one email address."""

        return self._transport.request_json(
            "POST",
            f"/newsletters/{newsletter_id}/preview",
            json_body={"email_address": email_address},
        )

    def send(self, newsletter_id: str) -> JsonObject:
        """Send a newsletter immediately."""

        return self._transport.request_json("POST", f"/newsletters/{newsletter_id}/send")

    def send_to_new_subscribers(self, newsletter_id: str) -> JsonObject:
        """Send a previously sent newsletter to subscribers who joined later."""

        return self._transport.request_json(
            "POST",
            f"/newsletters/{newsletter_id}/send-to-new-subscribers",
        )

    def schedule(self, newsletter_id: str, scheduled_for: str) -> JsonObject:
        """Schedule a newsletter for a future ISO 8601 date-time."""

        return self._transport.request_json(
            "POST",
            f"/newsletters/{newsletter_id}/schedule",
            json_body={"scheduled_for": scheduled_for},
        )

    def cancel_schedule(self, newsletter_id: str) -> JsonObject:
        """Cancel a scheduled newsletter send."""

        return self._transport.request_json("DELETE", f"/newsletters/{newsletter_id}/schedule")

    def pin(self, newsletter_id: str) -> JsonObject:
        """Pin an archived newsletter on subscriber-facing pages."""

        return self._transport.request_json("POST", f"/newsletters/{newsletter_id}/pin")

    def unpin(self, newsletter_id: str) -> JsonObject:
        """Remove a newsletter pin from subscriber-facing pages."""

        return self._transport.request_json("DELETE", f"/newsletters/{newsletter_id}/pin")

    def list_collaborators(self, newsletter_id: str) -> JsonObject:
        """Return collaborators invited to edit a newsletter draft."""

        return self._transport.request_json("GET", f"/newsletters/{newsletter_id}/collaborators")

    def invite_collaborator(self, newsletter_id: str, email_address: str) -> JsonObject:
        """Invite an email address to collaborate on a newsletter draft."""

        return self._transport.request_json(
            "POST",
            f"/newsletters/{newsletter_id}/collaborators",
            json_body={"email_address": email_address},
        )

    def revoke_collaborator(self, newsletter_id: str, collaborator_id: str) -> None:
        """Revoke one collaborator from a newsletter draft."""

        self._transport.request_none(
            "DELETE",
            f"/newsletters/{newsletter_id}/collaborators/{collaborator_id}",
        )

    def acquire_lock(self, newsletter_id: str) -> JsonObject:
        """Acquire an editing lock for a newsletter draft."""

        return self._transport.request_json("POST", f"/newsletters/{newsletter_id}/lock")

    def release_lock(self, newsletter_id: str) -> None:
        """Release the current editing lock for a newsletter draft."""

        self._transport.request_none("DELETE", f"/newsletters/{newsletter_id}/lock")

    def refresh_lock(self, newsletter_id: str) -> JsonObject:
        """Refresh the current editing lock heartbeat for a newsletter draft."""

        return self._transport.request_json("PATCH", f"/newsletters/{newsletter_id}/lock/heartbeat")

    def list_shared(self) -> JsonObject:
        """Return newsletter drafts that other accounts shared with you."""

        return self._transport.request_json("GET", "/shared-newsletters")

    def upload_attachment(
        self,
        file_path: str | Path,
        *,
        content_type: str | None = None,
    ) -> JsonObject:
        """Upload a file that can be referenced from newsletter HTML.

        ``content_type`` overrides filename-based detection when needed, such
        as for an MP4 audio file or a path without an extension.
        """

        return self._transport.request_json(
            "POST",
            "/newsletters/attachments",
            file_upload=FileUpload("file", Path(file_path), content_type),
        )

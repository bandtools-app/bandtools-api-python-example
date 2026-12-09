"""Operations for reusable newsletter media."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from urllib.parse import quote

from bandtools_client.transport import FileUpload, Transport
from bandtools_client.types import DuplicateCandidate, JsonObject, JsonResponse

PATH = "/media-library"


def _item_path(item_id: str) -> str:
    return f"{PATH}/{quote(item_id, safe='')}"


class MediaLibraryResource:
    """Manage reusable newsletter media and its storage."""

    def __init__(self, transport: Transport) -> None:
        self._transport = transport

    def list(
        self,
        *,
        page: int | None = None,
        per_page: int | None = None,
        status: str | None = None,
        media_type: str | None = None,
        sort: str | None = None,
        tags: Sequence[str] = (),
        untagged: bool = False,
    ) -> JsonObject:
        """List active or removed items, with optional filters.

        ``untagged`` returns items without tags and cannot be combined with ``tags``.
        """
        return self._transport.request_json(
            "GET",
            PATH,
            query={
                "page": page,
                "per_page": per_page,
                "status": status,
                "type": media_type,
                "sort": sort,
                "untagged": "1" if untagged else None,
                "tags[]": tags,
            },
        )

    def find_duplicates(self, files: Sequence[DuplicateCandidate]) -> JsonObject:
        """Look up 1–40 files by Base64 MD5 checksum, byte size and content type.

        ``data.matches`` has one entry per file, in order, or ``None`` when
        there is no match.
        """
        return self._transport.request_json(
            "POST", f"{PATH}/duplicates", json_body={"files": [dict(file) for file in files]}
        )

    def get(self, item_id: str) -> JsonObject:
        """Read or poll one media item."""
        return self._transport.request_json("GET", _item_path(item_id))

    def upload(
        self,
        file_path: Path | str,
        *,
        tags: Sequence[str] = (),
        mode: str = "inline",
        content_type: str | None = None,
    ) -> JsonResponse:
        """Upload a new file and return its completion status and item."""
        fields = (("mode", mode), *(("tags[]", tag) for tag in tags))
        return self._transport.request_json_with_metadata(
            "POST", PATH, file_upload=FileUpload("file", Path(file_path), content_type, fields)
        )

    def enrol(
        self, attachment_id: str, *, tags: Sequence[str] = (), mode: str = "inline"
    ) -> JsonResponse:
        """Enrol an owned attachment and return its completion status and item."""
        return self._transport.request_json_with_metadata(
            "POST",
            PATH,
            json_body={"attachment_id": attachment_id, "tags": list(tags), "mode": mode},
            upload=True,
        )

    def list_tags(self) -> JsonObject:
        """List owner tags and their item counts."""
        return self._transport.request_json("GET", f"{PATH}/tags")

    def storage(self) -> JsonObject:
        """Read the plan storage allowance and current usage."""
        return self._transport.request_json("GET", f"{PATH}/storage")

    def update_tags(self, item_id: str, *, tags: Sequence[str], lock_version: int) -> JsonObject:
        """Replace tags using the current lock version."""
        return self._transport.request_json(
            "PATCH",
            _item_path(item_id),
            json_body={"tags": list(tags), "lock_version": lock_version},
        )

    def remove(self, item_id: str) -> None:
        """Move an item to Removed."""
        self._transport.request_none("DELETE", _item_path(item_id))

    def download_url(self, item_id: str) -> str:
        """Get the original's storage URL for an unauthenticated request."""
        return self._transport.request_redirect(f"{_item_path(item_id)}/download")

    def thumbnail(self, item_id: str) -> bytes:
        """Download the item's WebP thumbnail or video poster."""
        return self._transport.request_bytes("GET", f"{_item_path(item_id)}/thumbnail")

    def preview_url(self, item_id: str) -> str:
        """Get the storage URL for viewing a ready original inline."""
        return self._transport.request_redirect(f"{_item_path(item_id)}/preview")

    def restore(self, item_id: str) -> JsonObject:
        """Restore an item to the active library."""
        return self._transport.request_json("POST", f"{_item_path(item_id)}/restore")

    def purge(self, item_id: str) -> JsonResponse:
        """Request permanent deletion and return the operation to poll."""
        return self._transport.request_json_with_metadata("POST", f"{_item_path(item_id)}/purge")

    def get_deletion(self, operation_id: str) -> JsonObject:
        """Poll a permanent deletion operation."""
        path = f"{PATH}/deletions/{quote(operation_id, safe='')}"
        return self._transport.request_json("GET", path)

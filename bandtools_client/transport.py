"""HTTP transport helpers for the BandTools API example client."""

from __future__ import annotations

import json
import mimetypes
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from http.client import HTTPMessage
from pathlib import Path
from typing import IO, NoReturn, cast
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from bandtools_client.errors import BandToolsAPIError, BandToolsConnectionError
from bandtools_client.types import JsonObject, JsonResponse, QueryParams

FilePart = tuple[str, bytes, str]

MIME_TYPES = {
    ".csv": "text/csv",
    ".gif": "image/gif",
    ".jpeg": "image/jpeg",
    ".jpg": "image/jpeg",
    ".m4a": "audio/mp4",
    ".m4v": "video/mp4",
    ".mp3": "audio/mpeg",
    ".mp4": "video/mp4",
    ".mpeg": "video/mpeg",
    ".mpg": "video/mpeg",
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".webp": "image/webp",
}


@dataclass(frozen=True)
class FileUpload:
    """A file to send as one multipart form field.

    Attributes:
        field_name: Multipart form field name expected by the API.
        path: Local path to read bytes from.
        content_type: Optional explicit media type. When omitted, the client
            guesses from the filename and falls back to
            ``application/octet-stream``.
        fields: Additional form fields, including repeated names.
    """

    field_name: str
    path: Path
    content_type: str | None = None
    fields: tuple[tuple[str, str], ...] = ()


class _LocationRequest(Request):
    """A request whose redirect must be returned to the caller."""


class _RedirectHandler(HTTPRedirectHandler):
    def redirect_request(
        self, req: Request, fp: IO[bytes], code: int, msg: str, headers: HTTPMessage, newurl: str
    ) -> Request | None:
        if isinstance(req, _LocationRequest):
            return None
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class Transport:
    """Shared HTTP transport for resource clients.

    The transport owns API authentication, URL building, JSON serialization,
    multipart encoding, response parsing, timeout handling, and exception
    translation. Resource classes call the typed request helpers instead of
    building urllib requests directly.
    """

    def __init__(
        self,
        api_token: str,
        *,
        base_url: str,
        timeout: float,
        upload_timeout: float = 120.0,
    ) -> None:
        """Create a transport for a BandTools API token.

        Args:
            api_token: Bearer token used for every request.
            base_url: Base URL for the BandTools API version.
            timeout: Per-request timeout in seconds.

        Raises:
            ValueError: If ``api_token`` is empty.
        """

        if not api_token:
            raise ValueError("api_token is required")
        self.api_token = api_token
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.upload_timeout = upload_timeout
        self._opener = build_opener(_RedirectHandler())

    def request_json(
        self,
        method: str,
        path: str,
        *,
        query: QueryParams | None = None,
        json_body: JsonObject | None = None,
        file_upload: FileUpload | None = None,
        headers: dict[str, str] | None = None,
    ) -> JsonObject:
        """Send a request that must return a JSON object."""

        return self.request_json_with_metadata(
            method, path, query=query, json_body=json_body, file_upload=file_upload, headers=headers
        ).body

    def request_json_with_metadata(
        self,
        method: str,
        path: str,
        *,
        query: QueryParams | None = None,
        json_body: JsonObject | None = None,
        file_upload: FileUpload | None = None,
        upload: bool = False,
        headers: dict[str, str] | None = None,
    ) -> JsonResponse:
        """Send a JSON request and retain its status and Location header."""

        status, response_headers, raw_body = self._request(
            method,
            path,
            query=query,
            json_body=json_body,
            file_upload=file_upload,
            upload=upload,
            headers=headers,
        )
        if status == 204 or not raw_body:
            raise BandToolsAPIError(0, "Expected a JSON object response")

        content_type = response_headers.get("content-type", "")
        text = raw_body.decode("utf-8")
        body = json.loads(text) if "application/json" in content_type else {"data": text}
        if not isinstance(body, dict):
            raise BandToolsAPIError(0, "Expected a JSON object response")
        return JsonResponse(status, response_headers.get("location"), body)

    def request_bytes(self, method: str, path: str) -> bytes:
        """Send a request that must return raw response bytes."""

        status, _, body = self._request(method, path)
        if status == 204 or not body:
            raise BandToolsAPIError(0, "Expected a binary response")
        return body

    def request_text(self, method: str, path: str, *, query: QueryParams | None = None) -> str:
        """Send a request and return its response body as UTF-8 text."""

        _, _, body = self._request(method, path, query=query)
        return body.decode("utf-8")

    def request_redirect(self, path: str) -> str:
        """Return a 302 Location without following it."""

        status, headers, _ = self._request("GET", path, expect_redirect=True)
        location = headers.get("location")
        if status != 302 or not location:
            raise BandToolsAPIError(status, "Expected a 302 redirect with a Location header")
        return location

    def request_none(
        self,
        method: str,
        path: str,
        *,
        query: QueryParams | None = None,
        json_body: JsonObject | None = None,
        file_upload: FileUpload | None = None,
    ) -> None:
        """Send a request whose response body is intentionally ignored."""

        self._request(
            method,
            path,
            query=query,
            json_body=json_body,
            file_upload=file_upload,
        )

    def _request(
        self,
        method: str,
        path: str,
        *,
        query: QueryParams | None = None,
        json_body: JsonObject | None = None,
        file_upload: FileUpload | None = None,
        expect_redirect: bool = False,
        upload: bool = False,
        headers: dict[str, str] | None = None,
    ) -> tuple[int, dict[str, str], bytes]:
        """Build and send one HTTP request.

        Raises:
            BandToolsAPIError: If the API returns a non-2xx response or an
                unexpected response type.
            BandToolsConnectionError: If urllib cannot reach the API.
        """

        url = self._url(path, query)
        headers = {
            **(headers or {}),
            "Accept": "application/json",
            "Authorization": f"Bearer {self.api_token}",
            "User-Agent": "bandtools-api-python-example/0.1.0",
        }
        body: bytes | None = None

        if json_body is not None:
            body = json.dumps(json_body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        elif file_upload is not None:
            body, content_type = self._multipart_body(file_upload)
            headers["Content-Type"] = content_type

        request_class = _LocationRequest if expect_redirect else Request
        request = request_class(url, data=body, headers=headers, method=method)

        try:
            request_timeout = self.upload_timeout if upload or file_upload else self.timeout
            with self._opener.open(request, timeout=request_timeout) as response:
                response_headers = {key.lower(): value for key, value in response.headers.items()}
                return response.status, response_headers, cast(bytes, response.read())
        except HTTPError as exc:
            with exc:
                if expect_redirect and exc.code == 302:
                    headers = {key.lower(): value for key, value in exc.headers.items()}
                    return exc.code, headers, b""
                self._raise_api_error(exc)
        except URLError as exc:
            raise BandToolsConnectionError(str(exc.reason)) from exc

    def _url(self, path: str, query: QueryParams | None = None) -> str:
        """Return a fully qualified API URL with optional query parameters."""

        url = f"{self.base_url}{path}"
        if query:
            clean_query = {key: value for key, value in query.items() if value is not None}
            if clean_query:
                url = f"{url}?{urlencode(clean_query, doseq=True)}"
        return url

    def _multipart_body(self, upload: FileUpload) -> tuple[bytes, str]:
        """Encode one file upload as a multipart/form-data request body."""

        filename = upload.path.name
        content_type = (
            upload.content_type
            or MIME_TYPES.get(upload.path.suffix.lower())
            or mimetypes.guess_type(filename)[0]
            or "application/octet-stream"
        )
        file_part: FilePart = (filename, upload.path.read_bytes(), content_type)
        boundary = f"bandtools-{uuid.uuid4().hex}"
        lines = [
            f"--{boundary}".encode(),
            (
                f'Content-Disposition: form-data; name="{upload.field_name}"; '
                f'filename="{file_part[0]}"'
            ).encode(),
            f"Content-Type: {file_part[2]}".encode(),
            b"",
            file_part[1],
        ]
        for name, value in upload.fields:
            lines.extend(
                [
                    f"--{boundary}".encode(),
                    f'Content-Disposition: form-data; name="{name}"'.encode(),
                    b"",
                    value.encode("utf-8"),
                ]
            )
        lines.extend([f"--{boundary}--".encode(), b""])
        return b"\r\n".join(lines), f"multipart/form-data; boundary={boundary}"

    @staticmethod
    def _raise_api_error(exc: HTTPError) -> NoReturn:
        """Raise ``BandToolsAPIError`` from an urllib ``HTTPError``."""

        raw_body = exc.read()
        response: JsonObject | None = None
        message = exc.reason or "Request failed"
        if raw_body:
            try:
                response = cast(JsonObject, json.loads(raw_body.decode("utf-8")))
            except json.JSONDecodeError:
                message = raw_body.decode("utf-8", errors="replace")
            else:
                error = response.get("error")
                if isinstance(error, Mapping):
                    detail = error.get("message") or error.get("detail")
                    if isinstance(detail, str):
                        message = detail
                elif isinstance(response.get("message"), str):
                    message = cast(str, response["message"])
        headers = {key.lower(): value for key, value in exc.headers.items()} if exc.headers else {}
        raise BandToolsAPIError(
            exc.code, message, response, headers.get("location"), headers.get("retry-after")
        ) from exc

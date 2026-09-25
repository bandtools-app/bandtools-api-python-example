from __future__ import annotations

import json
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.request import Request

from bandtools_client import BandToolsAPIError, BandToolsClient, BandToolsConnectionError


class FakeHeaders(dict[str, str]):
    def items(self):  # type: ignore[override]
        return super().items()


class FakeResponse:
    def __init__(
        self,
        status: int = 200,
        body: bytes = b'{"data": {"id": "acct_123"}}',
        headers: dict[str, str] | None = None,
    ) -> None:
        self.status = status
        self._body = body
        self.headers = FakeHeaders(headers or {"Content-Type": "application/json"})

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> FakeResponse:
        return self

    def __exit__(self, *_args: object) -> None:
        return None


class FakeOpener:
    def __init__(self, response: FakeResponse | Exception | None = None) -> None:
        self.response = response or FakeResponse()
        self.requests: list[Request] = []
        self.timeouts: list[float] = []

    def open(self, request: Request, timeout: float) -> FakeResponse:
        self.requests.append(request)
        self.timeouts.append(timeout)
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


class BandToolsClientTests(unittest.TestCase):
    def client(self, response: FakeResponse | Exception | None = None) -> BandToolsClient:
        client = BandToolsClient("test-token", base_url="https://example.test/api/v1", timeout=12.5)
        client._opener = FakeOpener(response)  # type: ignore[attr-defined]
        return client

    def last_request(self, client: BandToolsClient) -> Request:
        return client._opener.requests[-1]  # type: ignore[attr-defined]

    def test_client_can_be_created_from_environment_with_custom_api_url(self) -> None:
        with patch.dict(
            "os.environ",
            {
                "BANDTOOLS_API_TOKEN": "env-token",
                "BANDTOOLS_API_URL": "https://sandbox.example.test/api/v1",
            },
            clear=True,
        ):
            client = BandToolsClient.from_environment(timeout=5.0)
        client._opener = FakeOpener()  # type: ignore[attr-defined]

        client.account.get()

        request = self.last_request(client)
        self.assertEqual(request.full_url, "https://sandbox.example.test/api/v1/account")
        self.assertEqual(request.headers["Authorization"], "Bearer env-token")
        self.assertEqual(client._opener.timeouts, [5.0])  # type: ignore[attr-defined]

    def test_client_from_environment_defaults_to_production_api_url(self) -> None:
        with patch.dict("os.environ", {"BANDTOOLS_API_TOKEN": "env-token"}, clear=True):
            client = BandToolsClient.from_environment()
        client._opener = FakeOpener()  # type: ignore[attr-defined]

        client.account.get()

        self.assertEqual(
            self.last_request(client).full_url,
            "https://bandtools.app/api/v1/account",
        )

    def test_account_response_includes_social_links_and_plan_features(self) -> None:
        body = json.dumps(
            {
                "data": {
                    "id": "acct_123",
                    "social_links": {
                        "bandcamp": "https://testuser.bandcamp.com",
                        "instagram": "https://instagram.com/testuser",
                    },
                    "features": {
                        "automatic_newsletters": True,
                        "duplicate_newsletter": True,
                        "subscriber_limit": 1000,
                        "unlimited_newsletters": True,
                    },
                }
            }
        ).encode()
        client = self.client(FakeResponse(body=body))

        result = client.account.get()

        self.assertTrue(result["data"]["features"]["automatic_newsletters"])
        self.assertEqual(result["data"]["features"]["subscriber_limit"], 1000)
        self.assertEqual(
            result["data"]["social_links"],
            {
                "bandcamp": "https://testuser.bandcamp.com",
                "instagram": "https://instagram.com/testuser",
            },
        )
        self.assertEqual(self.last_request(client).full_url, "https://example.test/api/v1/account")

    def test_account_social_profile_links_are_updated_through_account_envelope(self) -> None:
        body = json.dumps(
            {
                "data": {
                    "id": "acct_123",
                    "social_links": {
                        "bandcamp": "https://testuser.bandcamp.com",
                        "bluesky": "https://bsky.app/profile/testuser.bsky.social",
                    },
                }
            }
        ).encode()
        client = self.client(FakeResponse(body=body))

        result = client.account.update_social_links(
            {
                "bandcamp": "https://testuser.bandcamp.com",
                "bluesky": "https://bsky.app/profile/testuser.bsky.social",
                "x": None,
            }
        )

        request = self.last_request(client)
        self.assertEqual(request.get_method(), "PATCH")
        self.assertEqual(request.full_url, "https://example.test/api/v1/account")
        self.assertEqual(
            json.loads(request.data.decode("utf-8")),
            {
                "account": {
                    "social_links": {
                        "bandcamp": "https://testuser.bandcamp.com",
                        "bluesky": "https://bsky.app/profile/testuser.bsky.social",
                        "x": None,
                    }
                }
            },
        )
        self.assertEqual(
            result["data"]["social_links"]["bluesky"],
            "https://bsky.app/profile/testuser.bsky.social",
        )

    def test_get_request_adds_auth_headers_and_query_params(self) -> None:
        client = self.client()

        result = client.subscribers.list(page=2, per_page=50, sort="email_desc")

        request = self.last_request(client)
        self.assertEqual(result, {"data": {"id": "acct_123"}})
        self.assertEqual(request.get_method(), "GET")
        self.assertEqual(
            request.full_url,
            "https://example.test/api/v1/subscribers?page=2&per_page=50&sort=email_desc",
        )
        self.assertEqual(request.headers["Authorization"], "Bearer test-token")
        self.assertEqual(request.headers["Accept"], "application/json")

    def test_json_request_encodes_body(self) -> None:
        client = self.client(FakeResponse(status=201, body=b'{"data": {"id": "sub_123"}}'))

        result = client.subscribers.add("fan@example.com")

        request = self.last_request(client)
        self.assertEqual(result, {"data": {"id": "sub_123"}})
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(request.headers["Content-type"], "application/json")
        self.assertEqual(
            json.loads(request.data.decode("utf-8")),
            {"email_address": "fan@example.com"},
        )

    def test_delete_returns_none_for_204(self) -> None:
        client = self.client(FakeResponse(status=204, body=b""))

        result = client.subscribers.delete("sub_123")

        self.assertIsNone(result)
        self.assertEqual(self.last_request(client).get_method(), "DELETE")

    def test_binary_response_is_returned_as_bytes(self) -> None:
        image = b"\x89PNG\r\n"
        client = self.client(FakeResponse(body=image, headers={"Content-Type": "image/png"}))

        result = client.account.download_picture()

        self.assertEqual(result, image)

    def test_multipart_upload_sets_content_type_and_body(self) -> None:
        client = self.client(FakeResponse(status=201, body=b'{"data": {"id": "att_123"}}'))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cover.jpg"
            path.write_bytes(b"image-bytes")

            result = client.newsletters.upload_attachment(path)

        request = self.last_request(client)
        self.assertEqual(result, {"data": {"id": "att_123"}})
        self.assertEqual(request.get_method(), "POST")
        self.assertIn("multipart/form-data; boundary=", request.headers["Content-type"])
        self.assertIn(b'name="file"; filename="cover.jpg"', request.data)
        self.assertIn(b"Content-Type: image/jpeg", request.data)
        self.assertIn(b"image-bytes", request.data)
        self.assertEqual(client._opener.timeouts[-1], 120.0)  # type: ignore[attr-defined]

    def test_attachment_uploads_use_api_supported_content_types(self) -> None:
        client = self.client(FakeResponse(status=201, body=b'{"data": {"id": "att_123"}}'))
        content_types = {
            ".pdf": "application/pdf",
            ".m4a": "audio/mp4",
            ".mp3": "audio/mpeg",
            ".mp4": "video/mp4",
            ".mpeg": "video/mpeg",
        }

        with tempfile.TemporaryDirectory() as directory:
            for extension, content_type in content_types.items():
                path = Path(directory) / f"attachment{extension}"
                path.write_bytes(b"attachment-bytes")
                client.newsletters.upload_attachment(path)

                request = self.last_request(client)
                self.assertIn(f"Content-Type: {content_type}".encode(), request.data)

    def test_attachment_upload_allows_an_explicit_content_type_override(self) -> None:
        client = self.client(FakeResponse(status=201, body=b'{"data": {"id": "att_123"}}'))

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "track.bin"
            path.write_bytes(b"audio-bytes")
            client.newsletters.upload_attachment(path, content_type="audio/mp4")

        request = self.last_request(client)
        self.assertIn(b"Content-Type: audio/mp4", request.data)

    def test_newsletter_updates_pass_collaborator_lock_versions(self) -> None:
        client = self.client()

        client.newsletters.update(
            "nws_123",
            {"subject": "Updated subject", "lock_version": 7},
        )

        request = self.last_request(client)
        self.assertEqual(request.get_method(), "PATCH")
        self.assertEqual(
            json.loads(request.data.decode("utf-8")),
            {"subject": "Updated subject", "lock_version": 7},
        )

    def test_newsletter_archive_and_duplicate_operations_use_schema_paths(self) -> None:
        client = self.client()

        client.newsletters.add_to_archive("nws_123")
        client.newsletters.remove_from_archive("nws_123")
        client.newsletters.duplicate("nws_123")

        requests = client._opener.requests[-3:]  # type: ignore[attr-defined]
        self.assertEqual(requests[0].get_method(), "POST")
        self.assertEqual(
            requests[0].full_url,
            "https://example.test/api/v1/newsletters/nws_123/archive",
        )
        self.assertEqual(requests[1].get_method(), "DELETE")
        self.assertEqual(
            requests[1].full_url,
            "https://example.test/api/v1/newsletters/nws_123/archive",
        )
        self.assertEqual(requests[2].get_method(), "POST")
        self.assertEqual(
            requests[2].full_url,
            "https://example.test/api/v1/newsletters/nws_123/duplicate",
        )

    def test_newsletter_send_to_new_subscribers_uses_schema_path(self) -> None:
        client = self.client(FakeResponse(status=202, body=b'{"data": {"status": "queued"}}'))

        result = client.newsletters.send_to_new_subscribers("nws_123")

        request = self.last_request(client)
        self.assertEqual(result, {"data": {"status": "queued"}})
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(
            request.full_url,
            "https://example.test/api/v1/newsletters/nws_123/send-to-new-subscribers",
        )

    def test_newsletter_schedule_uses_scheduled_for_request_field(self) -> None:
        client = self.client(FakeResponse(status=202, body=b'{"data": {"id": "nws_123"}}'))

        client.newsletters.schedule("nws_123", "2026-06-01T10:00:00Z")

        request = self.last_request(client)
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(
            request.full_url,
            "https://example.test/api/v1/newsletters/nws_123/schedule",
        )
        self.assertEqual(
            json.loads(request.data.decode("utf-8")),
            {"scheduled_for": "2026-06-01T10:00:00Z"},
        )

    def test_api_error_uses_error_message_from_json_response(self) -> None:
        body = json.dumps({"error": {"message": "Email address is invalid"}}).encode()
        error = HTTPError(
            "https://example.test",
            422,
            "Unprocessable Entity",
            {"Content-Type": "application/json"},
            BytesIO(body),
        )
        client = self.client(error)

        with self.assertRaises(BandToolsAPIError) as context:
            client.subscribers.add("not-an-email")

        self.assertEqual(context.exception.status_code, 422)
        self.assertEqual(context.exception.message, "Email address is invalid")
        self.assertEqual(
            context.exception.response,
            {"error": {"message": "Email address is invalid"}},
        )

    def test_connection_errors_are_wrapped(self) -> None:
        client = self.client(URLError("network down"))

        with self.assertRaises(BandToolsConnectionError):
            client.account.get()

    def test_invalid_page_design_slug_is_rejected_before_request(self) -> None:
        client = self.client()

        with self.assertRaises(ValueError):
            client.account.get_page_design("landing")

        self.assertEqual(client._opener.requests, [])  # type: ignore[attr-defined]


if __name__ == "__main__":
    unittest.main()

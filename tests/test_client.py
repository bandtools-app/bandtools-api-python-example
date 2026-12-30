from __future__ import annotations

import json
import tempfile
import unittest
from email.message import Message
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit
from urllib.request import HTTPSHandler, Request, addinfourl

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

    def test_media_list_preserves_properties_and_sends_repeated_tags(self) -> None:
        body = {
            "data": [{"id": "med_1", "frame_rate": 29.97}],
            "meta": {"pagination": {"unknown_tags": ["press & radio"]}},
        }
        client = self.client(FakeResponse(body=json.dumps(body).encode()))

        self.assertEqual(client.media_library.list(
            page=2, per_page=5, status="removed", media_type="video",
            sort="size_desc", tags=["live", "press & radio"],
        ), body)
        url = urlsplit(self.last_request(client).full_url)
        self.assertEqual(url.path, "/api/v1/media-library")
        self.assertEqual(parse_qs(url.query), {
            "page": ["2"], "per_page": ["5"], "status": ["removed"],
            "type": ["video"], "sort": ["size_desc"], "tags[]": ["live", "press & radio"],
        })

    def test_media_upload_and_enrolment_return_status_and_location(self) -> None:
        location = "https://example.test/api/v1/media-library/med_1"
        body = {"data": {"id": "med_1", "state": "processing"}}
        client = self.client(FakeResponse(
            202, json.dumps(body).encode(),
            {"Content-Type": "application/json", "Location": location},
        ))
        with tempfile.TemporaryDirectory() as directory:
            upload = Path(directory) / "track.bin"
            upload.write_bytes(b"\xff")
            result = client.media_library.upload(
                upload, tags=["live", "café"], mode="batch", content_type="audio/mp4"
            )
        self.assertEqual((result.status_code, result.location, result.body), (202, location, body))
        request = self.last_request(client)
        self.assertEqual((request.get_method(), urlsplit(request.full_url).path),
                         ("POST", "/api/v1/media-library"))
        self.assertIn(b'name="file"; filename="track.bin"', request.data)
        self.assertIn(b"Content-Type: audio/mp4\r\n\r\n\xff", request.data)
        self.assertIn(b'name="tags[]"\r\n\r\nlive', request.data)
        self.assertIn('name="tags[]"\r\n\r\ncafé'.encode(), request.data)
        self.assertIn(b'name="mode"\r\n\r\nbatch', request.data)

        self.assertEqual(client.media_library.enrol("att_1", tags=["press"], mode="batch"), result)
        request = self.last_request(client)
        self.assertEqual((request.get_method(), urlsplit(request.full_url).path),
                         ("POST", "/api/v1/media-library"))
        self.assertEqual(json.loads(request.data), {
            "attachment_id": "att_1", "tags": ["press"], "mode": "batch",
        })
        self.assertEqual(client._opener.timeouts, [120.0, 120.0])  # type: ignore[attr-defined]

    def test_media_item_and_deletion_methods_use_the_documented_routes(self) -> None:
        location = "https://example.test/api/v1/media-library/deletions/mpr_1"
        client = self.client(FakeResponse(
            202, b'{"data":{"id":"mpr_1","state":"queued"}}',
            {"Content-Type": "application/json", "location": location},
        ))
        media = client.media_library
        media.get("med_1")
        media.update_tags("med_1", tags=[], lock_version=0)
        media.restore("med_1")
        deletion = media.purge("med_1")
        self.assertEqual((deletion.status_code, deletion.location), (202, location))
        self.assertEqual(deletion.body["data"]["id"], "mpr_1")
        media.get_deletion("mpr_1")
        media.list_tags()
        media.storage()
        requests = client._opener.requests  # type: ignore[attr-defined]
        self.assertEqual([(r.get_method(), urlsplit(r.full_url).path) for r in requests], [
            ("GET", "/api/v1/media-library/med_1"),
            ("PATCH", "/api/v1/media-library/med_1"),
            ("POST", "/api/v1/media-library/med_1/restore"),
            ("POST", "/api/v1/media-library/med_1/purge"),
            ("GET", "/api/v1/media-library/deletions/mpr_1"),
            ("GET", "/api/v1/media-library/tags"),
            ("GET", "/api/v1/media-library/storage"),
        ])
        self.assertEqual(json.loads(requests[1].data), {"tags": [], "lock_version": 0})

        client = self.client(FakeResponse(204, b""))
        self.assertIsNone(client.media_library.remove("med_1"))
        request = self.last_request(client)
        self.assertEqual((request.get_method(), urlsplit(request.full_url).path),
                         ("DELETE", "/api/v1/media-library/med_1"))

    def test_media_download_does_not_follow_storage_redirect(self) -> None:
        url = "https://example.test/api/v1/media-library/med_1/download"
        location = "https://storage.example.test/signed"
        headers = Message()
        headers["Location"] = location
        response = addinfourl(BytesIO(b""), headers, url, 302)
        response.msg = "Found"

        with patch.object(HTTPSHandler, "https_open", return_value=response) as https_open:
            client = BandToolsClient("test-token", base_url="https://example.test/api/v1")
            self.assertEqual(client.media_library.download_url("med_1"), location)

        self.assertEqual(https_open.call_count, 1)
        request = https_open.call_args.args[0]
        self.assertEqual(request.full_url, url)
        self.assertEqual(request.get_header("Authorization"), "Bearer test-token")

    def test_api_errors_preserve_codes_and_media_recovery_headers(self) -> None:
        url = "https://example.test/api/v1/media-library"
        location = f"{url}/med_1"
        headers = Message()
        headers["Location"] = location
        headers["Retry-After"] = "5"
        body = BytesIO(b'{"error":{"code":"storage_unavailable","message":"Retry later"}}')
        client = self.client(HTTPError(url, 503, "Unavailable", headers, body))

        with self.assertRaises(BandToolsAPIError) as raised:
            client.media_library.enrol("att_1")

        error = raised.exception
        self.assertEqual(error.status_code, 503)
        self.assertEqual(error.code, "storage_unavailable")
        self.assertEqual(error.location, location)
        self.assertEqual(error.retry_after, "5")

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

    def test_permanent_account_id_is_returned_separately_from_username(self) -> None:
        account_id = "acct_3f9c1b7e2a5d4c8096e1f0a7b2d43c58"
        body = json.dumps(
            {"data": {"id": "newname", "account_id": account_id, "username": "newname"}}
        )
        client = self.client(FakeResponse(body=body.encode()))

        data = client.account.get()["data"]

        self.assertEqual(data["account_id"], account_id)
        self.assertEqual(data["id"], data["username"])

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

    def calls(self, client: BandToolsClient) -> list[tuple[str, str]]:
        summary = []
        for request in client._opener.requests:  # type: ignore[attr-defined]
            url = urlsplit(request.full_url)
            path = f"{url.path}?{url.query}" if url.query else url.path
            summary.append((request.get_method(), path))
        return summary

    def test_subscriber_search_deliveries_and_activity_use_query_params(self) -> None:
        client = self.client()

        client.subscribers.list(per_page=10, q="fan@")
        client.subscribers.list_deliveries("sub_1", page=2, per_page=5, sort="sent_asc")
        client.subscribers.list_activity(page=3, action="Unsubscribed")

        self.assertEqual(self.calls(client), [
            ("GET", "/api/v1/subscribers?per_page=10&q=fan%40"),
            ("GET", "/api/v1/subscribers/sub_1/deliveries?page=2&per_page=5&sort=sent_asc"),
            ("GET", "/api/v1/subscribers/activity?page=3&action=Unsubscribed"),
        ])

    def test_subscriber_export_returns_json_rows_or_csv_text(self) -> None:
        rows = [{"email_address": "fan@example.com", "subscribe_date": "2026-12-01T10:00:00Z"}]
        client = self.client(FakeResponse(body=json.dumps(rows).encode()))
        self.assertEqual(client.subscribers.export(), rows)

        csv = "email_address,subscribe_date\nfan@example.com,2026-12-01\n"
        csv_response = FakeResponse(body=csv.encode(), headers={"Content-Type": "text/csv"})
        csv_client = self.client(csv_response)
        self.assertEqual(csv_client.subscribers.export(format="csv"), csv)

        self.assertEqual(self.calls(client), [("GET", "/api/v1/subscribers/export?format=json")])
        self.assertEqual(self.calls(csv_client), [("GET", "/api/v1/subscribers/export?format=csv")])

    def test_subscriber_export_rate_limit_raises_api_error_with_retry_after(self) -> None:
        headers = Message()
        headers["Retry-After"] = "3600"
        body = BytesIO(b'{"error":{"code":"rate_limited","message":"Too many exports"}}')
        url = "https://example.test/api/v1/subscribers/export"
        client = self.client(HTTPError(url, 429, "Too Many Requests", headers, body))

        with self.assertRaises(BandToolsAPIError) as raised:
            client.subscribers.export()

        self.assertEqual(raised.exception.status_code, 429)
        self.assertEqual(raised.exception.retry_after, "3600")

    def test_add_subscriber_at_confirmation_limit_raises_api_error_with_retry_after(self) -> None:
        headers = Message()
        headers["Retry-After"] = "3600"
        body = BytesIO(
            b'{"error":{"code":"confirmation_limit_reached",'
            b'"message":"Confirmation email limit reached for this address.","details":[]}}'
        )
        url = "https://example.test/api/v1/subscribers"
        client = self.client(HTTPError(url, 429, "Too Many Requests", headers, body))

        with self.assertRaises(BandToolsAPIError) as raised:
            client.subscribers.add("fan@example.com")

        self.assertEqual(raised.exception.status_code, 429)
        self.assertEqual(raised.exception.code, "confirmation_limit_reached")
        self.assertEqual(raised.exception.retry_after, "3600")
        self.assertEqual(self.calls(client), [("POST", "/api/v1/subscribers")])

    def test_account_usage_sharing_send_to_and_previews_use_documented_routes(self) -> None:
        client = self.client(FakeResponse(body=b'{"data": {"html": "<p>Preview</p>"}}'))

        client.account.get_usage()
        client.account.get_share()
        client.account.get_send_to_settings()
        client.account.update_send_to_settings({"send_to_settings": {"send_to_public": True}})
        client.account.regenerate_send_to_address()
        self.assertEqual(
            client.account.preview_page_design(
                "archive", {"archive_page": {"content": "<p>Hi</p>"}}
            ),
            {"data": {"html": "<p>Preview</p>"}},
        )
        client.account.preview_confirmation_email({"confirmation_email": {"subject": "Confirm"}})

        self.assertEqual(self.calls(client), [
            ("GET", "/api/v1/account/usage"),
            ("GET", "/api/v1/account/share"),
            ("GET", "/api/v1/account/send-to-settings"),
            ("PATCH", "/api/v1/account/send-to-settings"),
            ("POST", "/api/v1/account/send-to-settings/regenerate"),
            ("POST", "/api/v1/account/archive-page/preview"),
            ("POST", "/api/v1/account/confirmation-email/preview"),
        ])
        requests = client._opener.requests  # type: ignore[attr-defined]
        self.assertEqual(
            json.loads(requests[3].data), {"send_to_settings": {"send_to_public": True}}
        )
        self.assertEqual(json.loads(requests[5].data), {"archive_page": {"content": "<p>Hi</p>"}})
        self.assertEqual(
            json.loads(requests[6].data), {"confirmation_email": {"subject": "Confirm"}}
        )
        with self.assertRaises(ValueError):
            client.account.preview_page_design("landing", {})

    def test_newsletter_filters_review_actions_deliveries_and_previews(self) -> None:
        client = self.client(FakeResponse(body=b'{"data": {"removed": 2}}'))

        client.newsletters.list(status="sent", per_page=1, archived=True)
        client.newsletters.list(status="held", open_review=True)
        client.newsletters.list(status="draft", sort="updated_desc")
        self.assertEqual(client.newsletters.delete_all_drafts(), {"data": {"removed": 2}})
        client.newsletters.render_preview({"subject": "Hello", "message": "<p>Hi</p>"})
        client.newsletters.appeal("nws_1")
        client.newsletters.withdraw("nws_1")
        client.newsletters.list_deliveries("nws_1", page=2, filter="permanent_fail", q="example")
        client.newsletters.resend_collaborator_invitation("nws_1", 7)

        self.assertEqual(self.calls(client), [
            ("GET", "/api/v1/newsletters?per_page=1&status=sent&archived=true"),
            ("GET", "/api/v1/newsletters?status=held&open_review=true"),
            ("GET", "/api/v1/newsletters?status=draft&sort=updated_desc"),
            ("DELETE", "/api/v1/newsletters?status=draft&confirm=true"),
            ("POST", "/api/v1/newsletters/rendered-preview"),
            ("POST", "/api/v1/newsletters/nws_1/appeal"),
            ("POST", "/api/v1/newsletters/nws_1/withdraw"),
            ("GET", "/api/v1/newsletters/nws_1/deliveries?page=2&filter=permanent_fail&q=example"),
            ("POST", "/api/v1/newsletters/nws_1/collaborators/7/resend"),
        ])
        requests = client._opener.requests  # type: ignore[attr-defined]
        self.assertEqual(json.loads(requests[4].data), {"subject": "Hello", "message": "<p>Hi</p>"})

    def test_newsletter_appeal_conflict_raises_api_error(self) -> None:
        body = BytesIO(b'{"error":{"code":"conflict","message":"The appeal window has closed"}}')
        url = "https://example.test/api/v1/newsletters/nws_1/appeal"
        client = self.client(HTTPError(url, 409, "Conflict", Message(), body))

        with self.assertRaises(BandToolsAPIError) as raised:
            client.newsletters.appeal("nws_1")

        self.assertEqual(raised.exception.status_code, 409)
        self.assertEqual(raised.exception.message, "The appeal window has closed")

    def test_media_untagged_filter_and_duplicate_lookup(self) -> None:
        body = {"data": {"matches": [{"id": "med_1", "filename": "a.png", "removed": False}, None]}}
        client = self.client(FakeResponse(body=json.dumps(body).encode()))
        files = [
            {"checksum": "rL0Y20zC+Fzt72VPzMSk2A==", "byte_size": 3, "content_type": "image/png"},
            {"checksum": "CY9rzUYh03PK3k6DJie09g==", "byte_size": 4, "content_type": "audio/mpeg"},
        ]

        client.media_library.list(untagged=True)
        self.assertEqual(client.media_library.find_duplicates(files), body)  # type: ignore[arg-type]

        self.assertEqual(self.calls(client), [
            ("GET", "/api/v1/media-library?untagged=1"),
            ("POST", "/api/v1/media-library/duplicates"),
        ])
        requests = client._opener.requests  # type: ignore[attr-defined]
        self.assertEqual(json.loads(requests[1].data), {"files": files})

    def test_media_thumbnail_returns_bytes(self) -> None:
        client = self.client(FakeResponse(body=b"RIFF", headers={"Content-Type": "image/webp"}))

        self.assertEqual(client.media_library.thumbnail("med_1"), b"RIFF")
        self.assertEqual(self.calls(client), [("GET", "/api/v1/media-library/med_1/thumbnail")])

    def test_media_preview_does_not_follow_storage_redirect(self) -> None:
        url = "https://example.test/api/v1/media-library/med_1/preview"
        location = "https://storage.example.test/preview"
        headers = Message()
        headers["Location"] = location
        response = addinfourl(BytesIO(b""), headers, url, 302)
        response.msg = "Found"

        with patch.object(HTTPSHandler, "https_open", return_value=response) as https_open:
            client = BandToolsClient("test-token", base_url="https://example.test/api/v1")
            self.assertEqual(client.media_library.preview_url("med_1"), location)

        self.assertEqual(https_open.call_count, 1)
        self.assertEqual(https_open.call_args.args[0].full_url, url)

    def test_bulk_deletion_posts_chosen_subscriber_and_draft_ids(self) -> None:
        body = {"data": {"removed": 1, "skipped": ["nws_sent"], "not_found": ["nws_gone"]}}
        client = self.client(FakeResponse(body=json.dumps(body).encode()))

        client.subscribers.bulk_delete(("hash_1", "hash_2"))
        self.assertEqual(client.newsletters.bulk_delete(["nws_1", "nws_sent", "nws_gone"]), body)

        self.assertEqual(self.calls(client), [
            ("POST", "/api/v1/subscribers/bulk-delete"),
            ("POST", "/api/v1/newsletters/bulk-delete"),
        ])
        requests = client._opener.requests  # type: ignore[attr-defined]
        self.assertEqual(json.loads(requests[0].data), {"ids": ["hash_1", "hash_2"]})
        self.assertEqual(
            json.loads(requests[1].data), {"ids": ["nws_1", "nws_sent", "nws_gone"]}
        )

    def test_draft_deletion_returns_drafts_someone_else_is_editing(self) -> None:
        locked = [{"id": "nws_locked", "subject": "Tour diary"}]
        all_body = {"data": {"removed": 2, "locked": locked}}
        chosen_body = {
            "data": {"removed": 1, "skipped": ["nws_locked"], "locked": locked, "not_found": []}
        }

        client = self.client(FakeResponse(body=json.dumps(all_body).encode()))
        self.assertEqual(client.newsletters.delete_all_drafts(), all_body)

        client = self.client(FakeResponse(body=json.dumps(chosen_body).encode()))
        self.assertEqual(client.newsletters.bulk_delete(["nws_1", "nws_locked"]), chosen_body)

    def test_deleting_draft_someone_else_is_editing_raises_api_error(self) -> None:
        body = BytesIO(
            b'{"error":{"code":"locked","message":"Someone else is editing this draft."}}'
        )
        url = "https://example.test/api/v1/newsletters/nws_locked"
        client = self.client(HTTPError(url, 409, "Conflict", Message(), body))

        with self.assertRaises(BandToolsAPIError) as raised:
            client.newsletters.delete("nws_locked")

        self.assertEqual(raised.exception.status_code, 409)
        self.assertEqual(raised.exception.code, "locked")
        self.assertEqual(self.calls(client), [("DELETE", "/api/v1/newsletters/nws_locked")])

    def test_completed_import_reports_rows_left_out_at_subscriber_limit(self) -> None:
        body = {
            "data": {
                "id": "imp_1",
                "status": "completed",
                "skipped_count": 1,
                "left_out_rows_count": 12,
            }
        }
        client = self.client(FakeResponse(body=json.dumps(body).encode()))

        self.assertEqual(client.subscribers.get_import("imp_1"), body)

    def test_bulk_deletion_validation_error_raises_api_error(self) -> None:
        body = BytesIO(
            b'{"error":{"code":"validation_failed","message":"Provide between 1 and 500 ids"}}'
        )
        url = "https://example.test/api/v1/subscribers/bulk-delete"
        client = self.client(HTTPError(url, 422, "Unprocessable Entity", Message(), body))

        with self.assertRaises(BandToolsAPIError) as raised:
            client.subscribers.bulk_delete([])

        self.assertEqual(raised.exception.status_code, 422)
        self.assertEqual(raised.exception.message, "Provide between 1 and 500 ids")

    def test_newsletter_create_sends_idempotency_key_only_when_given(self) -> None:
        body = {"data": {"id": "nws_1", "subject": "Spring tour dates"}}
        client = self.client(FakeResponse(status=201, body=json.dumps(body).encode()))

        client.newsletters.create({"subject": "Spring tour dates"})
        self.assertEqual(
            client.newsletters.create(
                {"subject": "Spring tour dates"}, idempotency_key="tour-2027-spring"
            ),
            body,
        )

        self.assertEqual(self.calls(client), [
            ("POST", "/api/v1/newsletters"),
            ("POST", "/api/v1/newsletters"),
        ])
        requests = client._opener.requests  # type: ignore[attr-defined]
        self.assertIsNone(requests[0].get_header("Idempotency-key"))
        self.assertEqual(requests[1].get_header("Idempotency-key"), "tour-2027-spring")
        self.assertEqual(requests[1].get_header("Authorization"), "Bearer test-token")
        self.assertEqual(json.loads(requests[1].data), {"subject": "Spring tour dates"})

    def test_replayed_newsletter_create_returns_existing_newsletter(self) -> None:
        body = {"data": {"id": "nws_1", "subject": "Spring tour dates"}}
        headers = {"Content-Type": "application/json", "Idempotent-Replayed": "true"}
        client = self.client(FakeResponse(body=json.dumps(body).encode(), headers=headers))

        self.assertEqual(
            client.newsletters.create(
                {"subject": "Spring tour dates"}, idempotency_key="tour-2027-spring"
            ),
            body,
        )

    def test_reused_idempotency_key_raises_api_error(self) -> None:
        error_body = {
            "error": {
                "code": "validation_failed",
                "message": "Idempotency-Key was already used with a different request",
                "details": [{"field": "Idempotency-Key", "code": "key_reused"}],
            }
        }
        error = HTTPError(
            "https://example.test/api/v1/newsletters",
            422,
            "Unprocessable Entity",
            {"Content-Type": "application/json"},
            BytesIO(json.dumps(error_body).encode()),
        )
        client = self.client(error)

        with self.assertRaises(BandToolsAPIError) as raised:
            client.newsletters.create({"subject": "Different"}, idempotency_key="tour-2027-spring")

        self.assertEqual(raised.exception.status_code, 422)
        self.assertEqual(raised.exception.code, "validation_failed")
        self.assertEqual(raised.exception.response, error_body)

    def test_permanent_newsletter_ids_are_sent_exactly_as_returned(self) -> None:
        newsletter_id = "NL_7f476d6ca03e42afb91b7e6cca82a04a"
        body = json.dumps({"data": {"id": newsletter_id, "subject": "Renamed", "lock": None}})
        client = self.client(FakeResponse(body=body.encode()))

        renamed = client.newsletters.update(newsletter_id, {"subject": "Renamed"})
        client.newsletters.get(renamed["data"]["id"])
        client.newsletters.list_collaborators(newsletter_id)
        client.newsletters.refresh_lock(newsletter_id)
        client.newsletters.bulk_delete([newsletter_id])

        path = f"/api/v1/newsletters/{newsletter_id}"
        self.assertEqual(
            self.calls(client),
            [
                ("PATCH", path),
                ("GET", path),
                ("GET", f"{path}/collaborators"),
                ("PATCH", f"{path}/lock/heartbeat"),
                ("POST", "/api/v1/newsletters/bulk-delete"),
            ],
        )
        requests = client._opener.requests  # type: ignore[attr-defined]
        self.assertEqual(json.loads(requests[4].data), {"ids": [newsletter_id]})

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

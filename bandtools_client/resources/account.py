"""Account, settings, theme, page design, and confirmation email resources."""

from __future__ import annotations

from pathlib import Path

from bandtools_client.transport import FileUpload, Transport
from bandtools_client.types import JsonObject, SocialLinks


class AccountResource:
    """Operations for account profile, settings, page design, and themes."""

    def __init__(self, transport: Transport) -> None:
        """Create an account resource bound to the shared transport."""

        self._transport = transport

    def get(self) -> JsonObject:
        """Return the authenticated BandTools account."""

        return self._transport.request_json("GET", "/account")

    def update(self, data: JsonObject) -> JsonObject:
        """Update account profile fields and return the updated account."""

        return self._transport.request_json("PATCH", "/account", json_body=data)

    def update_social_links(self, social_links: SocialLinks) -> JsonObject:
        """Update account social profile links and return the updated account.

        Omit a platform to leave it unchanged. Pass ``None`` or an empty string
        to clear an existing profile link.
        """

        return self.update({"account": {"social_links": dict(social_links)}})

    def download_picture(self) -> bytes:
        """Download the account profile picture as raw bytes."""

        return self._transport.request_bytes("GET", "/account/picture")

    def upload_picture(self, image_path: str | Path) -> JsonObject:
        """Upload or replace the account profile picture from a local file."""

        return self._transport.request_json(
            "PUT",
            "/account/picture",
            file_upload=FileUpload("file", Path(image_path)),
        )

    def delete_picture(self) -> None:
        """Remove the account profile picture."""

        self._transport.request_none("DELETE", "/account/picture")

    def get_usage(self) -> JsonObject:
        """Return plan usage and limits."""

        return self._transport.request_json("GET", "/account/usage")

    def get_share(self) -> JsonObject:
        """Return the public subscribe URL and embeddable form HTML."""

        return self._transport.request_json("GET", "/account/share")

    def get_send_to_settings(self) -> JsonObject:
        """Return the private SendTo address and its options."""

        return self._transport.request_json("GET", "/account/send-to-settings")

    def update_send_to_settings(self, data: JsonObject) -> JsonObject:
        """Update SendTo options wrapped in ``send_to_settings``."""

        return self._transport.request_json("PATCH", "/account/send-to-settings", json_body=data)

    def regenerate_send_to_address(self) -> JsonObject:
        """Replace the private SendTo address and return the updated settings."""

        return self._transport.request_json("POST", "/account/send-to-settings/regenerate")

    def get_settings(self) -> JsonObject:
        """Return BandTools dashboard app settings."""

        return self._transport.request_json("GET", "/account/settings")

    def update_settings(self, data: JsonObject) -> JsonObject:
        """Update BandTools dashboard app settings."""

        return self._transport.request_json("PATCH", "/account/settings", json_body=data)

    def get_newsletter_settings(self) -> JsonObject:
        """Return newsletter name, description, and notification preferences."""

        return self._transport.request_json("GET", "/account/newsletter-settings")

    def update_newsletter_settings(self, data: JsonObject) -> JsonObject:
        """Update newsletter settings and return the API response."""

        return self._transport.request_json("PATCH", "/account/newsletter-settings", json_body=data)

    def list_themes(self) -> JsonObject:
        """Return reusable page themes for subscriber-facing pages."""

        return self._transport.request_json("GET", "/account/themes")

    def create_theme(self, data: JsonObject) -> JsonObject:
        """Create a reusable page theme."""

        return self._transport.request_json("POST", "/account/themes", json_body=data)

    def get_theme(self, theme_id: str) -> JsonObject:
        """Return one page theme by theme ID."""

        return self._transport.request_json("GET", f"/account/themes/{theme_id}")

    def update_theme(self, theme_id: str, data: JsonObject) -> JsonObject:
        """Update one page theme by theme ID."""

        return self._transport.request_json("PATCH", f"/account/themes/{theme_id}", json_body=data)

    def delete_theme(self, theme_id: str) -> None:
        """Delete one page theme by theme ID."""

        self._transport.request_none("DELETE", f"/account/themes/{theme_id}")

    def get_page_design(self, page: str) -> JsonObject:
        """Return a subscriber-facing page design.

        Args:
            page: One of ``archive``, ``subscribe``, ``confirmation``, or
                ``unsubscribe``.
        """

        return self._transport.request_json("GET", f"/account/{self._page_slug(page)}-page")

    def update_page_design(self, page: str, data: JsonObject) -> JsonObject:
        """Update a subscriber-facing page design."""

        return self._transport.request_json(
            "PATCH",
            f"/account/{self._page_slug(page)}-page",
            json_body=data,
        )

    def preview_page_design(self, page: str, data: JsonObject) -> JsonObject:
        """Render unsaved page design changes and return the HTML in ``data.html``."""

        return self._transport.request_json(
            "POST",
            f"/account/{self._page_slug(page)}-page/preview",
            json_body=data,
        )

    def upload_page_background_image(self, page: str, image_path: str | Path) -> None:
        """Upload a background image for a subscriber-facing page."""

        self._transport.request_none(
            "PUT",
            f"/account/{self._page_slug(page)}-page/background-image",
            file_upload=FileUpload("file", Path(image_path)),
        )

    def delete_page_background_image(self, page: str) -> None:
        """Remove the background image from a subscriber-facing page."""

        self._transport.request_none(
            "DELETE",
            f"/account/{self._page_slug(page)}-page/background-image",
        )

    def get_confirmation_email(self) -> JsonObject:
        """Return the double opt-in confirmation email settings."""

        return self._transport.request_json("GET", "/account/confirmation-email")

    def update_confirmation_email(self, data: JsonObject) -> JsonObject:
        """Update the double opt-in confirmation email settings."""

        return self._transport.request_json("PATCH", "/account/confirmation-email", json_body=data)

    def preview_confirmation_email(self, data: JsonObject) -> JsonObject:
        """Render unsaved confirmation email changes and return the HTML in ``data.html``."""

        return self._transport.request_json(
            "POST", "/account/confirmation-email/preview", json_body=data
        )

    @staticmethod
    def _page_slug(page: str) -> str:
        """Validate and return a supported page slug."""

        allowed = {"archive", "subscribe", "confirmation", "unsubscribe"}
        if page not in allowed:
            allowed_pages = ", ".join(sorted(allowed))
            raise ValueError(f"page must be one of: {allowed_pages}")
        return page

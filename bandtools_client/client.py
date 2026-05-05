"""Public BandTools API client facade."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from bandtools_client.resources.account import AccountResource
from bandtools_client.resources.automatic_newsletters import AutomaticNewslettersResource
from bandtools_client.resources.newsletters import NewslettersResource
from bandtools_client.resources.subscribers import SubscribersResource
from bandtools_client.resources.webhooks import WebhooksResource
from bandtools_client.transport import Transport
from bandtools_client.types import JsonObject


class BandToolsClient:
    """Client for the BandTools REST API.

    Prefer the grouped resources for new code:

        client.subscribers.list()
        client.newsletters.create({...})
        client.webhooks.create({...})

    The flat methods are kept as convenience aliases for the examples.
    """

    DEFAULT_BASE_URL = "https://bandtools.app/api/v1"

    def __init__(
        self,
        api_token: str,
        *,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = 30.0,
    ) -> None:
        """Create a BandTools API client.

        Args:
            api_token: Bearer token from BandTools.
            base_url: API base URL. Defaults to the production v1 API.
            timeout: Per-request timeout in seconds.
        """

        self._transport = Transport(api_token, base_url=base_url, timeout=timeout)
        self.subscribers = SubscribersResource(self._transport)
        self.account = AccountResource(self._transport)
        self.newsletters = NewslettersResource(self._transport)
        self.automatic_newsletters = AutomaticNewslettersResource(self._transport)
        self.webhooks = WebhooksResource(self._transport)

    @property
    def _opener(self) -> object:
        """Expose the opener for tests and advanced examples."""

        return self._transport._opener

    @_opener.setter
    def _opener(self, opener: Any) -> None:
        self._transport._opener = opener

    def list_subscribers(
        self,
        *,
        page: int | None = None,
        per_page: int | None = None,
        sort: str | None = None,
        filter: str | None = None,
    ) -> JsonObject:
        """Compatibility alias for ``client.subscribers.list(...)``."""

        return self.subscribers.list(page=page, per_page=per_page, sort=sort, filter=filter)

    def add_subscriber(self, email_address: str) -> JsonObject:
        """Compatibility alias for ``client.subscribers.add(...)``."""

        return self.subscribers.add(email_address)

    def delete_all_subscribers(self) -> JsonObject:
        """Compatibility alias for ``client.subscribers.delete_all()``."""

        return self.subscribers.delete_all()

    def get_subscriber(self, subscriber_id: str) -> JsonObject:
        """Compatibility alias for ``client.subscribers.get(...)``."""

        return self.subscribers.get(subscriber_id)

    def delete_subscriber(self, subscriber_id: str) -> None:
        """Compatibility alias for ``client.subscribers.delete(...)``."""

        self.subscribers.delete(subscriber_id)

    def import_subscribers(self, email_addresses: list[str]) -> JsonObject:
        """Compatibility alias for ``client.subscribers.import_emails(...)``."""

        return self.subscribers.import_emails(email_addresses)

    def import_subscribers_csv(self, csv_path: str | Path) -> JsonObject:
        """Compatibility alias for ``client.subscribers.import_csv(...)``."""

        return self.subscribers.import_csv(csv_path)

    def get_subscriber_import(self, import_id: str) -> JsonObject:
        """Compatibility alias for ``client.subscribers.get_import(...)``."""

        return self.subscribers.get_import(import_id)

    def get_account(self) -> JsonObject:
        """Compatibility alias for ``client.account.get()``."""

        return self.account.get()

    def update_account(self, data: JsonObject) -> JsonObject:
        """Compatibility alias for ``client.account.update(...)``."""

        return self.account.update(data)

    def download_account_picture(self) -> bytes:
        """Compatibility alias for ``client.account.download_picture()``."""

        return self.account.download_picture()

    def upload_account_picture(self, image_path: str | Path) -> JsonObject:
        """Compatibility alias for ``client.account.upload_picture(...)``."""

        return self.account.upload_picture(image_path)

    def delete_account_picture(self) -> None:
        """Compatibility alias for ``client.account.delete_picture()``."""

        self.account.delete_picture()

    def get_account_settings(self) -> JsonObject:
        """Compatibility alias for ``client.account.get_settings()``."""

        return self.account.get_settings()

    def update_account_settings(self, data: JsonObject) -> JsonObject:
        """Compatibility alias for ``client.account.update_settings(...)``."""

        return self.account.update_settings(data)

    def get_newsletter_settings(self) -> JsonObject:
        """Compatibility alias for ``client.account.get_newsletter_settings()``."""

        return self.account.get_newsletter_settings()

    def update_newsletter_settings(self, data: JsonObject) -> JsonObject:
        """Compatibility alias for ``client.account.update_newsletter_settings(...)``."""

        return self.account.update_newsletter_settings(data)

    def list_themes(self) -> JsonObject:
        """Compatibility alias for ``client.account.list_themes()``."""

        return self.account.list_themes()

    def create_theme(self, data: JsonObject) -> JsonObject:
        """Compatibility alias for ``client.account.create_theme(...)``."""

        return self.account.create_theme(data)

    def get_theme(self, theme_id: str) -> JsonObject:
        """Compatibility alias for ``client.account.get_theme(...)``."""

        return self.account.get_theme(theme_id)

    def update_theme(self, theme_id: str, data: JsonObject) -> JsonObject:
        """Compatibility alias for ``client.account.update_theme(...)``."""

        return self.account.update_theme(theme_id, data)

    def delete_theme(self, theme_id: str) -> None:
        """Compatibility alias for ``client.account.delete_theme(...)``."""

        self.account.delete_theme(theme_id)

    def get_page_design(self, page: str) -> JsonObject:
        """Compatibility alias for ``client.account.get_page_design(...)``."""

        return self.account.get_page_design(page)

    def update_page_design(self, page: str, data: JsonObject) -> JsonObject:
        """Compatibility alias for ``client.account.update_page_design(...)``."""

        return self.account.update_page_design(page, data)

    def upload_page_background_image(self, page: str, image_path: str | Path) -> None:
        """Compatibility alias for ``client.account.upload_page_background_image(...)``."""

        self.account.upload_page_background_image(page, image_path)

    def delete_page_background_image(self, page: str) -> None:
        """Compatibility alias for ``client.account.delete_page_background_image(...)``."""

        self.account.delete_page_background_image(page)

    def get_confirmation_email(self) -> JsonObject:
        """Compatibility alias for ``client.account.get_confirmation_email()``."""

        return self.account.get_confirmation_email()

    def update_confirmation_email(self, data: JsonObject) -> JsonObject:
        """Compatibility alias for ``client.account.update_confirmation_email(...)``."""

        return self.account.update_confirmation_email(data)

    def list_newsletters(
        self,
        *,
        page: int | None = None,
        per_page: int | None = None,
        status: str | None = None,
    ) -> JsonObject:
        """Compatibility alias for ``client.newsletters.list(...)``."""

        return self.newsletters.list(page=page, per_page=per_page, status=status)

    def create_newsletter(self, data: JsonObject) -> JsonObject:
        """Compatibility alias for ``client.newsletters.create(...)``."""

        return self.newsletters.create(data)

    def get_newsletter(self, newsletter_id: str) -> JsonObject:
        """Compatibility alias for ``client.newsletters.get(...)``."""

        return self.newsletters.get(newsletter_id)

    def update_newsletter(self, newsletter_id: str, data: JsonObject) -> JsonObject:
        """Compatibility alias for ``client.newsletters.update(...)``."""

        return self.newsletters.update(newsletter_id, data)

    def delete_newsletter(self, newsletter_id: str) -> None:
        """Compatibility alias for ``client.newsletters.delete(...)``."""

        self.newsletters.delete(newsletter_id)

    def send_newsletter_preview(self, newsletter_id: str, email_address: str) -> JsonObject:
        """Compatibility alias for ``client.newsletters.send_preview(...)``."""

        return self.newsletters.send_preview(newsletter_id, email_address)

    def send_newsletter(self, newsletter_id: str) -> JsonObject:
        """Compatibility alias for ``client.newsletters.send(...)``."""

        return self.newsletters.send(newsletter_id)

    def schedule_newsletter(self, newsletter_id: str, scheduled_at: str) -> JsonObject:
        """Compatibility alias for ``client.newsletters.schedule(...)``."""

        return self.newsletters.schedule(newsletter_id, scheduled_at)

    def cancel_newsletter_schedule(self, newsletter_id: str) -> JsonObject:
        """Compatibility alias for ``client.newsletters.cancel_schedule(...)``."""

        return self.newsletters.cancel_schedule(newsletter_id)

    def pin_newsletter(self, newsletter_id: str) -> JsonObject:
        """Compatibility alias for ``client.newsletters.pin(...)``."""

        return self.newsletters.pin(newsletter_id)

    def unpin_newsletter(self, newsletter_id: str) -> JsonObject:
        """Compatibility alias for ``client.newsletters.unpin(...)``."""

        return self.newsletters.unpin(newsletter_id)

    def list_collaborators(self, newsletter_id: str) -> JsonObject:
        """Compatibility alias for ``client.newsletters.list_collaborators(...)``."""

        return self.newsletters.list_collaborators(newsletter_id)

    def invite_collaborator(self, newsletter_id: str, email_address: str) -> JsonObject:
        """Compatibility alias for ``client.newsletters.invite_collaborator(...)``."""

        return self.newsletters.invite_collaborator(newsletter_id, email_address)

    def revoke_collaborator(self, newsletter_id: str, collaborator_id: str) -> None:
        """Compatibility alias for ``client.newsletters.revoke_collaborator(...)``."""

        self.newsletters.revoke_collaborator(newsletter_id, collaborator_id)

    def acquire_newsletter_lock(self, newsletter_id: str) -> JsonObject:
        """Compatibility alias for ``client.newsletters.acquire_lock(...)``."""

        return self.newsletters.acquire_lock(newsletter_id)

    def release_newsletter_lock(self, newsletter_id: str) -> None:
        """Compatibility alias for ``client.newsletters.release_lock(...)``."""

        self.newsletters.release_lock(newsletter_id)

    def refresh_newsletter_lock(self, newsletter_id: str) -> JsonObject:
        """Compatibility alias for ``client.newsletters.refresh_lock(...)``."""

        return self.newsletters.refresh_lock(newsletter_id)

    def list_shared_newsletters(self) -> JsonObject:
        """Compatibility alias for ``client.newsletters.list_shared()``."""

        return self.newsletters.list_shared()

    def upload_attachment(self, file_path: str | Path) -> JsonObject:
        """Compatibility alias for ``client.newsletters.upload_attachment(...)``."""

        return self.newsletters.upload_attachment(file_path)

    def list_automatic_newsletters(self) -> JsonObject:
        """Compatibility alias for ``client.automatic_newsletters.list()``."""

        return self.automatic_newsletters.list()

    def create_automatic_newsletter(self, data: JsonObject) -> JsonObject:
        """Compatibility alias for ``client.automatic_newsletters.create(...)``."""

        return self.automatic_newsletters.create(data)

    def get_automatic_newsletter(self, automatic_newsletter_id: str) -> JsonObject:
        """Compatibility alias for ``client.automatic_newsletters.get(...)``."""

        return self.automatic_newsletters.get(automatic_newsletter_id)

    def update_automatic_newsletter(
        self,
        automatic_newsletter_id: str,
        data: JsonObject,
    ) -> JsonObject:
        """Compatibility alias for ``client.automatic_newsletters.update(...)``."""

        return self.automatic_newsletters.update(automatic_newsletter_id, data)

    def delete_automatic_newsletter(self, automatic_newsletter_id: str) -> None:
        """Compatibility alias for ``client.automatic_newsletters.delete(...)``."""

        self.automatic_newsletters.delete(automatic_newsletter_id)

    def pause_automatic_newsletter(self, automatic_newsletter_id: str) -> JsonObject:
        """Compatibility alias for ``client.automatic_newsletters.pause(...)``."""

        return self.automatic_newsletters.pause(automatic_newsletter_id)

    def resume_automatic_newsletter(self, automatic_newsletter_id: str) -> JsonObject:
        """Compatibility alias for ``client.automatic_newsletters.resume(...)``."""

        return self.automatic_newsletters.resume(automatic_newsletter_id)

    def validate_feed(self, feed_url: str) -> JsonObject:
        """Compatibility alias for ``client.automatic_newsletters.validate_feed(...)``."""

        return self.automatic_newsletters.validate_feed(feed_url)

    def list_webhooks(self) -> JsonObject:
        """Compatibility alias for ``client.webhooks.list()``."""

        return self.webhooks.list()

    def create_webhook(self, data: JsonObject) -> JsonObject:
        """Compatibility alias for ``client.webhooks.create(...)``."""

        return self.webhooks.create(data)

    def get_webhook(self, webhook_id: str) -> JsonObject:
        """Compatibility alias for ``client.webhooks.get(...)``."""

        return self.webhooks.get(webhook_id)

    def update_webhook(self, webhook_id: str, data: JsonObject) -> JsonObject:
        """Compatibility alias for ``client.webhooks.update(...)``."""

        return self.webhooks.update(webhook_id, data)

    def delete_webhook(self, webhook_id: str) -> None:
        """Compatibility alias for ``client.webhooks.delete(...)``."""

        self.webhooks.delete(webhook_id)

    def rotate_webhook_signing_secret(self, webhook_id: str) -> JsonObject:
        """Compatibility alias for ``client.webhooks.rotate_signing_secret(...)``."""

        return self.webhooks.rotate_signing_secret(webhook_id)

"""Public BandTools API client facade."""

from __future__ import annotations

import os
from typing import Any

from bandtools_client.resources.account import AccountResource
from bandtools_client.resources.automatic_newsletters import AutomaticNewslettersResource
from bandtools_client.resources.media_library import MediaLibraryResource
from bandtools_client.resources.newsletters import NewslettersResource
from bandtools_client.resources.subscribers import SubscribersResource
from bandtools_client.resources.webhooks import WebhooksResource
from bandtools_client.transport import Transport


class BandToolsClient:
    """Client for the BandTools REST API.

    Use grouped resources for API operations:

        client.subscribers.list()
        client.newsletters.create({...})
        client.webhooks.create({...})
    """

    DEFAULT_BASE_URL = "https://bandtools.app/api/v1"

    def __init__(
        self,
        api_token: str,
        *,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = 30.0,
        upload_timeout: float = 120.0,
    ) -> None:
        """Create a BandTools API client.

        Args:
            api_token: Bearer token from BandTools.
            base_url: API base URL. Defaults to the production v1 API.
            timeout: Per-request timeout in seconds.
            upload_timeout: Multipart upload timeout in seconds. Defaults to
                the API's 120-second upload deadline.
        """

        self._transport = Transport(
            api_token,
            base_url=base_url,
            timeout=timeout,
            upload_timeout=upload_timeout,
        )
        self.subscribers = SubscribersResource(self._transport)
        self.account = AccountResource(self._transport)
        self.newsletters = NewslettersResource(self._transport)
        self.media_library = MediaLibraryResource(self._transport)
        self.automatic_newsletters = AutomaticNewslettersResource(self._transport)
        self.webhooks = WebhooksResource(self._transport)

    @classmethod
    def from_environment(
        cls,
        *,
        timeout: float = 30.0,
        upload_timeout: float = 120.0,
    ) -> BandToolsClient:
        """Create a client from ``BANDTOOLS_API_TOKEN`` and ``BANDTOOLS_API_URL``.

        ``BANDTOOLS_API_URL`` is optional. When it is not set, the production
        API URL is used.

        Args:
            timeout: Per-request timeout in seconds.
            upload_timeout: Multipart upload timeout in seconds. Defaults to
                the API's 120-second upload deadline.

        Raises:
            KeyError: If ``BANDTOOLS_API_TOKEN`` is not set.
        """

        return cls(
            os.environ["BANDTOOLS_API_TOKEN"],
            base_url=os.environ.get("BANDTOOLS_API_URL", cls.DEFAULT_BASE_URL),
            timeout=timeout,
            upload_timeout=upload_timeout,
        )

    @property
    def _opener(self) -> object:
        """Expose the opener for tests and advanced examples."""

        return self._transport._opener

    @_opener.setter
    def _opener(self, opener: Any) -> None:
        self._transport._opener = opener

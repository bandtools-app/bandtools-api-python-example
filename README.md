# BandTools API Python Example

[![CI](https://github.com/bandtools-app/bandtools-api-python-example/actions/workflows/ci.yml/badge.svg)](https://github.com/bandtools-app/bandtools-api-python-example/actions/workflows/ci.yml)

This repository contains example Python code for authenticating with and using the BandTools REST API.
It is intended as a practical starting point for developers who want to build their own integrations with BandTools.
This is example code rather than an official SDK. The [BandTools API reference](https://bandtools.app/help/api) remains the source of truth for supported endpoints, request formats, and response formats.

## Installation

Use Python 3.10 or newer.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

The client itself uses only the Python standard library. The development extras install `pytest`, `ruff`, and `mypy`.

## Usage

Create a client with a BandTools API token. `BandToolsClient.from_environment()` reads the required token from `BANDTOOLS_API_TOKEN`. Set `BANDTOOLS_API_URL` only when you need to point the example client at a non-production API endpoint; otherwise it falls back to the production API URL.

```bash
export BANDTOOLS_API_TOKEN="your-api-token"
# Optional:
export BANDTOOLS_API_URL="https://bandtools.app/api/v1"
```

```python
from bandtools_client import BandToolsClient

client = BandToolsClient.from_environment()
```

The client is organised by resource area:

```python
client.subscribers
client.account
client.newsletters
client.automatic_newsletters
client.webhooks
```

### Subscribers

List, create, fetch, delete, and import subscribers.

```python
subscribers = client.subscribers.list(
    per_page=25,
    sort="subscribed_recent",
    filter="confirmed",
)
print(subscribers)

subscriber = client.subscribers.add("fan@example.com")
subscriber_id = subscriber["data"]["id"]

same_subscriber = client.subscribers.get(subscriber_id)
print(same_subscriber)

client.subscribers.delete(subscriber_id)
```

Bulk imports can be sent as JSON or uploaded from a CSV file:

```python
import_job = client.subscribers.import_emails(
    [
        "first@example.com",
        "second@example.com",
    ]
)

csv_import_job = client.subscribers.import_csv("subscribers.csv")

status = client.subscribers.get_import(import_job["data"]["id"])
print(status)
```

### Account Settings

Read and update account, app, newsletter, theme, page design, and confirmation email settings.

```python
account = client.account.get()
print(account)
print(account["data"]["features"]["subscriber_limit"])
print(account["data"]["social_links"])

client.account.update(
    {
        "account": {
            "name": "Example Band",
            "website_url": "https://example.com",
        }
    }
)

client.account.update_social_links(
    {
        "bandcamp": "https://example.bandcamp.com",
        "bluesky": "https://bsky.app/profile/example.bsky.social",
        "instagram": "https://instagram.com/example",
        "x": None,
    }
)

client.account.update_newsletter_settings(
    {
        "newsletter_settings": {
            "newsletter_name": "Example Band Updates",
            "newsletter_description": "News, tour dates, and releases.",
        }
    }
)

theme = client.account.create_theme(
    {
        "theme": {
            "name": "High contrast",
            "body_background_colour": "#ffffff",
            "body_text_colour": "#111111",
            "link_colour": "#005fcc",
        }
    }
)

client.account.update_page_design(
    "subscribe",
    {
        "subscribe_page": {
            "page_theme_id": theme["data"]["id"],
            "content": "<p>Join the mailing list.</p>",
        }
    },
)
```

Social profile links are keyed by platform. Supported keys are `bandcamp`, `bluesky`, `facebook`, `instagram`, `soundcloud`, `spotify`, `tiktok`, `x`, and `youtube`. Omit a platform to leave it unchanged, or send `None` or an empty string to clear it.

### Newsletters

Request bodies are dictionaries that mirror the BandTools API reference.

```python
draft = client.newsletters.create(
    {
        "subject": "Spring tour dates",
        "message": "<p>Tickets are on sale now.</p>",
    }
)

client.newsletters.send_preview(draft["data"]["id"], "you@example.com")
```

Creation also accepts `scheduled_for` when the account has the scheduling
feature. The time must be in the future, on a whole hour, and within 32 days.
Newsletter attachment references in `message` must use the opaque id returned
by `upload_attachment`; native Action Text or Trix payloads are rejected.

Newsletter drafts can be updated, duplicated, scheduled, sent, archived, pinned, and deleted.

```python
newsletter_id = draft["data"]["id"]

client.newsletters.update(
    newsletter_id,
    {
        "subject": "Spring tour dates announced",
        "message": "<p>New shows have been added.</p>",
    },
)

copy = client.newsletters.duplicate(newsletter_id)
copy_id = copy["data"]["id"]

client.newsletters.schedule(newsletter_id, "2026-06-01T10:00:00Z")
client.newsletters.cancel_schedule(newsletter_id)

client.newsletters.send(newsletter_id)

client.newsletters.add_to_archive(newsletter_id)
client.newsletters.pin(newsletter_id)
client.newsletters.unpin(newsletter_id)
client.newsletters.remove_from_archive(newsletter_id)

client.newsletters.delete(copy_id)
```

When updating a shared draft as a collaborator, first load the newsletter and
include its current `lock_version`. Owners may omit this field.

```python
latest = client.newsletters.get(newsletter_id)
client.newsletters.update(
    newsletter_id,
    {
        "message": "<p>Updated by a collaborator.</p>",
        "lock_version": latest["data"]["lock_version"],
    },
)
```

A previously sent newsletter can also be sent only to subscribers who joined after the original send.

```python
result = client.newsletters.send_to_new_subscribers(newsletter_id)
print(result["data"]["new_subscribers_count"])
```

Collaborator and lock helpers are available for shared editing workflows:

```python
client.newsletters.invite_collaborator(newsletter_id, "collaborator@example.com")
collaborators = client.newsletters.list_collaborators(newsletter_id)

lock = client.newsletters.acquire_lock(newsletter_id)
client.newsletters.refresh_lock(newsletter_id)
client.newsletters.release_lock(newsletter_id)
```

### Uploads

Uploads accept filesystem paths.

Newsletter attachments can be PDF, JPEG, PNG, GIF, WebP, MP3, MP4, or MPEG
video files up to 20 MiB. The content type is inferred from the filename; pass
`content_type` when the filename does not identify it or when uploading MP4
audio. Uploads allow up to 120 seconds by default; customise this with the
client's `upload_timeout` argument when needed.

```python
attachment = client.newsletters.upload_attachment("poster.jpg")
audio = client.newsletters.upload_attachment("track.bin", content_type="audio/mp4")
print(attachment)

client.account.upload_picture("profile.png")
client.account.upload_page_background_image("subscribe", "background.jpg")
```

### Automatic Newsletters

Automatic newsletters can be created from feed URLs, paused, resumed, and validated.

```python
validation = client.automatic_newsletters.validate_feed("https://example.com/feed.xml")
print(validation)

automatic = client.automatic_newsletters.create(
    {
        "automatic_newsletter": {
            "name": "Blog updates",
            "feed_url": "https://example.com/feed.xml",
            "behaviour": "draft",
            "frequency": "daily",
        }
    }
)

automatic_id = automatic["data"]["id"]
client.automatic_newsletters.pause(automatic_id)
client.automatic_newsletters.resume(automatic_id)
```

### Webhooks

Use webhooks to receive BandTools events in your own application.

```python
webhook = client.webhooks.create(
    {
        "webhook": {
            "name": "Production sync",
            "url": "https://example.com/bandtools/webhooks",
            "event_types": ["subscriber.created", "newsletter.sent"],
        }
    }
)

webhook_id = webhook["data"]["id"]
client.webhooks.rotate_signing_secret(webhook_id)
client.webhooks.update(webhook_id, {"webhook": {"enabled": True}})
client.webhooks.delete(webhook_id)
```

### Error Handling

API errors raise `BandToolsAPIError`; connection failures raise `BandToolsConnectionError`.

```python
from bandtools_client import BandToolsAPIError, BandToolsConnectionError

try:
    client.subscribers.get("sub_123")
except BandToolsAPIError as exc:
    print(exc.status_code, exc.message)
except BandToolsConnectionError as exc:
    print(f"Could not reach BandTools: {exc}")
```

## Development

Run the test suite and checks locally:

```bash
python -m unittest
ruff check .
mypy
```

GitHub Actions runs the unit tests, Ruff, and mypy on Python 3.10 through 3.13.

## Copyright

Copyright (c) 2026 BandTools Ltd.

This project is licensed under the MIT licence. See [LICENSE](LICENSE).

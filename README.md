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
client.media_library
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

Creating a subscriber can return `sending_paused` (422) or
`confirmation_limit_reached` (429) when a confirmation email needs to be sent.

### Account Settings

Read and update account, app, newsletter, theme, page design, and confirmation email settings.

```python
account = client.account.get()
print(account)
print(account["data"]["features"]["subscriber_limit"])
print(account["data"]["social_links"])
print(account["data"]["sending_paused"], account["data"]["sending_paused_since"])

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
Newsletter attachment references in `message` use the opaque ID from
`upload_attachment` or a ready media item. Use neutral
`<attachment id="att_…"></attachment>` references. The API stores and
returns `<h1>` headings as `<h2>`.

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
```

Sending submits a newsletter for assessment. Check `moderation_status` and
`held_reason` on the newsletter. Preflight failures expose a code such as
`sending_paused` or `plan_limit_reached`. Once the newsletter has been sent,
you can change its archive placement.

```python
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

An approved, previously sent newsletter can also be sent to subscribers who
joined after the original send.

```python
result = client.newsletters.send_to_new_subscribers(newsletter_id)
print(result["data"]["new_subscribers_count"])
```

Collaborator and lock helpers are available for shared editing workflows.
Invitations can return `sending_paused` (422) during a pause or suspension.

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

### Media Library

The media library is available on every plan. Media uploads and newsletter
attachments share the plan’s storage allowance. Media files use the same
allowlist and 20 MiB limit as newsletter attachments. Use `client.media_library.storage()`
for the account’s usage and allowance.

Upload a new file, or enrol an owned `att_…` attachment without sending the
file again. In batch mode, a 202 response means completion is queued. Poll the
media item by its `med_…` ID until its state is `ready` or `failed`. The upload
and enrolment results include the HTTP status, the `Location` header, and the
JSON body. If a 503 includes `Location`, wait for `Retry-After` and poll the
item at that location before resubmitting the file. Repeating JSON enrolment
with the same attachment ID reuses its reservation.

A ready item’s `attachment_id` can be used in a newsletter’s
`<attachment id="att_…"></attachment>` reference. The download helper returns
the original’s storage URL. Fetch it separately without the BandTools bearer
token. Private storage URLs expire after five minutes.

Use the current `lock_version` when replacing tags. An empty tag array clears
them. List filters match all selected tags. The response includes unknown tags
in `meta.pagination.unknown_tags`. Removing an item retains the file and allows
it to be restored. Permanent deletion requires an eligible removed item. Poll
the returned `mpr_…` operation until it completes.

```python
media = client.media_library
upload = media.upload("poster.jpg", tags=["tour"], mode="batch")
print(upload.status_code, upload.location)
item_id = upload.body["data"]["id"]

enrolled = media.enrol("att_123", tags=["press"])
page = media.list(media_type="image", tags=["tour"], per_page=10)
tags = media.list_tags()
```

Once the item is ready, use its current lock version to update it.

```python
item = media.get(item_id)
media.update_tags(item_id, tags=["tour", "press"], lock_version=item["data"]["lock_version"])
url = media.download_url(item_id)

media.remove(item_id)
media.restore(item_id)
```

To permanently delete an eligible removed item, request a purge and poll its
operation.

```python
media.remove(item_id)
deletion = media.purge(item_id)
operation = media.get_deletion(deletion.body["data"]["id"])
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
`newsletter.sent` fires on approval for an initial send. Poll the newsletter
for its moderation status.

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

API errors expose the machine-readable `code` and any recovery headers.
Use `location` and `retry_after` for media operations that can be resumed.

API errors raise `BandToolsAPIError`; connection failures raise `BandToolsConnectionError`.

```python
from bandtools_client import BandToolsAPIError, BandToolsConnectionError

try:
    client.subscribers.get("sub_123")
except BandToolsAPIError as exc:
    print(exc.status_code, exc.code, exc.message)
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

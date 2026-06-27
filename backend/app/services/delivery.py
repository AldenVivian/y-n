"""Notification delivery: web push (VAPID) primary, Resend email fallback (BUILD_SPEC.md §7.5).

Expired/gone push subscriptions (HTTP 404/410) are deleted. Both backends degrade gracefully
when their keys aren't configured, so the proactive chain still runs end-to-end in dev.
"""

from __future__ import annotations

import asyncio
import json
import logging
import uuid

import httpx
from sqlalchemy import delete as sa_delete
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.db import worker_session
from app.models.db import Character, Message, PushSubscription, Story

log = logging.getLogger(__name__)

try:  # pywebpush pulls in cryptography; degrade gracefully if unavailable
    from pywebpush import WebPushException, webpush
except Exception:  # pragma: no cover
    webpush = None

    class WebPushException(Exception):  # type: ignore[no-redef]
        response = None


async def deliver(story_id: str, message_id: str) -> dict:
    async with worker_session() as session:
        msg = (
            await session.execute(select(Message).where(Message.id == uuid.UUID(message_id)))
        ).scalar_one_or_none()
        story = (
            await session.execute(select(Story).where(Story.id == uuid.UUID(story_id)))
        ).scalar_one_or_none()
        if msg is None or story is None:
            return {"delivered": False, "reason": "message or story not found"}

        character_name = None
        if msg.character_id:
            ch = (
                await session.execute(select(Character).where(Character.id == msg.character_id))
            ).scalar_one_or_none()
            character_name = ch.name if ch else None

        title = f"{character_name or 'Someone'} messaged you"
        body = msg.content[:140]
        url = f"{settings.frontend_url.rstrip('/')}/story/{story_id}"

        pushed = await _deliver_push(session, story.user_id, title, body, url)
        emailed = await _deliver_email(session, story.user_id, title, body, url, story.title)
        return {"delivered": pushed > 0 or emailed, "push_sent": pushed, "email": emailed}


def _send_webpush(sub_info: dict, payload: str) -> None:
    webpush(
        subscription_info=sub_info,
        data=payload,
        vapid_private_key=settings.vapid_private_key,
        vapid_claims={"sub": settings.vapid_subject},
        timeout=10,
    )


async def _deliver_push(
    session: AsyncSession, user_id: uuid.UUID, title: str, body: str, url: str
) -> int:
    if webpush is None or not settings.vapid_private_key:
        log.info("web push not configured; skipping push")
        return 0
    subs = list(
        (await session.execute(select(PushSubscription).where(PushSubscription.user_id == user_id)))
        .scalars()
        .all()
    )
    payload = json.dumps({"title": title, "body": body, "url": url, "tag": str(user_id)})
    sent = 0
    for sub in subs:
        sub_info = {"endpoint": sub.endpoint, "keys": {"p256dh": sub.p256dh, "auth": sub.auth}}
        try:
            await asyncio.to_thread(_send_webpush, sub_info, payload)
            sent += 1
        except WebPushException as exc:
            status = getattr(getattr(exc, "response", None), "status_code", None)
            if status in (404, 410):
                await session.execute(
                    sa_delete(PushSubscription).where(PushSubscription.id == sub.id)
                )
                await session.commit()
                log.info("removed expired push subscription %s", sub.id)
            else:
                log.warning("web push failed: %s", exc)
    return sent


async def _user_email(session: AsyncSession, user_id: uuid.UUID) -> str | None:
    try:
        res = await session.execute(
            text("select email from auth.users where id = cast(:uid as uuid)"),
            {"uid": str(user_id)},
        )
        row = res.first()
        return row[0] if row and row[0] else None
    except Exception as exc:  # noqa: BLE001 — email column may be absent locally
        log.debug("email lookup skipped: %s", exc)
        return None


async def _deliver_email(
    session: AsyncSession, user_id: uuid.UUID, title: str, body: str, url: str, story_title: str
) -> bool:
    if not settings.resend_api_key:
        return False
    to = await _user_email(session, user_id)
    if not to:
        return False
    html = f'<p>{body}</p><p><a href="{url}">Continue &ldquo;{story_title}&rdquo; &rarr;</a></p>'
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {settings.resend_api_key}"},
                json={"from": settings.from_email, "to": [to], "subject": title, "html": html},
            )
        if r.status_code >= 400:
            log.warning("resend email failed %s: %s", r.status_code, r.text[:200])
            return False
        return True
    except httpx.HTTPError as exc:
        log.warning("resend email error: %s", exc)
        return False

"""Celery tasks for the proactive loop.

scan → enqueue one generate per candidate → on success enqueue deliver. Each task runs its
async work via asyncio.run (loop-safe DB sessions live in the services).
"""

from __future__ import annotations

import asyncio
import logging

from app.services import delivery, proactive
from app.worker.celery_app import celery

log = logging.getLogger(__name__)


@celery.task(name="app.worker.tasks.scan_for_proactive_opportunities")
def scan_for_proactive_opportunities() -> dict:
    candidates = asyncio.run(proactive.find_candidates())
    for story_id in candidates:
        generate_proactive_message.delay(story_id)
    log.info("proactive scan: %d candidate(s) enqueued", len(candidates))
    return {"candidates": len(candidates)}


@celery.task(
    name="app.worker.tasks.generate_proactive_message",
    bind=True,
    max_retries=2,
    default_retry_delay=30,
)
def generate_proactive_message(self, story_id: str) -> dict | None:
    result = asyncio.run(proactive.generate_proactive(story_id))
    if result:
        deliver_notification.delay(result["story_id"], result["message_id"])
    return result


@celery.task(name="app.worker.tasks.deliver_notification")
def deliver_notification(story_id: str, message_id: str) -> dict:
    return asyncio.run(delivery.deliver(story_id, message_id))

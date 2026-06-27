"""Celery application + Beat schedule.

Run:
    celery -A app.worker.celery_app:celery worker --loglevel=info
    celery -A app.worker.celery_app:celery beat   --loglevel=info
"""

from __future__ import annotations

from celery import Celery

from app.core.config import settings
from app.core.logging import configure_logging

configure_logging()

celery = Celery(
    "living_stories",
    broker=settings.redis_url,
    backend=settings.redis_url,
)

celery.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_max_tasks_per_child=200,
    broker_connection_retry_on_startup=True,
)

# Beat: scan for proactive opportunities on a fixed cadence (cheap, indexed query).
celery.conf.beat_schedule = {
    "scan-for-proactive": {
        "task": "app.worker.tasks.scan_for_proactive_opportunities",
        "schedule": float(settings.proactive_scan_interval_minutes * 60),
    }
}

# Register task definitions.
from app.worker import tasks  # noqa: E402,F401

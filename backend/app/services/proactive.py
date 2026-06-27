"""The proactive engine (the differentiator) — candidate selection + message generation.

Guardrails (BUILD_SPEC.md §7.4):
- cooldown via `next_proactive_eligible_at` with **escalating backoff** as the streak grows,
- `proactive_streak < max_streak` so we don't pile on with no reply,
- per-story `proactive_enabled` + global `profiles.proactive_enabled` toggles,
- optional quiet hours in the user's timezone (checked at generation time).

Runs in the Celery worker via asyncio.run, so it uses the loop-safe `worker_session`.
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, or_, select

from app.core.config import settings
from app.core.db import worker_session
from app.inference import prompts
from app.inference.client import InferenceError, complete
from app.models.db import Character, Message, Profile, Story, utcnow
from app.services import state_engine
from app.services.story_service import _thread_items, _thread_messages

log = logging.getLogger(__name__)


def is_quiet_now(profile: Profile) -> bool:
    if profile.quiet_hours_start is None or profile.quiet_hours_end is None:
        return False
    start, end = profile.quiet_hours_start, profile.quiet_hours_end
    if start == end:
        return False
    try:
        tz = ZoneInfo(profile.timezone or "UTC")
    except Exception:  # noqa: BLE001 — unknown tz -> UTC
        tz = ZoneInfo("UTC")
    hour = datetime.now(tz).hour
    if start < end:
        return start <= hour < end
    return hour >= start or hour < end  # window wraps midnight


def _choose_target(characters: list[Character], snapshot: dict) -> Character:
    """Reach out as the character the user is closest to (highest affinity)."""
    affinity = snapshot.get("affinity", {})
    return max(characters, key=lambda c: affinity.get(str(c.id), 0))


async def find_candidates() -> list[str]:
    """Cheap, indexed scan for stories due a proactive nudge. No generation here."""
    now = utcnow()
    idle_cutoff = now - timedelta(hours=settings.proactive_idle_hours)
    async with worker_session() as session:
        stmt = (
            select(Story.id)
            .outerjoin(Profile, Profile.user_id == Story.user_id)
            .where(
                Story.proactive_enabled.is_(True),
                Story.next_proactive_eligible_at.isnot(None),
                Story.next_proactive_eligible_at <= now,
                Story.last_user_message_at.isnot(None),
                Story.last_user_message_at <= idle_cutoff,
                Story.proactive_streak < settings.proactive_max_streak,
                or_(Profile.proactive_enabled.is_(True), Profile.user_id.is_(None)),
                # something to say: an open thread, or it's the very first reach-out
                or_(func.jsonb_array_length(Story.open_threads) > 0, Story.proactive_streak == 0),
            )
            .limit(200)
        )
        res = await session.execute(stmt)
        return [str(r[0]) for r in res.all()]


async def generate_proactive(story_id_str: str) -> dict | None:
    """Generate + persist one in-character reach-out, apply backoff, and return delivery info."""
    sid = uuid.UUID(story_id_str)
    async with worker_session() as session:
        story = (await session.execute(select(Story).where(Story.id == sid))).scalar_one_or_none()
        if story is None or not story.proactive_enabled:
            return None

        profile = (
            await session.execute(select(Profile).where(Profile.user_id == story.user_id))
        ).scalar_one_or_none()
        if profile and not profile.proactive_enabled:
            return None
        if profile and is_quiet_now(profile):
            story.next_proactive_eligible_at = utcnow() + timedelta(
                hours=1
            )  # try again after quiet
            await session.commit()
            return None

        characters = list(
            (
                await session.execute(
                    select(Character)
                    .where(Character.story_id == sid)
                    .order_by(Character.created_at)
                )
            )
            .scalars()
            .all()
        )
        if not characters:
            return None

        thread = await _thread_messages(session, story.current_node_id)
        snapshot = state_engine.normalize_snapshot(thread[-1].state_snapshot if thread else None)
        header = state_engine.compute_state_header(story, characters, snapshot)
        target = _choose_target(characters, snapshot)
        thread_items = _thread_items(thread, {c.id: c.name for c in characters})

        messages = prompts.build_proactive_messages(
            state_header=header, thread_tail=thread_items, target_character_name=target.name
        )
        try:
            text = await complete(messages, model=story.model)
        except InferenceError as exc:
            log.warning("proactive generation failed for %s: %s", sid, exc)
            return None

        _, _, content = prompts.split_speaker(text, [c.name for c in characters])
        content = (content or text).strip()
        if not content:
            return None

        reply = Message(
            story_id=sid,
            parent_id=story.current_node_id,
            sender="character",
            character_id=target.id,
            content=content,
            is_proactive=True,
            state_snapshot=snapshot,  # reach-out doesn't run a state delta; preserve current state
        )
        session.add(reply)
        await session.flush()

        story.current_node_id = reply.id
        story.proactive_streak += 1
        # Escalating backoff: each unanswered reach-out pushes the next one further out.
        cooldown_h = settings.proactive_cooldown_hours * (
            settings.proactive_backoff_factor ** (story.proactive_streak - 1)
        )
        story.next_proactive_eligible_at = utcnow() + timedelta(hours=cooldown_h)
        await session.commit()

        log.info(
            "proactive message %s for story %s as %s (streak=%d, next in %.1fh)",
            reply.id,
            sid,
            target.name,
            story.proactive_streak,
            cooldown_h,
        )
        return {
            "story_id": str(sid),
            "user_id": str(story.user_id),
            "message_id": str(reply.id),
            "character": target.name,
            "teaser": content[:140],
        }

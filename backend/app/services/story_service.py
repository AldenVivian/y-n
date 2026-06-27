"""Story service — the core loop. Shared by the API (interactive turns) and the worker (proactive).

The message tree is append-only (BUILD_SPEC.md §6/§7.3). Sending creates a child of
`current_node_id`; the reply creates a child of that. Rewind/regenerate (Phase 3) branch by
pointing `current_node_id` at another node — nothing is ever deleted.

Streaming turns manage their own DB sessions (not the request-scoped one) so persistence is
safe even if the client disconnects mid-stream.
"""

from __future__ import annotations

import json
import logging
import re
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass, field

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import SessionLocal
from app.inference import prompts
from app.inference.client import InferenceError, complete, inference_client
from app.inference.sampling import SamplingParams
from app.models.db import Character, Message, Story, utcnow
from app.services import state_engine

log = logging.getLogger(__name__)

_SPEAKER_PROBE_LIMIT = 48  # chars to buffer while resolving a "Name:" prefix
_STATE_SAMPLING = SamplingParams(
    temperature=0.2, top_p=0.9, frequency_penalty=0.0, presence_penalty=0.0, max_tokens=300
)


# --------------------------------------------------------------------------- helpers
def _parse_json_object(raw: str) -> dict:
    """Extract a JSON object from model output, tolerating markdown fences / surrounding prose."""
    if not raw:
        return {}
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```[a-zA-Z]*\n?", "", cleaned).rstrip("`").strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                return {}
    return {}


async def _load_owned_story(
    session: AsyncSession, story_id: uuid.UUID, user_id: str
) -> Story | None:
    res = await session.execute(
        select(Story).where(Story.id == story_id, Story.user_id == uuid.UUID(str(user_id)))
    )
    return res.scalar_one_or_none()


async def _characters(session: AsyncSession, story_id: uuid.UUID) -> list[Character]:
    res = await session.execute(
        select(Character).where(Character.story_id == story_id).order_by(Character.created_at)
    )
    return list(res.scalars().all())


async def _thread_ids(session: AsyncSession, node_id: uuid.UUID) -> list[uuid.UUID]:
    """Walk up from the leaf via recursive CTE; return ids ordered root -> leaf."""
    cte = text(
        """
        with recursive thread as (
            select id, parent_id, 0 as depth
            from messages where id = cast(:node as uuid)
            union all
            select m.id, m.parent_id, t.depth + 1
            from messages m join thread t on m.id = t.parent_id
        )
        select id from thread order by depth desc
        """
    )
    res = await session.execute(cte, {"node": str(node_id)})
    return [row[0] for row in res.all()]


async def _thread_messages(session: AsyncSession, node_id: uuid.UUID | None) -> list[Message]:
    if node_id is None:
        return []
    ids = await _thread_ids(session, node_id)
    if not ids:
        return []
    res = await session.execute(select(Message).where(Message.id.in_(ids)))
    by_id = {m.id: m for m in res.scalars().all()}
    return [by_id[i] for i in ids if i in by_id]


def _thread_items(
    messages: list[Message], char_names: dict[uuid.UUID, str]
) -> list[prompts.ThreadItem]:
    items: list[prompts.ThreadItem] = []
    for m in messages:
        items.append(
            {
                "sender": m.sender,  # type: ignore[typeddict-item]
                "character_name": char_names.get(m.character_id) if m.character_id else None,
                "content": m.content,
            }
        )
    return items


def _msg_payload(m: Message) -> dict:
    return {
        "id": str(m.id),
        "parent_id": str(m.parent_id) if m.parent_id else None,
        "sender": m.sender,
        "character_id": str(m.character_id) if m.character_id else None,
        "content": m.content,
        "is_proactive": m.is_proactive,
        "state_snapshot": m.state_snapshot,
        "created_at": m.created_at.isoformat(),
    }


# --------------------------------------------------------------------------- create
async def create_story(
    session: AsyncSession, user_id: str, premise: str, title: str | None
) -> tuple[Story, list[Character], list[Message]]:
    """Generate an opening scene + characters from a premise and persist the root node."""
    setup = await _generate_setup(premise)
    now = utcnow()

    story = Story(
        user_id=uuid.UUID(str(user_id)),
        title=title or setup.get("title") or "Untitled Story",
        premise=premise,
        last_user_message_at=now,
        next_proactive_eligible_at=now,
        open_threads=[],
    )
    session.add(story)
    await session.flush()

    characters: list[Character] = []
    name_to_id: dict[str, str] = {}
    for c in setup.get("characters", []):
        char = Character(
            story_id=story.id, name=c["name"], persona=c["persona"], avatar_seed=c["name"]
        )
        session.add(char)
        await session.flush()
        characters.append(char)
        name_to_id[char.name] = str(char.id)

    # Initial snapshot: affinity keyed by character id, default plot.
    affinity: dict[str, int] = {}
    for name, val in (setup.get("initial_affinity") or {}).items():
        cid = name_to_id.get(name)
        if cid and isinstance(val, (int, float)):
            affinity[cid] = max(-100, min(100, int(val)))
    snapshot = state_engine.normalize_snapshot(
        {"affinity": affinity, "plot": setup.get("plot") or {"act": 1, "location": "unknown"}}
    )

    opening = setup.get("opening") or {}
    op_sender = (
        opening.get("sender") if opening.get("sender") in {"narrator", "character"} else "narrator"
    )
    op_char_id = name_to_id.get(opening.get("character_name") or "")
    if op_sender == "character" and not op_char_id:
        op_sender = "narrator"
    root = Message(
        story_id=story.id,
        parent_id=None,
        sender=op_sender,
        character_id=uuid.UUID(op_char_id) if (op_sender == "character" and op_char_id) else None,
        content=opening.get("content") or f"You find yourself at the start of: {premise}",
        is_proactive=False,
        state_snapshot=snapshot,
    )
    session.add(root)
    await session.flush()
    story.current_node_id = root.id
    await session.commit()

    await session.refresh(story)
    return story, characters, [root]


async def _generate_setup(premise: str) -> dict:
    """Call inference for the story setup JSON; fall back to a minimal setup on any failure."""
    try:
        raw = await complete(prompts.build_story_setup_messages(premise))
        setup = _parse_json_object(raw)
        chars = setup.get("characters")
        if isinstance(chars, list) and chars:
            # sanitize characters
            clean = [
                {"name": str(c["name"])[:80], "persona": str(c["persona"])[:600]}
                for c in chars
                if isinstance(c, dict) and c.get("name") and c.get("persona")
            ][:3]
            if clean:
                setup["characters"] = clean
                return setup
    except (InferenceError, KeyError, TypeError) as exc:  # noqa
        log.warning("story setup generation failed, using fallback: %s", exc)
    # Fallback so story creation never hard-fails (e.g. no inference endpoint yet).
    return {
        "title": "Untitled Story",
        "plot": {"act": 1, "location": "the beginning"},
        "characters": [
            {
                "name": "Companion",
                "persona": "A curious companion who reacts honestly to what you say and gently moves the story along.",
            }
        ],
        "opening": {
            "sender": "narrator",
            "character_name": None,
            "content": f"The story begins. {premise}",
        },
        "initial_affinity": {"Companion": 0},
    }


# --------------------------------------------------------------------------- reads
async def list_stories(session: AsyncSession, user_id: str) -> list[Story]:
    res = await session.execute(
        select(Story)
        .where(Story.user_id == uuid.UUID(str(user_id)))
        .order_by(Story.created_at.desc())
    )
    return list(res.scalars().all())


async def get_active_thread(
    session: AsyncSession, story_id: uuid.UUID, user_id: str
) -> tuple[Story, list[Character], list[Message]] | None:
    story = await _load_owned_story(session, story_id, user_id)
    if story is None:
        return None
    characters = await _characters(session, story_id)
    messages = await _thread_messages(session, story.current_node_id)
    return story, characters, messages


async def get_full_tree(
    session: AsyncSession, story_id: uuid.UUID, user_id: str
) -> tuple[Story, list[Character], list[Message]] | None:
    story = await _load_owned_story(session, story_id, user_id)
    if story is None:
        return None
    characters = await _characters(session, story_id)
    res = await session.execute(
        select(Message).where(Message.story_id == story_id).order_by(Message.created_at)
    )
    return story, characters, list(res.scalars().all())


async def branch_points(
    session: AsyncSession, story_id: uuid.UUID, user_id: str
) -> list[dict] | None:
    story = await _load_owned_story(session, story_id, user_id)
    if story is None:
        return None
    res = await session.execute(
        text(
            """
            select parent_id, count(*) as child_count
            from messages
            where story_id = cast(:sid as uuid) and parent_id is not null
            group by parent_id having count(*) > 1
            """
        ),
        {"sid": str(story_id)},
    )
    return [{"node_id": str(r[0]), "child_count": int(r[1])} for r in res.all()]


# --------------------------------------------------------------------------- interactive turn
@dataclass
class TurnContext:
    story_id: uuid.UUID
    user_id: str
    model: str
    sampling: dict
    state_header: str
    thread: list[prompts.ThreadItem]
    character_names: list[str]
    name_to_id: dict[str, str]
    prev_snapshot: dict
    last_user_content: str
    user_node_id: uuid.UUID
    parent_for_reply: uuid.UUID | None
    is_proactive: bool = False
    target_character: str | None = None
    events: list = field(default_factory=list)


async def _prepare_user_turn(story_id: uuid.UUID, user_id: str, content: str) -> TurnContext | None:
    async with SessionLocal() as session:
        story = await _load_owned_story(session, story_id, user_id)
        if story is None:
            return None
        characters = await _characters(session, story_id)
        char_names = {c.id: c.name for c in characters}
        existing = await _thread_messages(session, story.current_node_id)
        prev_snapshot = state_engine.normalize_snapshot(
            existing[-1].state_snapshot if existing else None
        )
        header = state_engine.compute_state_header(story, characters, prev_snapshot)

        user_node = Message(
            story_id=story.id,
            parent_id=story.current_node_id,
            sender="user",
            content=content,
            state_snapshot=prev_snapshot,
        )
        session.add(user_node)
        await session.flush()
        story.current_node_id = user_node.id
        story.last_user_message_at = utcnow()
        story.proactive_streak = 0
        await session.commit()

        thread_items = _thread_items(existing, char_names)
        thread_items.append({"sender": "user", "character_name": None, "content": content})
        return TurnContext(
            story_id=story.id,
            user_id=user_id,
            model=story.model,
            sampling=dict(story.sampling or {}),
            state_header=header,
            thread=thread_items,
            character_names=[c.name for c in characters],
            name_to_id={c.name: str(c.id) for c in characters},
            prev_snapshot=prev_snapshot,
            last_user_content=content,
            user_node_id=user_node.id,
            parent_for_reply=user_node.id,
        )


async def _update_state(ctx: TurnContext, reply_text: str) -> dict:
    """Best-effort: ask the model for a state delta and apply it. Never raises."""
    try:
        raw = await complete(
            prompts.build_state_update_messages(
                state_header=ctx.state_header,
                last_user=ctx.last_user_content,
                last_reply=reply_text,
            ),
            model=ctx.model,
            sampling=_STATE_SAMPLING,
        )
        delta = _parse_json_object(raw)
    except InferenceError as exc:
        log.info("state update skipped (inference): %s", exc)
        delta = {}
    return state_engine.apply_state_delta(ctx.prev_snapshot, delta, ctx.name_to_id)


async def _finalize_turn(
    ctx: TurnContext, sender: str, character_name: str | None, reply_text: str
) -> dict:
    new_snapshot = await _update_state(ctx, reply_text)
    async with SessionLocal() as session:
        story = await _load_owned_story(session, ctx.story_id, ctx.user_id)
        if story is None:
            raise InferenceError("story vanished mid-turn")
        char_id = None
        if sender == "character" and character_name:
            cid = ctx.name_to_id.get(character_name)
            char_id = uuid.UUID(cid) if cid else None
            if char_id is None:
                sender = "narrator"
        reply = Message(
            story_id=story.id,
            parent_id=ctx.parent_for_reply,
            sender=sender,
            character_id=char_id,
            content=reply_text,
            is_proactive=ctx.is_proactive,
            state_snapshot=new_snapshot,
        )
        session.add(reply)
        await session.flush()
        story.current_node_id = reply.id
        story.open_threads = list(new_snapshot.get("open_threads") or [])
        story.next_proactive_eligible_at = utcnow()  # cleared; idle threshold is the real gate
        await session.commit()
        await session.refresh(reply)
        return {"node": _msg_payload(reply), "state": new_snapshot}


def _sse(event: str, data: dict | str) -> dict:
    return {"event": event, "data": data if isinstance(data, str) else json.dumps(data)}


async def _run_generation(ctx: TurnContext) -> AsyncIterator[dict]:
    """Shared streaming + persistence for interactive AND regenerate turns.

    Streams the reply with live "Name:" speaker detection, then persists the node and evolves
    state. Yields: speaker, token*, state, done — or error.
    """
    messages = prompts.build_interactive_messages(state_header=ctx.state_header, thread=ctx.thread)
    sampling = SamplingParams.from_overrides(ctx.sampling)

    buffer = ""
    resolved = False
    sender: str = "narrator"
    cname: str | None = None
    clean_parts: list[str] = []

    try:
        async with inference_client() as client:
            async for tok in client.stream_chat(messages, model=ctx.model, sampling=sampling):
                if resolved:
                    clean_parts.append(tok)
                    yield _sse("token", {"t": tok})
                    continue
                buffer += tok
                if ":" in buffer:
                    s, n, rest = prompts.split_speaker(buffer, ctx.character_names)
                    sender, cname, resolved = s, n, True
                    yield _sse("speaker", {"sender": sender, "character": cname})
                    if rest:
                        clean_parts.append(rest)
                        yield _sse("token", {"t": rest})
                elif len(buffer) > _SPEAKER_PROBE_LIMIT:
                    resolved = True
                    sender, cname = "narrator", None
                    yield _sse("speaker", {"sender": sender, "character": None})
                    clean_parts.append(buffer)
                    yield _sse("token", {"t": buffer})
            if not resolved:  # short reply, never hit the probe limit
                sender, cname, rest = prompts.split_speaker(buffer, ctx.character_names)
                yield _sse("speaker", {"sender": sender, "character": cname})
                clean_parts.append(rest)
                yield _sse("token", {"t": rest})
    except InferenceError as exc:
        yield _sse("error", {"message": f"inference error: {exc}"})
        return

    full = "".join(clean_parts).strip()
    if not full:
        yield _sse("error", {"message": "empty reply from model"})
        return

    try:
        result = await _finalize_turn(ctx, sender, cname, full)
    except InferenceError as exc:
        yield _sse("error", {"message": str(exc)})
        return
    yield _sse("state", result["state"])
    yield _sse("done", result["node"])


async def stream_turn(story_id: uuid.UUID, user_id: str, content: str) -> AsyncIterator[dict]:
    """Append a user message and stream the reply over SSE, then persist + evolve state.

    Yields SSE events: user, speaker, token*, state, done — or error.
    """
    ctx = await _prepare_user_turn(story_id, user_id, content)
    if ctx is None:
        yield _sse("error", {"message": "story not found"})
        return
    yield _sse("user", {"id": str(ctx.user_node_id)})
    async for ev in _run_generation(ctx):
        yield ev


async def set_proactive(
    session: AsyncSession, story_id: uuid.UUID, user_id: str, enabled: bool
) -> Story | None:
    story = await _load_owned_story(session, story_id, user_id)
    if story is None:
        return None
    story.proactive_enabled = enabled
    await session.commit()
    await session.refresh(story)
    return story


# --------------------------------------------------------------------------- rewind
class InvalidNode(ValueError):
    """The node does not belong to the story or cannot be the requested operation's target."""


async def rewind(
    session: AsyncSession, story_id: uuid.UUID, user_id: str, node_id: uuid.UUID
) -> tuple[Story, list[Character], list[Message]] | None:
    """Point current_node_id at an earlier node and restore its state. Nothing is deleted.

    Returns the active thread up to the node, None if the story isn't found, or raises
    InvalidNode if the node doesn't belong to the story.
    """
    story = await _load_owned_story(session, story_id, user_id)
    if story is None:
        return None
    res = await session.execute(
        select(Message).where(Message.id == node_id, Message.story_id == story_id)
    )
    node = res.scalar_one_or_none()
    if node is None:
        raise InvalidNode("node does not belong to this story")

    story.current_node_id = node.id
    # Restore story-level open_threads from the node's snapshot (affinity/plot restore via snapshot).
    snap = state_engine.normalize_snapshot(node.state_snapshot)
    story.open_threads = list(snap.get("open_threads") or [])
    await session.commit()

    characters = await _characters(session, story_id)
    messages = await _thread_messages(session, node.id)
    return story, characters, messages


# --------------------------------------------------------------------------- regenerate
async def validate_regen_target(
    session: AsyncSession, story_id: uuid.UUID, user_id: str, node_id: uuid.UUID
) -> str:
    """Return 'ok' | 'notfound' | 'badnode' before opening a regenerate stream."""
    story = await _load_owned_story(session, story_id, user_id)
    if story is None:
        return "notfound"
    res = await session.execute(
        select(Message).where(Message.id == node_id, Message.story_id == story_id)
    )
    node = res.scalar_one_or_none()
    if node is None:
        return "notfound"
    if node.sender == "user":
        return "badnode"  # can only reroll a character/narrator reply
    return "ok"


async def _prepare_regen(
    story_id: uuid.UUID, user_id: str, node_id: uuid.UUID
) -> TurnContext | None:
    async with SessionLocal() as session:
        story = await _load_owned_story(session, story_id, user_id)
        if story is None:
            return None
        res = await session.execute(
            select(Message).where(Message.id == node_id, Message.story_id == story_id)
        )
        target = res.scalar_one_or_none()
        if target is None or target.sender == "user":
            return None

        characters = await _characters(session, story_id)
        char_names = {c.id: c.name for c in characters}
        parent_msgs = await _thread_messages(session, target.parent_id) if target.parent_id else []
        prev_snapshot = state_engine.normalize_snapshot(
            parent_msgs[-1].state_snapshot if parent_msgs else None
        )
        header = state_engine.compute_state_header(story, characters, prev_snapshot)
        thread_items = _thread_items(parent_msgs, char_names)
        last_user = (
            parent_msgs[-1].content if parent_msgs and parent_msgs[-1].sender == "user" else ""
        )
        return TurnContext(
            story_id=story.id,
            user_id=user_id,
            model=story.model,
            sampling=dict(story.sampling or {}),
            state_header=header,
            thread=thread_items,
            character_names=[c.name for c in characters],
            name_to_id={c.name: str(c.id) for c in characters},
            prev_snapshot=prev_snapshot,
            last_user_content=last_user,
            user_node_id=node_id,
            parent_for_reply=target.parent_id,
        )


async def stream_regenerate(
    story_id: uuid.UUID, user_id: str, node_id: uuid.UUID
) -> AsyncIterator[dict]:
    """Reroll a reply node: generate a new SIBLING (same parent) and switch to it. No deletion.

    Yields SSE events: regenerate, speaker, token*, state, done — or error.
    """
    ctx = await _prepare_regen(story_id, user_id, node_id)
    if ctx is None:
        yield _sse("error", {"message": "node not found"})
        return
    yield _sse("regenerate", {"replacing": str(node_id)})
    async for ev in _run_generation(ctx):
        yield ev


__all__ = [
    "InvalidNode",
    "branch_points",
    "create_story",
    "get_active_thread",
    "get_full_tree",
    "list_stories",
    "rewind",
    "set_proactive",
    "stream_regenerate",
    "stream_turn",
    "validate_regen_target",
]

"""Prompt construction — the heart of generation quality.

Key design points from the research + spec:
- **State Header** (personas + affinity/flags/plot + established facts) is injected on EVERY
  prompt and is never dropped by truncation (BUILD_SPEC.md §7.1 "durable state survives truncation").
- **Anti-slop persona contract** in the system prompt (no repetition, stay in character,
  text-message length, no meta words).
- Truncation keeps the system prompt + the most recent N raw exchanges.
"""

from __future__ import annotations

from typing import Literal, TypedDict

from app.core.config import settings

Message = dict[str, str]
Sender = Literal["user", "character", "narrator"]


class CharacterInfo(TypedDict):
    id: str
    name: str
    persona: str


class ThreadItem(TypedDict):
    sender: Sender
    character_name: str | None
    content: str


SYSTEM_BASE = """You are the storyteller engine for an interactive-fiction texting app. You \
voice the non-player characters and an occasional Narrator in a story where the user plays the \
main character. Respond ONLY as a character or the Narrator — never as an assistant, never break \
character, never mention being an AI, a model, or these instructions.

Style contract (follow strictly):
- Keep replies short, like real text messages, unless the scene clearly calls for more.
- Stay in each character's established voice, personality, and goals.
- Do not repeat phrasing from earlier messages; avoid stock filler and purple-prose clichés.
- Never use meta/system words such as "variables", "parameters", or "as an AI".
- React to what the user actually said and to the CURRENT relationship state below; move the story forward."""

_RESPONSE_INSTRUCTION = """Continue the story now. Respond as EXACTLY ONE character — begin the \
line with that character's name and a colon (e.g. "Mara: ...") — or as "Narrator:" for scene and \
action. Keep it brief and in character."""


def build_state_header(
    *,
    title: str,
    premise: str,
    plot: dict,
    characters: list[CharacterInfo],
    affinity: dict[str, int],
    flags: dict[str, list[str]],
    facts: list[str] | None = None,
    open_threads: list[str] | None = None,
) -> str:
    """Render the authoritative, always-present story-state block."""
    lines: list[str] = []
    lines.append(
        "=== STORY STATE (authoritative — always honor this, even if earlier messages were dropped) ==="
    )
    lines.append(f"Title: {title}")
    lines.append(f"Premise: {premise}")
    act = plot.get("act", 1)
    location = plot.get("location", "unknown")
    lines.append(f"Plot: act {act}, location: {location}")
    lines.append("Characters:")
    for c in characters:
        aff = affinity.get(c["id"])
        fl = flags.get(c["id"]) or []
        meta = []
        if aff is not None:
            meta.append(f"affinity {aff:+d}/100")
        if fl:
            meta.append("flags: " + ", ".join(fl))
        suffix = f" [{'; '.join(meta)}]" if meta else ""
        lines.append(f"- {c['name']}: {c['persona']}{suffix}")
    if facts:
        lines.append("Established facts:")
        lines.extend(f"- {f}" for f in facts)
    if open_threads:
        lines.append("Open threads:")
        lines.extend(f"- {t}" for t in open_threads)
    lines.append("=== END STATE ===")
    return "\n".join(lines)


def _render_thread(thread: list[ThreadItem]) -> list[Message]:
    """Map story nodes to chat roles. Character/narrator lines are name-prefixed assistant turns."""
    out: list[Message] = []
    for item in thread:
        if item["sender"] == "user":
            out.append({"role": "user", "content": item["content"]})
        else:
            speaker = item.get("character_name") or "Narrator"
            out.append({"role": "assistant", "content": f"{speaker}: {item['content']}"})
    return out


def _truncate(thread: list[ThreadItem]) -> list[ThreadItem]:
    """Keep the most recent N exchanges; the State Header carries durable context regardless."""
    keep = settings.context_keep_last_messages
    if len(thread) <= keep:
        return thread
    # Always keep the most recent `keep` items (oldest middle turns drop).
    return thread[-keep:]


def build_interactive_messages(*, state_header: str, thread: list[ThreadItem]) -> list[Message]:
    """Messages for an interactive user turn."""
    system = f"{SYSTEM_BASE}\n\n{state_header}\n\n{_RESPONSE_INSTRUCTION}"
    msgs: list[Message] = [{"role": "system", "content": system}]
    msgs.extend(_render_thread(_truncate(thread)))
    return msgs


def build_proactive_messages(
    *, state_header: str, thread_tail: list[ThreadItem], target_character_name: str
) -> list[Message]:
    """Messages for a proactive (character-initiated) turn."""
    instruction = (
        f"The user has been away for a while. As {target_character_name}, send ONE short, "
        f"in-character text reaching out FIRST — reference a real open thread or recent beat and "
        f"the current relationship tone. One or two sentences, like a real text message. "
        f'Begin the line with "{target_character_name}:".'
    )
    system = f"{SYSTEM_BASE}\n\n{state_header}\n\n{instruction}"
    msgs: list[Message] = [{"role": "system", "content": system}]
    msgs.extend(_render_thread(thread_tail[-6:]))
    return msgs


_SETUP_INSTRUCTION = """You are setting up a new interactive story from the user's premise. \
Output STRICT JSON only (no prose, no markdown fences) matching exactly:
{
  "title": "short evocative title",
  "plot": {"act": 1, "location": "where the opening takes place"},
  "characters": [{"name": "Name", "persona": "1-2 sentences: who they are, voice, goals"}],
  "opening": {"sender": "narrator" | "character", "character_name": "Name or null", "content": "the opening message the user sees"},
  "initial_affinity": {"Name": 0}
}
Create 1-3 vivid characters. The opening should hook the reader and invite a reply. \
initial_affinity maps each character name to an integer in -100..100 (start near 0)."""


def build_story_setup_messages(premise: str) -> list[Message]:
    return [
        {"role": "system", "content": _SETUP_INSTRUCTION},
        {"role": "user", "content": f"Premise: {premise}"},
    ]


_STATE_UPDATE_INSTRUCTION = """You maintain the structured state of an interactive story. Given \
the latest exchange and the current state, output STRICT JSON only (no prose, no markdown) with \
the CHANGES to apply. All keys are optional; output {} if nothing changed.
{
  "affinity_delta": {"CharacterName": -20..20},   // how this exchange shifted each character's feeling toward the user
  "add_flags": {"CharacterName": ["short_flag"]},  // new relationship/world flags (e.g. "knows_secret")
  "remove_flags": {"CharacterName": ["short_flag"]},
  "plot": {"act": 1, "location": "..."},           // only if the act or location changed
  "add_facts": ["a durable fact the story just established"],
  "open_threads": ["an unresolved thread the user might return to"]  // replaces the current list
}
Use only character names that appear in the state. Keep flags and facts short."""


def build_state_update_messages(
    *, state_header: str, last_user: str, last_reply: str
) -> list[Message]:
    user = (
        f"{state_header}\n\n"
        f"Latest exchange —\n"
        f"User: {last_user}\n"
        f"Story reply: {last_reply}\n\n"
        f"Output the JSON state changes."
    )
    return [
        {"role": "system", "content": _STATE_UPDATE_INSTRUCTION},
        {"role": "user", "content": user},
    ]


def split_speaker(text: str, known_names: list[str]) -> tuple[Sender, str | None, str]:
    """Parse a generated reply of the form 'Name: content' into (sender, character_name, content).

    Falls back to narrator when no known character prefix is present.
    """
    stripped = text.lstrip()
    if ":" in stripped:
        prefix, _, rest = stripped.partition(":")
        prefix_clean = prefix.strip()
        for name in known_names:
            if prefix_clean.lower() == name.lower():
                return "character", name, rest.strip()
        if prefix_clean.lower() in {"narrator", "narration"}:
            return "narrator", None, rest.strip()
    return "narrator", None, stripped

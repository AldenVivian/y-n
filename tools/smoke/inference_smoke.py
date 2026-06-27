"""Phase 1 acceptance: stream a completion through the backend inference client.

Usage:
    # point backend/.env (or env vars) at a running OpenAI-compatible endpoint, then:
    python tools/smoke/inference_smoke.py
"""

from __future__ import annotations

import asyncio
import pathlib
import sys

# Make the backend package importable without installing it.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "backend"))

from app.inference.client import InferenceError, stream_chat  # noqa: E402


async def main() -> int:
    messages = [
        {
            "role": "system",
            "content": "You voice characters in an interactive story. Stay in character; reply briefly.",
        },
        {"role": "user", "content": "I push open the tavern door. Who's inside?"},
    ]
    print("Streaming from inference endpoint...\n", flush=True)
    try:
        got_any = False
        async for token in stream_chat(messages):
            got_any = True
            print(token, end="", flush=True)
        print("\n\n[done]" if got_any else "\n[warning] empty stream")
        return 0 if got_any else 2
    except InferenceError as exc:
        print(f"\n[inference error] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))

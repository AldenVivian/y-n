"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import MessageBubble, { type BubbleRow } from "@/components/MessageBubble";
import Composer from "@/components/Composer";
import RelationshipBar from "@/components/RelationshipBar";
import SettingsPanel from "@/components/SettingsPanel";
import TypingDots from "@/components/TypingDots";
import { getStory, rewind, streamMessage, streamRegenerate, type StreamHandlers } from "@/lib/api";
import type { Character, Message, Sender, Story } from "@/lib/types";

function rowFromMessage(m: Message, characters: Character[]): BubbleRow {
  const ch = characters.find((c) => c.id === m.character_id);
  return {
    id: m.id,
    sender: m.sender,
    characterName: ch?.name ?? null,
    content: m.content,
    isProactive: m.is_proactive,
  };
}

export default function StoryPage({ params }: { params: { id: string } }) {
  const storyId = params.id;
  const [story, setStory] = useState<Story | null>(null);
  const [characters, setCharacters] = useState<Character[]>([]);
  const [rows, setRows] = useState<BubbleRow[]>([]);
  const [affinity, setAffinity] = useState<Record<string, number>>({});
  const [streaming, setStreaming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const scrollRef = useRef<HTMLDivElement>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const t = await getStory(storyId);
      setStory(t.story);
      setCharacters(t.characters);
      setRows(t.messages.map((m) => rowFromMessage(m, t.characters)));
      const last = t.messages[t.messages.length - 1];
      setAffinity((last?.state_snapshot?.affinity as Record<string, number>) ?? {});
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load story");
    } finally {
      setLoading(false);
    }
  }, [storyId]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [rows]);

  // Append a fresh streaming assistant row that subsequent tokens flow into.
  const startStreamingRow = useCallback(() => {
    setRows((prev) => [
      ...prev,
      { id: null, sender: "narrator" as Sender, characterName: null, content: "", streaming: true },
    ]);
  }, []);

  const makeHandlers = useCallback(
    (onFinished: () => void): StreamHandlers => ({
      onSpeaker: (sender, character) =>
        setRows((prev) => {
          const copy = [...prev];
          const last = copy[copy.length - 1];
          if (last?.streaming) {
            copy[copy.length - 1] = { ...last, sender: sender as Sender, characterName: character };
          }
          return copy;
        }),
      onToken: (t) =>
        setRows((prev) => {
          const copy = [...prev];
          const last = copy[copy.length - 1];
          if (last?.streaming) copy[copy.length - 1] = { ...last, content: last.content + t };
          return copy;
        }),
      onState: (state) => setAffinity((state?.affinity as Record<string, number>) ?? {}),
      onDone: (node) => {
        setRows((prev) => {
          const copy = [...prev];
          const last = copy[copy.length - 1];
          if (last?.streaming) {
            copy[copy.length - 1] = { ...last, id: node?.id ?? null, streaming: false };
          }
          return copy;
        });
        setStory((s) => (s ? { ...s, current_node_id: node?.id ?? s.current_node_id } : s));
        onFinished();
      },
      onError: (message) => {
        setError(message);
        setRows((prev) => prev.filter((r) => !r.streaming));
        onFinished();
      },
    }),
    [],
  );

  async function send(text: string) {
    if (streaming) return;
    setError(null);
    setStreaming(true);
    setRows((prev) => [
      ...prev,
      { id: null, sender: "user", characterName: null, content: text },
    ]);
    startStreamingRow();
    await streamMessage(storyId, text, makeHandlers(() => setStreaming(false)));
  }

  async function regenerateLast() {
    const lastAssistant = [...rows].reverse().find((r) => r.id && r.sender !== "user");
    if (!lastAssistant?.id || streaming) return;
    setError(null);
    setStreaming(true);
    setRows((prev) => {
      const idx = prev.findIndex((r) => r.id === lastAssistant.id);
      const trimmed = idx >= 0 ? prev.slice(0, idx) : prev;
      return [
        ...trimmed,
        { id: null, sender: "narrator" as Sender, characterName: null, content: "", streaming: true },
      ];
    });
    await streamRegenerate(storyId, lastAssistant.id, makeHandlers(() => setStreaming(false)));
  }

  async function doRewind(nodeId: string) {
    if (streaming) return;
    if (!confirm("Rewind to here? New messages will branch from this point (nothing is deleted).")) {
      return;
    }
    try {
      const t = await rewind(storyId, nodeId);
      setStory(t.story);
      setCharacters(t.characters);
      setRows(t.messages.map((m) => rowFromMessage(m, t.characters)));
      const last = t.messages[t.messages.length - 1];
      setAffinity((last?.state_snapshot?.affinity as Record<string, number>) ?? {});
    } catch (e) {
      setError(e instanceof Error ? e.message : "Rewind failed");
    }
  }

  const lastAssistantHasId = [...rows].reverse().find((r) => r.sender !== "user")?.id;
  const canRegenerate = !streaming && Boolean(lastAssistantHasId);

  return (
    <div className="mx-auto max-w-md">
      {/* Phone-framed chat surface */}
      <div className="flex h-[78vh] flex-col overflow-hidden rounded-[2rem] border border-ink/15 bg-paper shadow-xl">
        <div className="flex items-center justify-between border-b border-ink/10 bg-white/70 px-4 py-3">
          <Link href="/" className="text-sm text-ink/50 hover:text-ink">
            ‹ Stories
          </Link>
          <h1 className="truncate px-2 text-sm font-semibold">{story?.title ?? "…"}</h1>
          <button
            onClick={() => setSettingsOpen(true)}
            disabled={!story}
            className="text-ink/50 hover:text-ink disabled:opacity-30"
            aria-label="Settings"
          >
            ⚙
          </button>
        </div>

        {characters.length > 0 && <RelationshipBar characters={characters} affinity={affinity} />}

        <div ref={scrollRef} className="scroll-soft flex-1 overflow-y-auto px-3 py-3">
          {loading && <p className="text-center text-sm text-ink/40">Loading…</p>}
          {rows.map((row, i) => (
            <MessageBubble key={row.id ?? `streaming-${i}`} row={row} onRewind={doRewind}>
              {row.streaming && row.content === "" ? <TypingDots /> : null}
            </MessageBubble>
          ))}
          {error && (
            <p className="my-2 rounded-lg bg-red-50 px-3 py-2 text-center text-xs text-red-700">
              {error}
            </p>
          )}
        </div>

        {canRegenerate && (
          <div className="flex justify-center border-t border-ink/10 bg-white/40 py-1">
            <button
              onClick={regenerateLast}
              className="text-xs text-ink/50 hover:text-accent"
            >
              ↻ Regenerate last reply
            </button>
          </div>
        )}

        <Composer disabled={streaming || loading || !story} onSend={send} />
      </div>

      {settingsOpen && story && (
        <SettingsPanel story={story} onClose={() => setSettingsOpen(false)} />
      )}
    </div>
  );
}

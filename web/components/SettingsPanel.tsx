"use client";

import { useState } from "react";
import { exportStory, setProactive } from "@/lib/api";
import { enablePush } from "@/lib/push";
import type { Story } from "@/lib/types";

export default function SettingsPanel({
  story,
  onClose,
}: {
  story: Story;
  onClose: () => void;
}) {
  const [proactive, setProactiveState] = useState(story.proactive_enabled);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<string | null>(null);

  async function toggleProactive() {
    setBusy(true);
    try {
      const next = !proactive;
      await setProactive(story.id, next);
      setProactiveState(next);
      setNote(next ? "Characters may text you first." : "Proactive messages paused for this story.");
    } catch (e) {
      setNote(e instanceof Error ? e.message : "Failed to update.");
    } finally {
      setBusy(false);
    }
  }

  async function notifications() {
    setNote("Requesting permission…");
    const r = await enablePush();
    setNote(r.message);
  }

  async function doExport() {
    try {
      const data = await exportStory(story.id);
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${story.title.replace(/[^a-z0-9]+/gi, "-").toLowerCase()}.json`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      setNote(e instanceof Error ? e.message : "Export failed.");
    }
  }

  return (
    <div className="fixed inset-0 z-20 flex items-end justify-center bg-ink/30 p-4 sm:items-center">
      <div className="w-full max-w-sm rounded-2xl bg-white p-5 shadow-xl">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="font-semibold">Story settings</h2>
          <button onClick={onClose} className="text-ink/40 hover:text-ink">
            ✕
          </button>
        </div>

        <label className="flex items-center justify-between py-2">
          <span className="text-sm">
            Proactive messages
            <span className="block text-xs text-ink/50">Let characters text you first when idle.</span>
          </span>
          <button
            onClick={toggleProactive}
            disabled={busy}
            className={`relative h-6 w-11 rounded-full transition ${proactive ? "bg-accent" : "bg-ink/20"}`}
            aria-pressed={proactive}
          >
            <span
              className={`absolute top-0.5 h-5 w-5 rounded-full bg-white transition-all ${proactive ? "left-[22px]" : "left-0.5"}`}
            />
          </button>
        </label>

        <div className="mt-3 flex flex-col gap-2">
          <button
            onClick={notifications}
            className="rounded-xl border border-ink/15 px-3 py-2 text-sm hover:border-accent"
          >
            Enable push notifications
          </button>
          <button
            onClick={doExport}
            className="rounded-xl border border-ink/15 px-3 py-2 text-sm hover:border-accent"
          >
            Export story (JSON backup)
          </button>
        </div>

        {note && <p className="mt-3 text-xs text-ink/60">{note}</p>}
        <p className="mt-3 text-[11px] text-ink/40">Model: {story.model}</p>
      </div>
    </div>
  );
}

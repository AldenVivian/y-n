"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { createStory } from "@/lib/api";

const TEMPLATES = [
  "A new student at a magical boarding school where everyone has a secret.",
  "You wake on a drifting spaceship; the only voice is an AI insisting you're the captain.",
  "A rainy-night detective case in 1920s London, with a reluctant partner.",
  "Rival baristas in a small town, forced to share one temperamental espresso machine.",
];

export default function NewStoryForm() {
  const router = useRouter();
  const [premise, setPremise] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function create() {
    if (!premise.trim() || busy) return;
    setBusy(true);
    setError(null);
    try {
      const thread = await createStory(premise.trim());
      router.push(`/story/${thread.story.id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to create story");
      setBusy(false);
    }
  }

  return (
    <div className="rounded-2xl border border-ink/10 bg-white/70 p-5">
      <h2 className="font-semibold">Start a new story</h2>
      <p className="mt-1 text-sm text-ink/60">
        Describe a setting and scenario. Characters and an opening scene are generated for you.
      </p>
      <textarea
        value={premise}
        onChange={(e) => setPremise(e.target.value)}
        rows={3}
        placeholder="e.g. A new student at a magical boarding school where everyone has a secret…"
        className="mt-3 w-full resize-none rounded-xl border border-ink/15 bg-white px-3 py-2 text-sm outline-none focus:border-accent"
      />
      <div className="mt-2 flex flex-wrap gap-2">
        {TEMPLATES.map((t) => (
          <button
            key={t}
            onClick={() => setPremise(t)}
            className="rounded-full border border-ink/15 px-3 py-1 text-xs text-ink/70 hover:border-accent hover:text-accent"
          >
            {t.split(" ").slice(0, 4).join(" ")}…
          </button>
        ))}
      </div>
      {error && <p className="mt-2 text-sm text-red-600">{error}</p>}
      <button
        onClick={create}
        disabled={busy || !premise.trim()}
        className="mt-3 rounded-xl bg-accent px-4 py-2 text-sm font-medium text-white transition disabled:opacity-40"
      >
        {busy ? "Conjuring your story…" : "Begin →"}
      </button>
    </div>
  );
}

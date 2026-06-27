"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import NewStoryForm from "@/components/NewStoryForm";
import { listStories } from "@/lib/api";
import type { StorySummary } from "@/lib/types";

export default function Home() {
  const [stories, setStories] = useState<StorySummary[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    listStories()
      .then(setStories)
      .catch((e) => setError(e instanceof Error ? e.message : "Failed to load"))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="flex flex-col gap-6">
      <NewStoryForm />

      <section>
        <h2 className="mb-2 text-sm font-semibold uppercase tracking-wide text-ink/50">
          Your stories
        </h2>
        {loading && <p className="text-sm text-ink/50">Loading…</p>}
        {error && (
          <p className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-700">
            {error} — is the API running at {process.env.NEXT_PUBLIC_API_URL || "http://localhost:8080"}?
          </p>
        )}
        {!loading && !error && stories.length === 0 && (
          <p className="text-sm text-ink/50">No stories yet. Start one above.</p>
        )}
        <ul className="flex flex-col gap-2">
          {stories.map((s) => (
            <li key={s.id}>
              <Link
                href={`/story/${s.id}`}
                className="flex items-center justify-between rounded-xl border border-ink/10 bg-white/70 px-4 py-3 transition hover:border-accent"
              >
                <span className="font-medium">{s.title}</span>
                <span className="text-xs text-ink/40">
                  {new Date(s.created_at).toLocaleDateString()}
                </span>
              </Link>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}

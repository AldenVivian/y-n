"use client";

import { useEffect, useState } from "react";
import { authConfigured, supabase } from "@/lib/supabase";

export default function Login() {
  const [email, setEmail] = useState("");
  const [sessionEmail, setSessionEmail] = useState<string | null>(null);
  const [note, setNote] = useState<string | null>(null);

  useEffect(() => {
    if (!supabase) return;
    supabase.auth.getUser().then(({ data }) => setSessionEmail(data.user?.email ?? null));
  }, []);

  if (!authConfigured) {
    return (
      <div className="rounded-2xl border border-ink/10 bg-white/70 p-5">
        <h1 className="font-semibold">Account</h1>
        <p className="mt-2 text-sm text-ink/60">
          Supabase auth isn&apos;t configured, so the app is running in local dev mode — the backend
          treats requests as the seeded demo user (<code>DEV_USER_ID</code>). Set{" "}
          <code>NEXT_PUBLIC_SUPABASE_URL</code> and <code>NEXT_PUBLIC_SUPABASE_ANON_KEY</code> to
          enable real sign-in.
        </p>
      </div>
    );
  }

  async function sendLink() {
    if (!supabase || !email.trim()) return;
    const { error } = await supabase.auth.signInWithOtp({ email: email.trim() });
    setNote(error ? error.message : "Check your email for a magic link.");
  }

  async function signOut() {
    if (!supabase) return;
    await supabase.auth.signOut();
    setSessionEmail(null);
    setNote("Signed out.");
  }

  return (
    <div className="rounded-2xl border border-ink/10 bg-white/70 p-5">
      <h1 className="font-semibold">Account</h1>
      {sessionEmail ? (
        <div className="mt-2">
          <p className="text-sm text-ink/70">Signed in as {sessionEmail}</p>
          <button
            onClick={signOut}
            className="mt-3 rounded-xl border border-ink/15 px-3 py-2 text-sm hover:border-accent"
          >
            Sign out
          </button>
        </div>
      ) : (
        <div className="mt-2 flex flex-col gap-2">
          <input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@example.com"
            className="rounded-xl border border-ink/15 bg-white px-3 py-2 text-sm outline-none focus:border-accent"
          />
          <button
            onClick={sendLink}
            className="rounded-xl bg-accent px-4 py-2 text-sm font-medium text-white"
          >
            Send magic link
          </button>
        </div>
      )}
      {note && <p className="mt-3 text-sm text-ink/60">{note}</p>}
    </div>
  );
}

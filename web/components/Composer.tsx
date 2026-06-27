"use client";

import { useState } from "react";

export default function Composer({
  disabled,
  onSend,
}: {
  disabled: boolean;
  onSend: (text: string) => void;
}) {
  const [text, setText] = useState("");

  function submit() {
    const t = text.trim();
    if (!t || disabled) return;
    onSend(t);
    setText("");
  }

  return (
    <div className="flex items-end gap-2 border-t border-ink/10 bg-white/70 p-3">
      <textarea
        value={text}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            submit();
          }
        }}
        rows={1}
        placeholder={disabled ? "…" : "Type a message"}
        className="max-h-32 flex-1 resize-none rounded-2xl border border-ink/15 bg-white px-3.5 py-2 text-[15px] outline-none focus:border-accent"
      />
      <button
        onClick={submit}
        disabled={disabled || !text.trim()}
        className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-accent text-white transition disabled:opacity-40"
        aria-label="Send"
      >
        ↑
      </button>
    </div>
  );
}

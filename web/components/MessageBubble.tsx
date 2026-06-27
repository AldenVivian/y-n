"use client";

import { avatarColor, initials } from "@/lib/avatar";
import type { Sender } from "@/lib/types";

export interface BubbleRow {
  id: string | null; // null while streaming (not yet persisted)
  sender: Sender;
  characterName: string | null;
  content: string;
  isProactive?: boolean;
  streaming?: boolean;
}

export default function MessageBubble({
  row,
  onRewind,
  children,
}: {
  row: BubbleRow;
  onRewind?: (nodeId: string) => void;
  children?: React.ReactNode; // e.g. typing dots when content is empty
}) {
  if (row.sender === "narrator") {
    return (
      <div className="my-3 flex justify-center">
        <p className="max-w-[85%] text-center text-sm italic text-ink/55">
          {row.content}
          {children}
        </p>
      </div>
    );
  }

  const isUser = row.sender === "user";
  const canRewind = Boolean(row.id) && !row.streaming && onRewind;

  return (
    <div className={`group my-2 flex items-end gap-2 ${isUser ? "flex-row-reverse" : ""}`}>
      {!isUser && (
        <span
          className="grid h-8 w-8 shrink-0 place-items-center rounded-full text-xs font-semibold text-white"
          style={{ backgroundColor: avatarColor(row.characterName) }}
        >
          {initials(row.characterName)}
        </span>
      )}
      <div className={`flex max-w-[78%] flex-col ${isUser ? "items-end" : "items-start"}`}>
        {!isUser && row.characterName && (
          <span className="mb-0.5 flex items-center gap-1 px-1 text-xs text-ink/55">
            {row.characterName}
            {row.isProactive && (
              <span className="rounded-full bg-accent/15 px-1.5 py-0.5 text-[10px] text-accent">
                reached out
              </span>
            )}
          </span>
        )}
        <div
          className={`animate-bubble-in whitespace-pre-wrap rounded-2xl px-3.5 py-2 text-[15px] leading-snug shadow-sm ${
            isUser
              ? "rounded-br-md bg-accent text-white"
              : "rounded-bl-md bg-white text-ink"
          }`}
        >
          {row.content}
          {children}
        </div>
        {canRewind && (
          <button
            onClick={() => onRewind!(row.id!)}
            className="mt-0.5 px-1 text-[11px] text-ink/30 opacity-0 transition group-hover:opacity-100 hover:text-accent"
          >
            ↩ rewind to here
          </button>
        )}
      </div>
    </div>
  );
}

"use client";

import { getAccessToken } from "./supabase";
import type { Story, StorySummary, Thread } from "./types";

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8080";

async function headers(): Promise<Record<string, string>> {
  const h: Record<string, string> = { "Content-Type": "application/json" };
  const token = await getAccessToken();
  if (token) h["Authorization"] = `Bearer ${token}`;
  return h;
}

async function jsonFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API}${path}`, { ...init, headers: await headers() });
  if (!res.ok) {
    const body = await res.text().catch(() => "");
    throw new Error(`${res.status} ${res.statusText}: ${body.slice(0, 200)}`);
  }
  return (await res.json()) as T;
}

// ---- plain JSON endpoints ----
export const listStories = () => jsonFetch<StorySummary[]>("/stories");
export const getStory = (id: string) => jsonFetch<Thread>(`/stories/${id}`);
export const createStory = (premise: string, title?: string) =>
  jsonFetch<Thread>("/stories", { method: "POST", body: JSON.stringify({ premise, title }) });
export const rewind = (id: string, nodeId: string) =>
  jsonFetch<Thread>(`/stories/${id}/rewind`, {
    method: "POST",
    body: JSON.stringify({ node_id: nodeId }),
  });
export const setProactive = (id: string, enabled: boolean) =>
  jsonFetch<Story>(`/stories/${id}/proactive`, {
    method: "PATCH",
    body: JSON.stringify({ enabled }),
  });
export const exportStory = (id: string) => jsonFetch<unknown>(`/stories/${id}/export`);

// ---- SSE streaming (POST + fetch stream; native EventSource can't POST) ----
export interface StreamHandlers {
  onUser?: (id: string) => void;
  onRegenerate?: (replacing: string) => void;
  onSpeaker?: (sender: string, character: string | null) => void;
  onToken?: (t: string) => void;
  onState?: (state: any) => void;
  onDone?: (node: any) => void;
  onError?: (message: string) => void;
}

function dispatch(block: string, h: StreamHandlers): void {
  let event = "message";
  const dataLines: string[] = [];
  for (const line of block.split("\n")) {
    if (line.startsWith("event:")) event = line.slice(6).trim();
    else if (line.startsWith("data:")) dataLines.push(line.slice(5).replace(/^ /, ""));
  }
  const raw = dataLines.join("\n");
  let data: any = {};
  try {
    data = raw ? JSON.parse(raw) : {};
  } catch {
    data = {};
  }
  switch (event) {
    case "user":
      h.onUser?.(data.id);
      break;
    case "regenerate":
      h.onRegenerate?.(data.replacing);
      break;
    case "speaker":
      h.onSpeaker?.(data.sender, data.character ?? null);
      break;
    case "token":
      h.onToken?.(data.t ?? "");
      break;
    case "state":
      h.onState?.(data);
      break;
    case "done":
      h.onDone?.(data);
      break;
    case "error":
      h.onError?.(data.message ?? "unknown error");
      break;
  }
}

async function consumeSSE(res: Response, h: StreamHandlers): Promise<void> {
  if (!res.ok || !res.body) {
    h.onError?.(`HTTP ${res.status}`);
    return;
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  // eslint-disable-next-line no-constant-condition
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true }).replace(/\r/g, "");
    let idx: number;
    while ((idx = buffer.indexOf("\n\n")) >= 0) {
      const block = buffer.slice(0, idx);
      buffer = buffer.slice(idx + 2);
      if (block.trim()) dispatch(block, h);
    }
  }
  if (buffer.trim()) dispatch(buffer, h);
}

export async function streamMessage(
  id: string,
  content: string,
  h: StreamHandlers,
): Promise<void> {
  try {
    const res = await fetch(`${API}/stories/${id}/messages`, {
      method: "POST",
      headers: await headers(),
      body: JSON.stringify({ content }),
    });
    await consumeSSE(res, h);
  } catch (e) {
    h.onError?.(e instanceof Error ? e.message : "network error");
  }
}

export async function streamRegenerate(
  id: string,
  nodeId: string,
  h: StreamHandlers,
): Promise<void> {
  try {
    const res = await fetch(`${API}/stories/${id}/messages/${nodeId}/regenerate`, {
      method: "POST",
      headers: await headers(),
    });
    await consumeSSE(res, h);
  } catch (e) {
    h.onError?.(e instanceof Error ? e.message : "network error");
  }
}

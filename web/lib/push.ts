"use client";

import { getAccessToken } from "./supabase";

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8080";

function urlBase64ToUint8Array(base64: string): Uint8Array {
  const padding = "=".repeat((4 - (base64.length % 4)) % 4);
  const b64 = (base64 + padding).replace(/-/g, "+").replace(/_/g, "/");
  const raw = atob(b64);
  const out = new Uint8Array(raw.length);
  for (let i = 0; i < raw.length; i++) out[i] = raw.charCodeAt(i);
  return out;
}

export async function enablePush(): Promise<{ ok: boolean; message: string }> {
  if (typeof window === "undefined" || !("serviceWorker" in navigator) || !("PushManager" in window)) {
    return { ok: false, message: "Push notifications aren't supported in this browser." };
  }
  const vapid = process.env.NEXT_PUBLIC_VAPID_PUBLIC_KEY;
  if (!vapid) return { ok: false, message: "VAPID public key not configured." };

  const reg = await navigator.serviceWorker.register("/sw.js");
  const permission = await Notification.requestPermission();
  if (permission !== "granted") return { ok: false, message: "Notification permission denied." };

  const sub = await reg.pushManager.subscribe({
    userVisibleOnly: true,
    applicationServerKey: urlBase64ToUint8Array(vapid) as BufferSource,
  });

  const token = await getAccessToken();
  const h: Record<string, string> = { "Content-Type": "application/json" };
  if (token) h["Authorization"] = `Bearer ${token}`;
  const res = await fetch(`${API}/push/subscribe`, {
    method: "POST",
    headers: h,
    body: JSON.stringify(sub.toJSON()),
  });
  if (!res.ok) return { ok: false, message: `Subscription failed (${res.status}).` };
  return { ok: true, message: "Notifications enabled — characters can now text you first." };
}

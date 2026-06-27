const COLORS = ["#6d5ae6", "#e6655a", "#2e8bd0", "#3aa07a", "#d08a2e", "#b052c6"];

export function avatarColor(seed: string | null | undefined): string {
  const s = seed || "?";
  let h = 0;
  for (let i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) >>> 0;
  return COLORS[h % COLORS.length];
}

export function initials(name: string | null | undefined): string {
  return (name || "?").trim().charAt(0).toUpperCase() || "?";
}

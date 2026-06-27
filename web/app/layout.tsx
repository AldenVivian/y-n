import type { Metadata, Viewport } from "next";
import Link from "next/link";
import "./globals.css";

export const metadata: Metadata = {
  title: "Living Stories",
  description: "Text fictional characters in a branching story written for you.",
  manifest: "/manifest.webmanifest",
  appleWebApp: { capable: true, title: "Living Stories", statusBarStyle: "default" },
};

export const viewport: Viewport = {
  themeColor: "#6d5ae6",
  width: "device-width",
  initialScale: 1,
  maximumScale: 1,
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <header className="mx-auto flex max-w-3xl items-center justify-between px-4 py-4">
          <Link href="/" className="flex items-center gap-2 font-semibold tracking-tight">
            <span className="grid h-7 w-7 place-items-center rounded-lg bg-accent text-sm text-white">
              ✦
            </span>
            Living Stories
          </Link>
          <nav className="flex items-center gap-4 text-sm text-ink/70">
            <Link href="/" className="hover:text-ink">
              Stories
            </Link>
            <Link href="/login" className="hover:text-ink">
              Account
            </Link>
          </nav>
        </header>
        <main className="mx-auto max-w-3xl px-4 pb-16">{children}</main>
      </body>
    </html>
  );
}

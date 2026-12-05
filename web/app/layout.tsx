import type { Metadata } from "next";
import Link from "next/link";
import { RunWatcherProvider } from "@/lib/runWatcher";
import "./globals.css";

export const metadata: Metadata = {
  title: "SefaStack",
  description: "Train an honest trade filter for your MetaTrader 5 Expert Advisor.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <header className="border-b border-slate-200 bg-white">
          <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3">
            <Link href="/projects" className="text-lg font-semibold text-brand-600">
              SefaStack
            </Link>
            <nav className="flex items-center gap-4 text-sm">
              <Link href="/setup" className="hover:text-brand-600">Setup</Link>
              <Link href="/projects" className="hover:text-brand-600">Projects</Link>
            </nav>
          </div>
        </header>
        <main className="mx-auto max-w-6xl px-4 py-6">
          <RunWatcherProvider>{children}</RunWatcherProvider>
        </main>
        <footer className="mx-auto max-w-6xl px-4 py-6 text-xs text-slate-400">
          SefaStack is a research tool, not financial advice. Results are historical.
        </footer>
      </body>
    </html>
  );
}

"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { api } from "./api";
import { getToken } from "./auth";

type ToastKind = "success" | "error" | "info";

interface Toast {
  id: number;
  kind: ToastKind;
  title: string;
  message?: string;
  href?: string;
}

interface RunWatcherValue {
  watchRun: (runId: string) => void;
  notify: (kind: ToastKind, title: string, message?: string, href?: string) => void;
}

const RunWatcherContext = createContext<RunWatcherValue | null>(null);

export function useRunWatcher(): RunWatcherValue {
  const ctx = useContext(RunWatcherContext);
  if (!ctx) throw new Error("useRunWatcher must be used inside RunWatcherProvider");
  return ctx;
}

export function RunWatcherProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const watchedRef = useRef<Map<string, string>>(new Map());

  const dismiss = useCallback((id: number) => {
    setToasts((t) => t.filter((x) => x.id !== id));
  }, []);

  const push = useCallback(
    (t: Omit<Toast, "id">) => {
      const id = Date.now() + Math.random();
      setToasts((prev) => [...prev, { ...t, id }]);
      setTimeout(() => dismiss(id), 9000);
    },
    [dismiss]
  );

  const notify = useCallback(
    (kind: ToastKind, title: string, message?: string, href?: string) => {
      push({ kind, title, message, href });
    },
    [push]
  );

  const watchRun = useCallback((runId: string) => {
    if (!watchedRef.current.has(runId)) {
      watchedRef.current.set(runId, "queued");
    }
  }, []);

  // Scan the user's projects for in-progress runs and add them to the watchlist.
  // Runs on load so a page refresh does not lose active runs, and periodically to
  // catch runs started elsewhere (or just after sign-in).
  const discoverActiveRuns = useCallback(async () => {
    const token = getToken();
    if (!token) return;
    try {
      const projects = await api<{ id: string }[]>("/api/projects", { token });
      await Promise.all(
        projects.map(async (p) => {
          try {
            const runs = await api<{ id: string; status: string }[]>(
              "/api/projects/" + p.id + "/runs",
              { token }
            );
            for (const run of runs) {
              if (run.status === "queued" || run.status === "training") {
                watchRun(run.id);
              }
            }
          } catch {
            // skip a project that failed to load
          }
        })
      );
    } catch {
      // not signed in, or transient error
    }
  }, [watchRun]);

  useEffect(() => {
    discoverActiveRuns();
    const t = setInterval(discoverActiveRuns, 30000);
    return () => clearInterval(t);
  }, [discoverActiveRuns]);

  // Poll every watched run regardless of the current page (provider lives at the root).
  useEffect(() => {
    const t = setInterval(async () => {
      const token = getToken();
      if (!token || watchedRef.current.size === 0) return;
      for (const runId of Array.from(watchedRef.current.keys())) {
        try {
          const run = await api<{
            id: string;
            project_id: string;
            status: string;
            verdict: string | null;
            error: string | null;
          }>("/api/runs/" + runId, { token });
          if (run.status === "ready" || run.status === "failed") {
            watchedRef.current.delete(runId);
            if (run.status === "ready") {
              notify(
                "success",
                "Test complete",
                "Verdict: " + (run.verdict ? run.verdict.replace("_", " ") : "unknown"),
                "/runs/" + run.id + "/report?from=" + run.project_id
              );
            } else {
              notify("error", "Test failed", run.error || "The training run failed.");
            }
          }
        } catch {
          // transient network error; keep watching
        }
      }
    }, 4000);
    return () => clearInterval(t);
  }, [notify]);

  return (
    <RunWatcherContext.Provider value={{ watchRun, notify }}>
      {children}
      <div className="fixed bottom-4 right-4 z-[100] flex w-80 flex-col gap-2">
        {toasts.map((t) => (
          <div
            key={t.id}
            className={
              "rounded-lg border bg-white p-4 shadow-lg " +
              (t.kind === "error"
                ? "border-l-4 border-l-red-500"
                : t.kind === "success"
                ? "border-l-4 border-l-green-500"
                : "border-l-4 border-l-brand-500")
            }
          >
            <div className="flex items-start justify-between gap-2">
              <div className="text-sm font-semibold">{t.title}</div>
              <button
                onClick={() => dismiss(t.id)}
                aria-label="Dismiss"
                className="text-slate-400 hover:text-slate-600"
              >
                &times;
              </button>
            </div>
            {t.message && <div className="mt-1 text-sm text-slate-600">{t.message}</div>}
            {t.href && (
              <a href={t.href} className="mt-2 inline-block text-sm font-medium text-brand-600 hover:underline">
                View report &rarr;
              </a>
            )}
          </div>
        ))}
      </div>
    </RunWatcherContext.Provider>
  );
}

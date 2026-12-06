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
import { Button, Modal, Space, Typography } from "antd";
import { CheckCircleFilled, CloseCircleFilled, InfoCircleFilled } from "@ant-design/icons";
import { useRouter } from "next/navigation";
import { api } from "./api";
import { getToken } from "./auth";

type NotifyKind = "success" | "error" | "info";

interface Notification {
  kind: NotifyKind;
  title: string;
  message?: string;
  href?: string;
}

interface RunWatcherValue {
  watchRun: (runId: string) => void;
  notify: (kind: NotifyKind, title: string, message?: string, href?: string) => void;
}

const RunWatcherContext = createContext<RunWatcherValue | null>(null);

export function useRunWatcher(): RunWatcherValue {
  const ctx = useContext(RunWatcherContext);
  if (!ctx) throw new Error("useRunWatcher must be used inside RunWatcherProvider");
  return ctx;
}

const ICON: Record<NotifyKind, ReactNode> = {
  success: <CheckCircleFilled style={{ color: "#1F9D55", fontSize: 22 }} />,
  error: <CloseCircleFilled style={{ color: "#cf1322", fontSize: 22 }} />,
  info: <InfoCircleFilled style={{ color: "#1B7F8E", fontSize: 22 }} />,
};

export function RunWatcherProvider({ children }: { children: ReactNode }) {
  const router = useRouter();
  const [notification, setNotification] = useState<Notification | null>(null);
  const watchedRef = useRef<Map<string, string>>(new Map());

  const notify = useCallback((kind: NotifyKind, title: string, message?: string, href?: string) => {
    setNotification({ kind, title, message, href });
  }, []);

  const watchRun = useCallback((runId: string) => {
    if (!watchedRef.current.has(runId)) {
      watchedRef.current.set(runId, "queued");
    }
  }, []);

  // Scan the user's projects for in-progress runs and add them to the watchlist.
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

  function close() {
    setNotification(null);
  }

  function openReport() {
    if (!notification?.href) return;
    const href = notification.href;
    setNotification(null);
    router.push(href);
  }

  return (
    <RunWatcherContext.Provider value={{ watchRun, notify }}>
      {children}
      <Modal
        open={notification !== null}
        onCancel={close}
        title={notification?.title}
        footer={[
          <Button key="close" onClick={close}>
            Close
          </Button>,
          notification?.href ? (
            <Button key="view" type="primary" onClick={openReport}>
              View report
            </Button>
          ) : null,
        ]}
      >
        {notification && (
          <Space align="start" size={12}>
            {ICON[notification.kind]}
            <Typography.Paragraph style={{ marginBottom: 0, whiteSpace: "pre-wrap" }}>
              {notification.message}
            </Typography.Paragraph>
          </Space>
        )}
      </Modal>
    </RunWatcherContext.Provider>
  );
}

"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { Alert, Button, Card, Empty, List, Progress, Typography } from "antd";
import { api } from "@/lib/api";
import { useToken } from "@/lib/useToken";
import StatusBadge from "@/components/StatusBadge";
import type { Project, Run } from "@/lib/types";
import { isActiveRun, runProgress } from "@/lib/runProgress";

export default function RunsPage() {
  const token = useToken();
  const [runs, setRuns] = useState<Run[]>([]);
  const [projects, setProjects] = useState<Record<string, string>>({});
  const [error, setError] = useState("");

  const hasActiveRef = useRef(false);

  const load = useCallback(async () => {
    if (!token) return;
    try {
      const [rs, ps] = await Promise.all([api<Run[]>("/api/runs", { token }), api<Project[]>("/api/projects", { token })]);
      setRuns(rs);
      const map: Record<string, string> = {};
      for (const p of ps) map[p.id] = p.name;
      setProjects(map);
      hasActiveRef.current = rs.some((r) => isActiveRun(r.status));
    } catch (e) {
      setError((e as Error).message);
    }
  }, [token]);

  useEffect(() => {
    if (token) load();
    const t = setInterval(() => {
      if (hasActiveRef.current) load();
    }, 4000);
    return () => clearInterval(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token, load]);

  if (token === undefined) return <div style={{ textAlign: "center", padding: 48 }}>Loading…</div>;
  if (token === null)
    return (
      <Typography.Paragraph style={{ textAlign: "center", padding: 48 }}>
        Please <Link href="/login">sign in</Link> to continue.
      </Typography.Paragraph>
    );
  if (error) return <Alert type="error" message={error} showIcon />;

  return (
    <div>
      <Typography.Title level={4} style={{ marginTop: 0 }}>
        Runs
      </Typography.Title>
      <Card>
        {runs.length === 0 ? (
          <Empty description="No runs yet." />
        ) : (
          <List
            dataSource={runs}
            renderItem={(r) => (
              <List.Item
                extra={
                  r.status === "ready" && (
                    <>
                      <Link href={"/runs/" + r.id + "/report?from=" + r.project_id}>
                        <Button style={{ marginRight: 8 }}>Report</Button>
                      </Link>
                      <Link href={"/runs/" + r.id + "/download?from=" + r.project_id}>
                        <Button type="primary">Download</Button>
                      </Link>
                    </>
                  )
                }
              >
                <List.Item.Meta
                  title={
                    <>
                      <StatusBadge status={r.status} />
                      {r.verdict && <span style={{ marginLeft: 8, textTransform: "capitalize" }}>{r.verdict.replace("_", " ")}</span>}
                      {r.version > 1 && <span style={{ marginLeft: 8, color: "rgba(0,0,0,0.45)", fontSize: 12 }}>v{r.version} · updated</span>}
                    </>
                  }
                  description={
                    <>
                      <div>
                        <Link href={"/projects/" + r.project_id}>{projects[r.project_id] ?? "Strategy"}</Link>
                        <span style={{ marginLeft: 8, color: "rgba(0,0,0,0.45)" }}>seed {r.seed}</span>
                      </div>
                      {r.expectancy != null && (
                        <span>
                          <strong>expectancy</strong> {r.expectancy.toFixed(2)}
                        </span>
                      )}
                      {r.net_profit != null && (
                        <span style={{ marginLeft: 8 }}>
                          <strong>net</strong> {r.net_profit.toFixed(2)}
                        </span>
                      )}
                      {r.n_kept != null && (
                        <span style={{ marginLeft: 8 }}>
                          {r.n_kept} <strong>trades kept</strong>
                        </span>
                      )}
                      {r.notes && <div style={{ marginTop: 4, fontStyle: "italic" }}>{r.notes}</div>}
                      {r.status === "failed" && r.error && (
                        <div style={{ marginTop: 4, color: "#cf1322", fontSize: 12 }}>{r.error}</div>
                      )}
                      {isActiveRun(r.status) && (
                        <Progress
                          size="small"
                          percent={runProgress(r.status).percent}
                          status={runProgress(r.status).status}
                          style={{ maxWidth: 240, marginTop: 8 }}
                        />
                      )}
                      <div>{new Date(r.created_at).toLocaleString()}</div>
                    </>
                  }
                />
              </List.Item>
            )}
          />
        )}
      </Card>
    </div>
  );
}

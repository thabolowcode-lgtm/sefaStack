"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Alert, Button, Card, Empty, List, Progress, Typography } from "antd";
import { api } from "@/lib/api";
import { useToken } from "@/lib/useToken";
import StatusBadge from "@/components/StatusBadge";
import type { Project, Run } from "@/lib/types";

export default function RunsPage() {
  const token = useToken();
  const [runs, setRuns] = useState<Run[]>([]);
  const [projects, setProjects] = useState<Record<string, string>>({});
  const [error, setError] = useState("");

  useEffect(() => {
    if (!token) return;
    Promise.all([api<Run[]>("/api/runs", { token }), api<Project[]>("/api/projects", { token })])
      .then(([rs, ps]) => {
        setRuns(rs);
        const map: Record<string, string> = {};
        for (const p of ps) map[p.id] = p.name;
        setProjects(map);
      })
      .catch((e) => setError((e as Error).message));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token]);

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
                      {(r.status === "queued" || r.status === "training") && (
                        <Progress size="small" style={{ maxWidth: 240, marginTop: 8 }} />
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

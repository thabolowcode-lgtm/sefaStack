"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Alert, Button, Card, Empty, List, Typography } from "antd";
import { api } from "@/lib/api";
import { useToken } from "@/lib/useToken";
import type { Project, Run } from "@/lib/types";

export default function ReportsPage() {
  const token = useToken();
  const [runs, setRuns] = useState<Run[]>([]);
  const [projects, setProjects] = useState<Record<string, string>>({});
  const [error, setError] = useState("");

  useEffect(() => {
    if (!token) return;
    Promise.all([api<Run[]>("/api/runs", { token }), api<Project[]>("/api/projects", { token })])
      .then(([rs, ps]) => {
        setRuns(rs.filter((r) => r.status === "ready"));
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
        Reports
      </Typography.Title>
      <Card>
        {runs.length === 0 ? (
          <Empty description="No reports yet. Complete a run to see its report here." />
        ) : (
          <List
            dataSource={runs}
            renderItem={(r) => (
              <List.Item
                extra={
                  <Link href={"/runs/" + r.id + "/report?from=" + r.project_id}>
                    <Button>View report</Button>
                  </Link>
                }
              >
                <List.Item.Meta
                  title={
                    <>
                      <Link href={"/projects/" + r.project_id}>{projects[r.project_id] ?? "Strategy"}</Link>
                      {r.verdict && <span style={{ marginLeft: 8, textTransform: "capitalize" }}>{r.verdict.replace("_", " ")}</span>}
                    </>
                  }
                  description={
                    <>
                      {r.expectancy != null && <span><strong>expectancy</strong> {r.expectancy.toFixed(2)}</span>}
                      {r.net_profit != null && <span style={{ marginLeft: 8 }}><strong>net</strong> {r.net_profit.toFixed(2)}</span>}
                      {r.n_kept != null && <span style={{ marginLeft: 8 }}>{r.n_kept} <strong>trades kept</strong></span>}
                      {r.notes && <div style={{ marginTop: 4, fontStyle: "italic" }}>{r.notes}</div>}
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

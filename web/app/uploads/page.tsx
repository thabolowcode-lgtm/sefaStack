"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Alert, Card, Empty, List, Typography } from "antd";
import { api } from "@/lib/api";
import { useToken } from "@/lib/useToken";
import StatusBadge from "@/components/StatusBadge";
import type { Dataset, Project } from "@/lib/types";

export default function UploadsPage() {
  const token = useToken();
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [projects, setProjects] = useState<Record<string, string>>({});
  const [error, setError] = useState("");

  useEffect(() => {
    if (!token) return;
    Promise.all([api<Dataset[]>("/api/datasets", { token }), api<Project[]>("/api/projects", { token })])
      .then(([ds, ps]) => {
        setDatasets(ds);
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
        Uploads
      </Typography.Title>
      <Card>
        {datasets.length === 0 ? (
          <Empty description="No uploads yet." />
        ) : (
          <List
            dataSource={datasets}
            renderItem={(d) => (
              <List.Item extra={<StatusBadge status={d.status} />}>
                <List.Item.Meta
                  title={<strong>{d.filename}</strong>}
                  description={
                    <>
                      <div>
                        {d.symbol ? d.symbol : ""}
                        {d.n_trades != null ? " · " + d.n_trades + " trades" : ""}
                      </div>
                      <div>
                        <Link href={"/projects/" + d.project_id}>{projects[d.project_id] ?? "Strategy"}</Link>
                        {" · "}
                        {new Date(d.created_at).toLocaleString()}
                      </div>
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

"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Alert, Button, Card, Empty, List, Typography } from "antd";
import { PlusOutlined } from "@ant-design/icons";
import { api } from "@/lib/api";
import { useToken } from "@/lib/useToken";
import Modal from "@/components/Modal";
import ProjectForm, { type ProjectFormValues } from "@/components/ProjectForm";
import type { Project } from "@/lib/types";

export default function ProjectsPage() {
  const router = useRouter();
  const token = useToken();
  const [projects, setProjects] = useState<Project[]>([]);
  const [creating, setCreating] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    if (!token) return;
    try {
      setProjects(await api<Project[]>("/api/projects", { token }));
    } catch (e) {
      setError((e as Error).message);
    }
  }, [token]);

  useEffect(() => {
    if (token) load();
  }, [token, load]);

  async function createProject(values: ProjectFormValues) {
    if (!token) return;
    setBusy(true);
    setError("");
    try {
      const p = await api<Project>("/api/projects", { method: "POST", token, body: JSON.stringify(values) });
      setCreating(false);
      router.push("/projects/" + p.id);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  if (token === undefined) return <div style={{ textAlign: "center", padding: 48 }}>Loading…</div>;
  if (token === null)
    return (
      <Typography.Paragraph style={{ textAlign: "center", padding: 48 }}>
        Please <Link href="/login">sign in</Link> to continue.
      </Typography.Paragraph>
    );

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16 }}>
        <Typography.Title level={4} style={{ margin: 0 }}>
          Strategies
        </Typography.Title>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => { setError(""); setCreating(true); }}>
          New strategy
        </Button>
      </div>

      {error && !creating && <Alert type="error" message={error} showIcon style={{ marginBottom: 16 }} />}

      <Card>
        {projects.length === 0 ? (
          <Empty description="No strategies yet. Click “New strategy” to create one." />
        ) : (
          <List
            dataSource={projects}
            renderItem={(p) => (
              <List.Item>
                <List.Item.Meta
                  title={<Link href={"/projects/" + p.id}>{p.name}</Link>}
                  description={p.symbol + " · " + p.timeframe}
                />
              </List.Item>
            )}
          />
        )}
      </Card>

      <Modal open={creating} onClose={() => setCreating(false)} title="New strategy">
        <ProjectForm submitLabel="Create strategy" busy={busy} onSubmit={createProject} />
        {error && <Alert type="error" message={error} showIcon style={{ marginTop: 12 }} />}
      </Modal>
    </div>
  );
}

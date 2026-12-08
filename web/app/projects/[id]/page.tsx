"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Alert, Button, Card, Empty, List, Progress, Space, Tag, Typography } from "antd";
import { EditOutlined, UploadOutlined, ExperimentOutlined, DeleteOutlined, ArrowLeftOutlined, ReloadOutlined } from "@ant-design/icons";
import { api } from "@/lib/api";
import { useToken } from "@/lib/useToken";
import { useRunWatcher } from "@/lib/runWatcher";
import StatusBadge from "@/components/StatusBadge";
import Modal from "@/components/Modal";
import ProjectForm, { type ProjectFormValues } from "@/components/ProjectForm";
import RunLogModal from "@/components/RunLogModal";
import UploadCsvModal from "@/components/UploadCsvModal";
import CompareRunsModal from "@/components/CompareRunsModal";
import CombineConfigModal from "@/components/CombineConfigModal";
import type { Project, Run } from "@/lib/types";
import { isActiveRun, runProgress } from "@/lib/runProgress";

interface Dataset {
  id: string;
  filename: string;
  description: string | null;
  status: string;
  symbol: string | null;
  n_trades: number | null;
  created_at: string;
}

export default function ProjectDetailPage({ params }: { params: { id: string } }) {
  const router = useRouter();
  const token = useToken();
  const { watchRun } = useRunWatcher();
  const [project, setProject] = useState<Project | null>(null);
  const [runs, setRuns] = useState<Run[]>([]);
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [loadError, setLoadError] = useState("");
  const [error, setError] = useState("");
  const [editing, setEditing] = useState(false);
  const [confirmingDelete, setConfirmingDelete] = useState(false);
  const [busy, setBusy] = useState(false);
  const [logRun, setLogRun] = useState<Run | null>(null);
  const [uploading, setUploading] = useState(false);
  const [productionBusyId, setProductionBusyId] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const [comparing, setComparing] = useState(false);
  const [combiningConfig, setCombiningConfig] = useState(false);

  const hasActiveRef = useRef(false);

  const load = useCallback(async () => {
    if (!token) return;
    try {
      const [p, r, d] = await Promise.all([
        api<Project>("/api/projects/" + params.id, { token }),
        api<Run[]>("/api/projects/" + params.id + "/runs", { token }),
        api<Dataset[]>("/api/projects/" + params.id + "/datasets", { token }),
      ]);
      setProject(p);
      setRuns(r);
      setDatasets(d);
      hasActiveRef.current = r.some((run) => isActiveRun(run.status));
      for (const run of r) {
        if (isActiveRun(run.status)) watchRun(run.id);
      }
    } catch (e) {
      setLoadError((e as Error).message);
    }
  }, [token, params.id, watchRun]);

  useEffect(() => {
    if (token) load();
    const t = setInterval(() => {
      if (hasActiveRef.current) load();
    }, 4000);
    return () => clearInterval(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token, load]);

  async function updateProject(values: ProjectFormValues) {
    if (!token) return;
    setBusy(true);
    setError("");
    try {
      const p = await api<Project>("/api/projects/" + params.id, { method: "PATCH", token, body: JSON.stringify(values) });
      setProject(p);
      setEditing(false);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function deleteProject() {
    if (!token || !project) return;
    setBusy(true);
    setError("");
    try {
      await api("/api/projects/" + project.id, { method: "DELETE", token });
      router.push("/projects");
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }

  async function setProduction(runId: string) {
    if (!token || !project || productionBusyId) return;
    setError("");
    setProductionBusyId(runId);
    try {
      await api("/api/projects/" + project.id + "/production", {
        method: "POST",
        token,
        body: JSON.stringify({ run_id: runId }),
      });
      await load();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setProductionBusyId(null);
    }
  }

  async function refresh() {
    setRefreshing(true);
    try {
      await load();
    } finally {
      setRefreshing(false);
    }
  }

  if (token === undefined) return <div style={{ textAlign: "center", padding: 48 }}>Loading…</div>;
  if (token === null)
    return (
      <Typography.Paragraph style={{ textAlign: "center", padding: 48 }}>
        Please <Link href="/login">sign in</Link> to continue.
      </Typography.Paragraph>
    );
  if (loadError) return <Alert type="error" message={loadError} showIcon />;
  if (!project) return <div style={{ textAlign: "center", padding: 48 }}>Loading…</div>;

  const sortedRuns = [...runs].sort((a, b) => (b.created_at < a.created_at ? -1 : 1));
  const hasActiveRun = runs.some((r) => isActiveRun(r.status));

  return (
    <Space direction="vertical" size="large" style={{ width: "100%" }}>
      <div>
        <Link href="/projects">
          <Button type="link" icon={<ArrowLeftOutlined />} style={{ paddingLeft: 0 }}>
            Strategies
          </Button>
        </Link>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 16, flexWrap: "wrap" }}>
          <div>
            <Typography.Title level={4} style={{ margin: "0 0 4px" }}>
              {project.name}
            </Typography.Title>
            {project.description && <Typography.Paragraph type="secondary" style={{ maxWidth: 560, marginBottom: 4 }}>{project.description}</Typography.Paragraph>}
            <Typography.Text type="secondary">
              {project.symbol} · {project.timeframe}
            </Typography.Text>
          </div>
          <Space wrap>
            <Button icon={<EditOutlined />} onClick={() => { setError(""); setEditing(true); }}>
              Edit
            </Button>
            <Button type="primary" icon={<UploadOutlined />} onClick={() => setUploading(true)}>
              Upload logger CSV
            </Button>
            <Link href={"/projects/" + project.id + "/experiments"}>
              <Button icon={<ExperimentOutlined />}>Run another test</Button>
            </Link>
            <Button danger type="text" icon={<DeleteOutlined />} onClick={() => setConfirmingDelete(true)}>
              Delete
            </Button>
          </Space>
        </div>
      </div>

      <Card
        title="Past runs"
        extra={
          <Space>
            <Button onClick={() => setComparing(true)}>Compare</Button>
            <Button onClick={() => setCombiningConfig(true)}>Combine models</Button>
            <Button icon={<ReloadOutlined />} onClick={refresh} loading={refreshing}>
              Refresh
            </Button>
          </Space>
        }
      >
        {sortedRuns.length === 0 ? (
          <Empty description="No runs yet. Upload a logger CSV to train your first filter." />
        ) : (
          <List
            dataSource={sortedRuns}
            renderItem={(r) => (
              <List.Item
                extra={
                  <Space>
                    <Button onClick={() => setLogRun(r)}>Log</Button>
                    {r.status === "ready" && (
                      <Link href={"/runs/" + r.id + "/report?from=" + project.id}>
                        <Button>Report</Button>
                      </Link>
                    )}
                    {r.status === "ready" && (
                      <Link href={"/runs/" + r.id + "/download?from=" + project.id}>
                        <Button type="primary">Download</Button>
                      </Link>
                    )}
                    {r.status === "ready" && project.production_run_id !== r.id && (
                      <Button loading={productionBusyId === r.id} onClick={() => setProduction(r.id)}>
                        {project.production_run_id ? "Roll back to this" : "Make production"}
                      </Button>
                    )}
                  </Space>
                }
              >
                <List.Item.Meta
                  title={
                    <>
                      <StatusBadge status={r.status} />
                      {r.verdict && <span style={{ marginLeft: 8, textTransform: "capitalize" }}>{r.verdict.replace("_", " ")}</span>}
                      {r.version > 1 && <span style={{ marginLeft: 8, color: "rgba(0,0,0,0.45)", fontSize: 12 }}>v{r.version} · updated</span>}
                      {project.production_run_id === r.id && <Tag color="green" style={{ marginLeft: 8 }}>Production</Tag>}
                      <span style={{ marginLeft: 8, color: "rgba(0,0,0,0.45)", fontSize: 12 }}>seed {r.seed}</span>
                    </>
                  }
                  description={
                    <>
                      <div>
                        {r.expectancy != null && <span><strong>expectancy</strong> {r.expectancy.toFixed(2)}</span>}
                        {r.net_profit != null && <span style={{ marginLeft: 8 }}><strong>net</strong> {r.net_profit.toFixed(2)}</span>}
                        {r.n_kept != null && <span style={{ marginLeft: 8 }}>{r.n_kept} <strong>trades kept</strong></span>}
                      </div>
                      <div>{new Date(r.created_at).toLocaleString()}</div>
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
                    </>
                  }
                />
              </List.Item>
            )}
          />
        )}
      </Card>

      {datasets.length > 0 && (
        <Card title="Uploads">
          <List
            dataSource={datasets}
            renderItem={(d) => (
              <List.Item
                extra={
                  <Space>
                    <StatusBadge status={d.status} />
                    {d.status === "ready" && (
                      <Link href={"/projects/" + project.id + "/experiments?dataset=" + d.id}>
                        <Button type="primary" ghost>
                          {hasActiveRun ? "Add to test queue" : "Run test"}
                        </Button>
                      </Link>
                    )}
                  </Space>
                }
              >
                <List.Item.Meta
                  title={
                    <>
                      <strong>{d.filename}</strong>
                      <span style={{ marginLeft: 8, color: "rgba(0,0,0,0.45)" }}>
                        {d.n_trades != null ? d.n_trades + " trades" : ""}
                      </span>
                    </>
                  }
                  description={
                    <>
                      {d.description && <div>{d.description}</div>}
                      <div>{new Date(d.created_at).toLocaleString()}</div>
                    </>
                  }
                />
              </List.Item>
            )}
          />
        </Card>
      )}

      <Modal open={editing} onClose={() => setEditing(false)} title="Edit strategy">
        <ProjectForm
          initial={{ name: project.name, description: project.description ?? "", symbol: project.symbol, timeframe: project.timeframe }}
          submitLabel="Save changes"
          busy={busy}
          onSubmit={updateProject}
        />
        {error && <Alert type="error" message={error} showIcon style={{ marginTop: 12 }} />}
      </Modal>

      <Modal open={confirmingDelete} onClose={() => setConfirmingDelete(false)} title="Delete strategy?">
        <Typography.Paragraph type="secondary">
          This permanently deletes “{project.name}” and all of its datasets, runs and models. This cannot be undone.
        </Typography.Paragraph>
        <Space style={{ display: "flex", justifyContent: "flex-end" }}>
          <Button onClick={() => setConfirmingDelete(false)}>Cancel</Button>
          <Button danger type="primary" onClick={deleteProject} loading={busy}>
            {busy ? "Deleting..." : "Delete project"}
          </Button>
        </Space>
      </Modal>

      <RunLogModal run={logRun} onClose={() => setLogRun(null)} />

      <CompareRunsModal open={comparing} onClose={() => setComparing(false)} runs={runs} />

      <CombineConfigModal open={combiningConfig} onClose={() => setCombiningConfig(false)} />

      <UploadCsvModal
        open={uploading}
        onClose={() => setUploading(false)}
        projectId={project.id}
        projectName={project.name}
        existingFilenames={datasets.map((d) => d.filename)}
        onUploaded={load}
      />
    </Space>
  );
}

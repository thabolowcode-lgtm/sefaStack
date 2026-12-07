"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { Alert, Button, Card, Checkbox, Empty, Input, InputNumber, List, Progress, Space, Typography } from "antd";
import { ArrowLeftOutlined } from "@ant-design/icons";
import { api } from "@/lib/api";
import { getToken } from "@/lib/auth";
import { useRunWatcher } from "@/lib/runWatcher";
import RunLogModal from "@/components/RunLogModal";
import type { Project, Run } from "@/lib/types";
import { isActiveRun, runProgress } from "@/lib/runProgress";

const GROUPS: { key: string; label: string }[] = [
  { key: "moving_averages", label: "Moving averages" },
  { key: "momentum", label: "Momentum (RSI, Stoch, MACD, CCI)" },
  { key: "volatility", label: "Volatility (ATR, Bollinger)" },
  { key: "trend_strength", label: "Trend strength (ADX, DI)" },
  { key: "vwap", label: "VWAP" },
  { key: "context", label: "Context (spread, hour, weekday)" },
];

export default function ExperimentsPage({
  params,
  searchParams,
}: {
  params: { id: string };
  searchParams: { dataset?: string };
}) {
  const token = getToken();
  const { watchRun } = useRunWatcher();
  const [selected, setSelected] = useState<string[]>(GROUPS.map((g) => g.key));
  const [seed, setSeed] = useState(0);
  const [timeframe, setTimeframe] = useState("H1");
  const [notes, setNotes] = useState("");
  const [runs, setRuns] = useState<Run[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [logRun, setLogRun] = useState<Run | null>(null);

  const hasActiveRef = useRef(false);

  const load = useCallback(async () => {
    if (!token) return;
    try {
      const [proj, runRows] = await Promise.all([
        api<Project>("/api/projects/" + params.id, { token }),
        api<Run[]>("/api/projects/" + params.id + "/runs", { token }),
      ]);
      setTimeframe(proj.timeframe);
      setRuns(runRows);
      hasActiveRef.current = runRows.some((r) => isActiveRun(r.status));
    } catch (e) {
      setError((e as Error).message);
    }
  }, [token, params.id]);

  useEffect(() => {
    load();
    const t = setInterval(() => {
      if (hasActiveRef.current) load();
    }, 4000);
    return () => clearInterval(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [load]);

  async function startRun() {
    if (!token) return;
    setBusy(true);
    setError("");
    try {
      const run = await api<Run>("/api/projects/" + params.id + "/runs", {
        method: "POST",
        token,
        body: JSON.stringify({ seed, groups: selected, timeframe, dataset_id: searchParams.dataset, notes: notes.trim() || undefined }),
      });
      watchRun(run.id);
      await load();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Space direction="vertical" size="large" style={{ width: "100%" }}>
      <div>
        <Link href={"/projects/" + params.id}>
          <Button type="link" icon={<ArrowLeftOutlined />} style={{ paddingLeft: 0 }}>
            Strategy
          </Button>
        </Link>
        <Typography.Title level={4} style={{ margin: "0 0 4px" }}>
          Experiments
        </Typography.Title>
        <Typography.Text type="secondary">
          Experiments show training and comparison results only. The final test is computed once, when you lock a setup.
        </Typography.Text>
      </div>

      {searchParams.dataset && (
        <Alert type="info" showIcon message="Running on the selected file. Choose groups below, then start the run." />
      )}

      <Card title="Feature groups (direction is always included)">
        <Checkbox.Group
          value={selected}
          onChange={(vals) => setSelected(vals as string[])}
          options={GROUPS.map((g) => ({ label: g.label, value: g.key }))}
          style={{ display: "flex", flexDirection: "column", gap: 4 }}
        />

        <div style={{ marginTop: 16 }}>
          <Typography.Text type="secondary" style={{ display: "block", marginBottom: 4 }}>
            Notes (optional)
          </Typography.Text>
          <Input.TextArea rows={2} value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="What is this test?" />
        </div>

        <Space align="end" style={{ marginTop: 16 }}>
          <div>
            <Typography.Text type="secondary" style={{ display: "block", marginBottom: 4 }}>
              Seed
            </Typography.Text>
            <InputNumber value={seed} onChange={(v) => setSeed(Number(v ?? 0))} style={{ width: 120 }} />
          </div>
          <Button type="primary" onClick={startRun} loading={busy} disabled={selected.length === 0}>
            Start run
          </Button>
        </Space>

        {error && <Alert type="error" message={error} showIcon style={{ marginTop: 12 }} />}
      </Card>

      <Card title="Runs">
        {runs.length === 0 ? (
          <Empty description="No runs yet." />
        ) : (
          <List
            dataSource={runs}
            renderItem={(r) => (
              <List.Item
                extra={
                  <Space>
                    <Button onClick={() => setLogRun(r)}>Log</Button>
                    {r.status === "ready" && (
                      <Link href={"/runs/" + r.id + "/report"}>
                        <Button>View report</Button>
                      </Link>
                    )}
                    {r.status === "ready" && (
                      <Link href={"/runs/" + r.id + "/download"}>
                        <Button type="primary">Download</Button>
                      </Link>
                    )}
                  </Space>
                }
              >
                <List.Item.Meta
                  title={
                    <>
                      <span>status: <strong>{r.status}</strong></span>
                      {r.verdict && <span style={{ marginLeft: 8 }}>· {r.verdict}</span>}
                      {r.version > 1 && <span style={{ marginLeft: 8, color: "rgba(0,0,0,0.45)", fontSize: 12 }}>v{r.version} · updated</span>}
                    </>
                  }
                  description={
                    <>
                      <div>seed {r.seed}</div>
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

      <RunLogModal run={logRun} onClose={() => setLogRun(null)} />
    </Space>
  );
}

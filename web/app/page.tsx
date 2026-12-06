"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Alert, Button, Card, Col, Empty, List, Row, Space, Typography } from "antd";
import { api } from "@/lib/api";
import { useToken } from "@/lib/useToken";
import MetricCard from "@/components/MetricCard";
import type { Dataset, Project, Run } from "@/lib/types";

export default function Home() {
  const token = useToken();
  const [projects, setProjects] = useState<Project[]>([]);
  const [runs, setRuns] = useState<Run[]>([]);
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!token) return;
    Promise.all([
      api<Project[]>("/api/projects", { token }),
      api<Run[]>("/api/runs", { token }),
      api<Dataset[]>("/api/datasets", { token }),
    ])
      .then(([p, r, d]) => {
        setProjects(p);
        setRuns(r);
        setDatasets(d);
      })
      .catch((e) => setError((e as Error).message));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token]);

  if (token === undefined) return <div style={{ textAlign: "center", padding: 48 }}>Loading…</div>;

  if (token === null) {
    return (
      <div style={{ maxWidth: 640, margin: "48px auto", textAlign: "center" }}>
        <Typography.Title level={1} style={{ color: "#0F5A68", marginBottom: 16 }}>
          SefaStack
        </Typography.Title>
        <Typography.Paragraph type="secondary" style={{ fontSize: 16 }}>
          Train a win/loss filter for your MetaTrader 5 Expert Advisor from its own backtest, then
          export a model that runs natively inside MT5.
        </Typography.Paragraph>
        <Typography.Paragraph type="secondary">
          SefaStack only decides whether to take or skip each signal. Your EA keeps deciding
          direction, entry, stop and exit.
        </Typography.Paragraph>
        <Space size="middle" style={{ marginTop: 24 }}>
          <Link href="/login">
            <Button type="primary">Sign in</Button>
          </Link>
          <Link href="/setup">
            <Button>See the setup</Button>
          </Link>
        </Space>
        <Typography.Paragraph type="secondary" style={{ marginTop: 40, fontSize: 12 }}>
          A research tool, not financial advice. Nothing here promises or implies profit.
        </Typography.Paragraph>
      </div>
    );
  }

  if (error) return <Alert type="error" message={error} showIcon />;

  const readyRuns = runs.filter((r) => r.status === "ready");
  const best = readyRuns.reduce<Run | null>((acc, r) => {
    if (!acc) return r;
    return (r.expectancy ?? -Infinity) > (acc.expectancy ?? -Infinity) ? r : acc;
  }, null);
  const projectName = (id: string) => projects.find((p) => p.id === id)?.name ?? "Strategy";
  const recent = [...readyRuns].sort((a, b) => (b.created_at < a.created_at ? -1 : 1)).slice(0, 5);

  return (
    <Space direction="vertical" size="large" style={{ width: "100%" }}>
      <div>
        <Typography.Title level={4} style={{ marginTop: 0, marginBottom: 4 }}>
          Dashboard
        </Typography.Title>
        <Typography.Text type="secondary">Your strategies and results at a glance.</Typography.Text>
      </div>

      <Row gutter={[12, 12]}>
        <Col xs={12} sm={6}>
          <MetricCard label="Strategies" value={String(projects.length)} />
        </Col>
        <Col xs={12} sm={6}>
          <MetricCard label="Reports" value={String(readyRuns.length)} />
        </Col>
        <Col xs={12} sm={6}>
          <MetricCard label="Runs" value={String(runs.length)} />
        </Col>
        <Col xs={12} sm={6}>
          <MetricCard label="Uploads" value={String(datasets.length)} />
        </Col>
      </Row>

      {best && (
        <Card
          title="Best performing strategy"
          extra={
            <Link href={"/runs/" + best.id + "/report?from=" + best.project_id}>
              <Button type="primary">View report</Button>
            </Link>
          }
        >
          <Typography.Title level={5} style={{ marginTop: 0 }}>
            <Link href={"/projects/" + best.project_id}>{projectName(best.project_id)}</Link>
          </Typography.Title>
          <Typography.Text type="secondary">
            {best.verdict ? <span style={{ textTransform: "capitalize" }}>{best.verdict.replace("_", " ")}</span> : ""}
            {best.expectancy != null && (
              <>
                {" · "}
                <strong>expectancy</strong> {best.expectancy.toFixed(2)}
              </>
            )}
            {best.net_profit != null && (
              <>
                {" · "}
                <strong>net</strong> {best.net_profit.toFixed(2)}
              </>
            )}
            {best.n_kept != null && (
              <>
                {" · "}
                {best.n_kept} <strong>trades kept</strong>
              </>
            )}
          </Typography.Text>
        </Card>
      )}

      <Card title="Recent reports">
        {recent.length === 0 ? (
          <Empty description="No reports yet. Create a strategy and run a test to get started." />
        ) : (
          <List
            dataSource={recent}
            renderItem={(r) => (
              <List.Item
                extra={
                  <Link href={"/runs/" + r.id + "/report?from=" + r.project_id}>
                    <Button>Report</Button>
                  </Link>
                }
              >
                <List.Item.Meta
                  title={
                    <span>
                      <Link href={"/projects/" + r.project_id}>{projectName(r.project_id)}</Link>
                      {r.verdict ? <span style={{ marginLeft: 8, color: "rgba(0,0,0,0.45)", textTransform: "capitalize" }}>{r.verdict.replace("_", " ")}</span> : ""}
                    </span>
                  }
                  description={new Date(r.created_at).toLocaleString()}
                />
              </List.Item>
            )}
          />
        )}
      </Card>
    </Space>
  );
}

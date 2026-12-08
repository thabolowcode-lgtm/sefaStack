"use client";

import { useEffect, useState } from "react";
import { Alert, Empty, Select, Space, Table } from "antd";
import { api } from "@/lib/api";
import { getToken } from "@/lib/auth";
import type { Run } from "@/lib/types";
import Modal from "./Modal";

interface Metrics {
  trades: number;
  win_rate: number | null;
  net_profit: number;
  expectancy: number | null;
  profit_factor: number | null;
}

interface RunReport {
  final_test: {
    selected: {
      verdict: { label: string };
      model: { threshold: number; n_kept: number; metrics: Metrics };
    };
  };
}

function pct(x: number | null): string {
  return x == null ? "-" : (x * 100).toFixed(1) + "%";
}

function num(x: number | null | undefined): string {
  return x == null ? "-" : x.toFixed(2);
}

export default function CompareRunsModal({
  open,
  onClose,
  runs,
}: {
  open: boolean;
  onClose: () => void;
  runs: Run[];
}) {
  const token = getToken();
  const [a, setA] = useState<string>();
  const [b, setB] = useState<string>();
  const [ra, setRa] = useState<RunReport | null>(null);
  const [rb, setRb] = useState<RunReport | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setRa(null);
    setRb(null);
    setError("");
    async function load(id: string | undefined, setter: (r: RunReport | null) => void) {
      if (!id || !token) {
        setter(null);
        return;
      }
      try {
        setter(await api<RunReport>("/api/runs/" + id + "/report", { token }));
      } catch (e) {
        setError((e as Error).message);
      }
    }
    load(a, setRa);
    load(b, setRb);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [a, b, open, token]);

  const options = runs
    .filter((r) => r.status === "ready")
    .map((r) => ({
      value: r.id,
      label: "v" + r.version + (r.verdict ? " · " + r.verdict.replace("_", " ") : ""),
    }));

  const ma = ra?.final_test.selected.model.metrics;
  const mb = rb?.final_test.selected.model.metrics;

  const rows = [
    { metric: "Verdict", a: ra?.final_test.selected.verdict.label.replace("_", " ") ?? "-", b: rb?.final_test.selected.verdict.label.replace("_", " ") ?? "-" },
    { metric: "Trades (test)", a: ma?.trades ?? "-", b: mb?.trades ?? "-" },
    { metric: "Trades kept", a: ra?.final_test.selected.model.n_kept ?? "-", b: rb?.final_test.selected.model.n_kept ?? "-" },
    { metric: "Win rate", a: pct(ma?.win_rate ?? null), b: pct(mb?.win_rate ?? null) },
    { metric: "Net profit", a: num(ma?.net_profit), b: num(mb?.net_profit) },
    { metric: "Expectancy", a: num(ma?.expectancy), b: num(mb?.expectancy) },
    { metric: "Profit factor", a: num(ma?.profit_factor), b: num(mb?.profit_factor) },
    { metric: "Threshold", a: ra ? ra.final_test.selected.model.threshold.toFixed(4) : "-", b: rb ? rb.final_test.selected.model.threshold.toFixed(4) : "-" },
  ];

  return (
    <Modal open={open} onClose={onClose} title="Compare models">
      <Space direction="vertical" size="middle" style={{ width: "100%" }}>
        <Space wrap>
          <Select placeholder="Model A" style={{ minWidth: 240 }} value={a} onChange={setA} options={options} />
          <Select placeholder="Model B" style={{ minWidth: 240 }} value={b} onChange={setB} options={options} />
        </Space>
        {error && <Alert type="error" message={error} showIcon />}
        {!a || !b ? (
          <Empty description="Select two models to compare side by side." />
        ) : (
          <Table
            size="small"
            pagination={false}
            columns={[
              { title: "Metric", dataIndex: "metric" },
              { title: "Model A", dataIndex: "a" },
              { title: "Model B", dataIndex: "b" },
            ]}
            dataSource={rows.map((r, i) => ({ key: i, ...r }))}
          />
        )}
      </Space>
    </Modal>
  );
}

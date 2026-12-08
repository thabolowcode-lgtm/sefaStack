"use client";

import { useEffect, useState } from "react";
import { Alert, Button, Select, Space, Typography } from "antd";
import { api, API_URL } from "@/lib/api";
import { getToken } from "@/lib/auth";
import Modal from "./Modal";

interface Proj {
  id: string;
  symbol: string;
}

interface RunRow {
  id: string;
  project_id: string;
  status: string;
  version: number;
  verdict: string | null;
}

export default function CombineConfigModal({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  const token = getToken();
  const [options, setOptions] = useState<{ value: string; label: string }[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open || !token) return;
    setError("");
    setLoading(true);
    Promise.all([api<Proj[]>("/api/projects", { token }), api<RunRow[]>("/api/runs", { token })])
      .then(([ps, rs]) => {
        const sym: Record<string, string> = {};
        for (const p of ps) sym[p.id] = p.symbol;
        setOptions(
          rs
            .filter((r) => r.status === "ready")
            .map((r) => ({
              value: r.id,
              label: (sym[r.project_id] || "?") + " · v" + r.version + (r.verdict ? " · " + r.verdict.replace("_", " ") : ""),
            }))
        );
      })
      .catch((e) => setError((e as Error).message))
      .finally(() => setLoading(false));
  }, [open, token]);

  async function download() {
    if (!token || selected.length < 2) return;
    setBusy(true);
    setError("");
    try {
      const res = await fetch(API_URL + "/api/runs/combine-config", {
        method: "POST",
        headers: { "Content-Type": "application/json", Authorization: "Bearer " + token },
        body: JSON.stringify({ run_ids: selected }),
      });
      if (!res.ok) {
        let msg = "Could not combine models.";
        try {
          const j = await res.json();
          msg = j.detail || msg;
        } catch {
          // ignore
        }
        setError(msg);
        return;
      }
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "TradeFilterConfig.mqh";
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal open={open} onClose={onClose} title="Combine models (multi-symbol)">
      <Space direction="vertical" size="middle" style={{ width: "100%" }}>
        <Typography.Text type="secondary" style={{ fontSize: 13 }}>
          Pick two or more ready models (one per symbol) to download a single{" "}
          <code>TradeFilterConfig.mqh</code> that selects the right model at runtime. They must
          share the same timeframe and feature groups.
        </Typography.Text>
        <Select
          mode="multiple"
          style={{ width: "100%" }}
          placeholder="Select models…"
          value={selected}
          onChange={setSelected}
          options={options}
          loading={loading}
          optionFilterProp="label"
        />
        {error && <Alert type="error" message={error} showIcon />}
        <Space style={{ display: "flex", justifyContent: "flex-end" }}>
          <Button onClick={onClose}>Cancel</Button>
          <Button type="primary" onClick={download} loading={busy} disabled={selected.length < 2}>
            {busy ? "Preparing…" : "Download combined config"}
          </Button>
        </Space>
      </Space>
    </Modal>
  );
}

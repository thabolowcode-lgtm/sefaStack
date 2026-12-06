"use client";

import { Descriptions } from "antd";
import Modal from "./Modal";
import StatusBadge from "./StatusBadge";
import type { Run } from "@/lib/types";

export default function RunLogModal({ run, onClose }: { run: Run | null; onClose: () => void }) {
  if (!run) return null;

  const items = [
    {
      key: "status",
      label: "Status",
      children: (
        <>
          <StatusBadge status={run.status} />
          {run.verdict && <span style={{ marginLeft: 8 }}>{run.verdict.replace("_", " ")}</span>}
        </>
      ),
    },
    { key: "seed", label: "Seed", children: run.seed },
    { key: "groups", label: "Groups", children: run.groups.length ? run.groups.join(", ") : "—" },
  ];
  if (run.threshold != null) items.push({ key: "threshold", label: "Threshold", children: run.threshold.toFixed(4) });
  if (run.expectancy != null) items.push({ key: "expectancy", label: "Expectancy", children: run.expectancy.toFixed(2) });
  if (run.net_profit != null) items.push({ key: "net_profit", label: "Net profit", children: run.net_profit.toFixed(2) });
  if (run.n_kept != null) items.push({ key: "n_kept", label: "Trades kept", children: run.n_kept });
  items.push({ key: "created", label: "Created", children: new Date(run.created_at).toLocaleString() });

  return (
    <Modal open onClose={onClose} title="Run log">
      <Descriptions column={1} size="small" items={items} />
      {run.error && (
        <div style={{ marginTop: 16 }}>
          <div style={{ fontWeight: 600, marginBottom: 8, color: "#cf1322" }}>Error</div>
          <pre
            style={{
              maxHeight: 260,
              overflow: "auto",
              whiteSpace: "pre-wrap",
              background: "rgba(0,0,0,0.85)",
              color: "#ffa39e",
              padding: 12,
              borderRadius: 8,
              fontSize: 12,
            }}
          >
            {run.error}
          </pre>
        </div>
      )}
    </Modal>
  );
}

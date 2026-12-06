import { Tag } from "antd";

const MAP: Record<string, { color: string; text: string }> = {
  ready: { color: "success", text: "ready" },
  failed: { color: "error", text: "failed" },
  queued: { color: "warning", text: "queued" },
  training: { color: "processing", text: "training" },
  running: { color: "processing", text: "running" },
};

export default function StatusBadge({ status }: { status: string }) {
  const m = MAP[status] ?? { color: "default", text: status };
  return <Tag color={m.color}>{m.text}</Tag>;
}

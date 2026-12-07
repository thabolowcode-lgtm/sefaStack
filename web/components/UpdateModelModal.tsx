"use client";

import { useState } from "react";
import { Alert, Button, Radio, Space, Typography } from "antd";
import { apiUpload } from "@/lib/api";
import { getToken } from "@/lib/auth";
import Modal from "./Modal";

type UploadKind = "new_trades" | "appended";

export default function UpdateModelModal({
  open,
  onClose,
  runId,
  version,
  onUpdated,
}: {
  open: boolean;
  onClose: () => void;
  runId: string;
  version: number;
  onUpdated: (newRunId: string) => void;
}) {
  const [file, setFile] = useState<File | null>(null);
  const [kind, setKind] = useState<UploadKind>("new_trades");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const token = getToken();

  function close() {
    setFile(null);
    setBusy(false);
    setError("");
    onClose();
  }

  async function submit() {
    if (!file || !token) return;
    setBusy(true);
    setError("");
    try {
      const r = await apiUpload<{ id: string }>("/api/runs/" + runId + "/update?mode=" + kind, file, token);
      onUpdated(r.id);
      close();
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }

  return (
    <Modal open={open} onClose={close} title={"Update model v" + version}>
      <Space direction="vertical" size="middle" style={{ width: "100%" }}>
        <Typography.Text type="secondary" style={{ fontSize: 13 }}>
          SefaStack retrains the model and presents the result as <strong>v{version + 1}</strong>.
        </Typography.Text>

        <div>
          <Typography.Text strong style={{ display: "block", marginBottom: 4 }}>
            What are you uploading?
          </Typography.Text>
          <Radio.Group value={kind} onChange={(e) => setKind(e.target.value as UploadKind)}>
            <Space direction="vertical" align="start">
              <Radio value="new_trades">
                <Typography.Text>Only the new trades</Typography.Text>
                <Typography.Text type="secondary" style={{ fontSize: 12, display: "block" }}>
                  Trades taken since this model was built (recommended).
                </Typography.Text>
              </Radio>
              <Radio value="appended">
                <Typography.Text>Full history with new trades appended</Typography.Text>
                <Typography.Text type="secondary" style={{ fontSize: 12, display: "block" }}>
                  The complete re-exported backtest CSV, old trades plus the new ones.
                </Typography.Text>
              </Radio>
            </Space>
          </Radio.Group>
        </div>

        <input
          type="file"
          accept=".csv"
          onChange={(e) => setFile(e.target.files?.[0] ?? null)}
          style={{ display: "block" }}
        />

        {error && <Alert type="error" message={error} showIcon />}

        <Space style={{ display: "flex", justifyContent: "flex-end" }}>
          <Button onClick={close}>Cancel</Button>
          <Button type="primary" onClick={submit} loading={busy} disabled={!file}>
            {busy ? "Updating..." : "Update model"}
          </Button>
        </Space>
      </Space>
    </Modal>
  );
}

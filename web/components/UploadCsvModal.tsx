"use client";

import { useEffect, useState } from "react";
import { Alert, Button, Input, Select, Space, Typography } from "antd";
import { UploadOutlined } from "@ant-design/icons";
import { apiUpload } from "@/lib/api";
import { getToken } from "@/lib/auth";
import { TIMEFRAMES } from "@/lib/trading";
import type { ValidationResult } from "@/lib/types";
import Modal from "./Modal";

const labelStyle: React.CSSProperties = { display: "block", marginBottom: 4, fontSize: 12, color: "rgba(0,0,0,0.45)" };

export default function UploadCsvModal({
  open,
  onClose,
  projectId,
  projectName,
  existingFilenames,
  onUploaded,
}: {
  open: boolean;
  onClose: () => void;
  projectId: string;
  projectName: string;
  existingFilenames: string[];
  onUploaded: () => void;
}) {
  const [file, setFile] = useState<File | null>(null);
  const [timeframe, setTimeframe] = useState("H1");
  const [description, setDescription] = useState("");
  const [result, setResult] = useState<ValidationResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [filename, setFilename] = useState("");
  const token = getToken();

  function defaultFilename() {
    const base = (projectName || "").trim() || "logger";
    if (!existingFilenames.includes(base)) return base;
    let n = 2;
    while (existingFilenames.includes(base + " " + n)) n += 1;
    return base + " " + n;
  }

  useEffect(() => {
    if (open) setFilename(defaultFilename());
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  function reset() {
    setFile(null);
    setTimeframe("H1");
    setDescription("");
    setResult(null);
    setBusy(false);
    setError("");
    setFilename("");
  }

  function close() {
    reset();
    onClose();
  }

  async function validate() {
    if (!file || !token) return;
    setBusy(true);
    setError("");
    setResult(null);
    try {
      const r = await apiUpload<ValidationResult>("/api/validate", file, token);
      setResult(r);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function uploadAndTrain() {
    if (!file || !token) return;
    setBusy(true);
    setError("");
    try {
      const qs =
        "timeframe=" +
        encodeURIComponent(timeframe) +
        (description ? "&description=" + encodeURIComponent(description) : "") +
        (filename ? "&filename=" + encodeURIComponent(filename) : "");
      await apiUpload("/api/projects/" + projectId + "/datasets?" + qs, file, token);
      onUploaded();
      close();
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }

  return (
    <Modal open={open} onClose={close} title="Upload logger CSV">
      <Space direction="vertical" size="middle" style={{ width: "100%" }}>
        <Typography.Text type="secondary" style={{ fontSize: 13 }}>
          The logger CSV (v4 or v5) from <code>TradeLogger.mqh</code>. It must have an{" "}
          <code>exit_time</code> column and at least 200 trades.
        </Typography.Text>

        <div>
          <label style={labelStyle}>Description (optional)</label>
          <Input value={description} onChange={(e) => setDescription(e.target.value)} placeholder="What data is this?" />
        </div>

        <div>
          <label style={labelStyle}>Filename (optional)</label>
          <Input value={filename} onChange={(e) => setFilename(e.target.value)} placeholder="Dataset name" />
        </div>

        <Space wrap align="end">
          <div>
            <label style={labelStyle}>CSV file</label>
            <input
              type="file"
              accept=".csv"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              style={{ display: "block" }}
            />
          </div>
          <div>
            <label style={labelStyle}>Timeframe</label>
            <Select
              value={timeframe}
              onChange={setTimeframe}
              style={{ minWidth: 110 }}
              options={TIMEFRAMES.map((t) => ({ value: t, label: t }))}
            />
          </div>
          <Button icon={<UploadOutlined />} onClick={validate} loading={busy} disabled={!file}>
            Validate
          </Button>
        </Space>

        {error && <Alert type="error" message={error} showIcon />}

        {result && (
          <Space direction="vertical" size="small" style={{ width: "100%" }}>
            <Alert
              type={result.ok ? "success" : "error"}
              showIcon
              message={
                result.ok
                  ? "Validation passed: " + result.n_trades + " trades, symbol " + result.symbol + "."
                  : "Validation failed with " + result.errors.length + " error(s)."
              }
            />

            {result.errors.length > 0 && (
              <div>
                <Typography.Text strong>Errors</Typography.Text>
                <ul style={{ margin: "4px 0 0", paddingLeft: 20, color: "#cf1322" }}>
                  {result.errors.map((e, i) => (
                    <li key={i}>
                      {e.row ? "line " + e.row + ": " : "file: "}
                      {e.message}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {result.warnings.length > 0 && (
              <div>
                <Typography.Text strong>Warnings</Typography.Text>
                <ul style={{ margin: "4px 0 0", paddingLeft: 20, color: "#d48806" }}>
                  {result.warnings.map((w, i) => (
                    <li key={i}>{w.message}</li>
                  ))}
                </ul>
              </div>
            )}

            {result.ok && (
              <Button type="primary" onClick={uploadAndTrain} loading={busy}>
                {busy ? "Uploading..." : "Upload and start training"}
              </Button>
            )}
          </Space>
        )}
      </Space>
    </Modal>
  );
}

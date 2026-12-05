"use client";

import { useState } from "react";
import { apiUpload } from "@/lib/api";
import { getToken } from "@/lib/auth";
import { TIMEFRAMES } from "@/lib/trading";
import type { ValidationResult } from "@/lib/types";
import Modal from "./Modal";

export default function UploadCsvModal({
  open,
  onClose,
  projectId,
  onUploaded,
}: {
  open: boolean;
  onClose: () => void;
  projectId: string;
  onUploaded: () => void;
}) {
  const [file, setFile] = useState<File | null>(null);
  const [timeframe, setTimeframe] = useState("H1");
  const [description, setDescription] = useState("");
  const [result, setResult] = useState<ValidationResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const token = getToken();

  function reset() {
    setFile(null);
    setTimeframe("H1");
    setDescription("");
    setResult(null);
    setBusy(false);
    setError("");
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
        (description ? "&description=" + encodeURIComponent(description) : "");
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
      <div className="max-h-[70vh] space-y-4 overflow-y-auto text-sm">
        <p className="text-slate-500">
          The v4 CSV from <code>TradeLogger.mqh</code>. It must have an <code>exit_time</code> column
          and at least 200 trades.
        </p>

        <div>
          <label className="block text-slate-600">
            Description <span className="text-slate-400">(optional)</span>
          </label>
          <input
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2"
            placeholder="What data is this?"
          />
        </div>

        <div className="flex flex-wrap items-end gap-3">
          <div>
            <label className="block text-slate-600">CSV file</label>
            <input
              type="file"
              accept=".csv"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              className="rounded-lg border border-slate-300 px-3 py-2"
            />
          </div>
          <div>
            <label className="block text-slate-600">Timeframe</label>
            <select
              value={timeframe}
              onChange={(e) => setTimeframe(e.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2"
            >
              {TIMEFRAMES.map((t) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </select>
          </div>
          <button
            onClick={validate}
            disabled={busy || !file}
            className="rounded-lg bg-slate-700 px-4 py-2 text-white hover:bg-slate-800 disabled:opacity-50"
          >
            Validate
          </button>
        </div>

        {error && <p className="text-sm text-red-600">{error}</p>}

        {result && (
          <div className="space-y-3">
            <div
              className={
                "rounded-lg p-4 text-sm " +
                (result.ok ? "bg-green-50 text-green-800" : "bg-red-50 text-red-800")
              }
            >
              {result.ok
                ? "Validation passed: " + result.n_trades + " trades, symbol " + result.symbol + "."
                : "Validation failed with " + result.errors.length + " error(s)."}
            </div>

            {result.errors.length > 0 && (
              <div>
                <div className="font-medium">Errors</div>
                <ul className="mt-1 space-y-1 text-red-700">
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
                <div className="font-medium">Warnings</div>
                <ul className="mt-1 space-y-1 text-amber-700">
                  {result.warnings.map((w, i) => (
                    <li key={i}>{w.message}</li>
                  ))}
                </ul>
              </div>
            )}

            {result.ok && (
              <button
                onClick={uploadAndTrain}
                disabled={busy}
                className="rounded-lg bg-brand-600 px-4 py-2 text-white hover:bg-brand-700 disabled:opacity-50"
              >
                {busy ? "Uploading..." : "Upload and start training"}
              </button>
            )}
          </div>
        )}
      </div>
    </Modal>
  );
}

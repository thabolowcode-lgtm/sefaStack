"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { apiUpload } from "@/lib/api";
import { getToken } from "@/lib/auth";
import { TIMEFRAMES } from "@/lib/trading";
import type { ValidationResult } from "@/lib/types";

export default function UploadPage({ params }: { params: { id: string } }) {
  const router = useRouter();
  const [file, setFile] = useState<File | null>(null);
  const [timeframe, setTimeframe] = useState("H1");
  const [description, setDescription] = useState("");
  const [result, setResult] = useState<ValidationResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const token = getToken();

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
      await apiUpload("/api/projects/" + params.id + "/datasets?" + qs, file, token);
      router.push("/projects/" + params.id);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="max-w-3xl">
      <Link href={"/projects/" + params.id} className="text-sm text-brand-600 hover:underline">
        &larr; Project
      </Link>
      <h1 className="mt-2 text-2xl font-semibold">Upload logger CSV</h1>
      <p className="mt-1 text-sm text-slate-500">
        The v4 CSV from TradeLogger.mqh. It must have an <code>exit_time</code> column and at
        least 200 trades.
      </p>

      <div className="mt-4">
        <label className="block text-sm text-slate-600">
          Description <span className="text-slate-400">(optional)</span>
        </label>
        <input
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2"
          placeholder="What data is this?"
        />
      </div>

      <div className="mt-4 flex items-end gap-3">
        <div>
          <label className="block text-sm text-slate-600">CSV file</label>
          <input
            type="file"
            accept=".csv"
            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            className="rounded-lg border border-slate-300 px-3 py-2"
          />
        </div>
        <div>
          <label className="block text-sm text-slate-600">Timeframe</label>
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

      {error && <p className="mt-3 text-sm text-red-600">{error}</p>}

      {result && (
        <div className="mt-6">
          <div className={"rounded-lg p-4 text-sm " + (result.ok ? "bg-green-50 text-green-800" : "bg-red-50 text-red-800")}>
            {result.ok
              ? "Validation passed: " + result.n_trades + " trades, symbol " + result.symbol + "."
              : "Validation failed with " + result.errors.length + " error(s)."}
          </div>

          {result.errors.length > 0 && (
            <div className="mt-3">
              <h2 className="font-medium">Errors</h2>
              <ul className="mt-1 space-y-1 text-sm text-red-700">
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
            <div className="mt-3">
              <h2 className="font-medium">Warnings</h2>
              <ul className="mt-1 space-y-1 text-sm text-amber-700">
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
              className="mt-4 rounded-lg bg-brand-600 px-4 py-2 text-white hover:bg-brand-700 disabled:opacity-50"
            >
              Upload and start training
            </button>
          )}
        </div>
      )}
    </div>
  );
}

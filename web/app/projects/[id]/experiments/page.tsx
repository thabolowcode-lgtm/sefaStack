"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import { getToken } from "@/lib/auth";
import { useRunWatcher } from "@/lib/runWatcher";
import RunLogModal from "@/components/RunLogModal";
import type { Project, Run } from "@/lib/types";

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
  const [runs, setRuns] = useState<Run[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [logRun, setLogRun] = useState<Run | null>(null);

  async function load() {
    if (!token) return;
    try {
      const [proj, runRows] = await Promise.all([
        api<Project>("/api/projects/" + params.id, { token }),
        api<Run[]>("/api/projects/" + params.id + "/runs", { token }),
      ]);
      setTimeframe(proj.timeframe);
      setRuns(runRows);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function toggle(key: string) {
    setSelected((s) => (s.includes(key) ? s.filter((k) => k !== key) : [...s, key]));
  }

  async function startRun() {
    if (!token) return;
    setBusy(true);
    setError("");
    try {
      const run = await api<Run>("/api/projects/" + params.id + "/runs", {
        method: "POST",
        token,
        body: JSON.stringify({ seed, groups: selected, timeframe, dataset_id: searchParams.dataset }),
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
    <div>
      <Link href={"/projects/" + params.id} className="text-sm text-brand-600 hover:underline">
        &larr; Project
      </Link>
      <h1 className="mt-2 text-2xl font-semibold">Experiments</h1>
      <p className="mt-1 text-sm text-slate-500">
        Experiments show training and comparison results only. The final test is computed once,
        when you lock a setup.
      </p>

      {searchParams.dataset && (
        <div className="mt-4 rounded-lg border border-brand-200 bg-brand-50 px-4 py-3 text-sm text-brand-700">
          Running on the selected file. Choose groups below, then start the run.
        </div>
      )}

      <div className="mt-5 rounded-lg border border-slate-200 bg-white p-4">
        <h2 className="font-medium">Feature groups (direction is always included)</h2>
        <div className="mt-3 grid grid-cols-2 gap-2">
          {GROUPS.map((g) => (
            <label key={g.key} className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={selected.includes(g.key)}
                onChange={() => toggle(g.key)}
              />
              {g.label}
            </label>
          ))}
        </div>
        <div className="mt-4 flex items-end gap-3">
          <div>
            <label className="block text-sm text-slate-600">Seed</label>
            <input
              type="number"
              value={seed}
              onChange={(e) => setSeed(Number(e.target.value))}
              className="rounded-lg border border-slate-300 px-3 py-2"
            />
          </div>
          <button
            onClick={startRun}
            disabled={busy || selected.length === 0}
            className="rounded-lg bg-brand-600 px-4 py-2 text-white hover:bg-brand-700 disabled:opacity-50"
          >
            Start run
          </button>
        </div>
        {error && <p className="mt-3 text-sm text-red-600">{error}</p>}
      </div>

      <h2 className="mt-6 text-lg font-medium">Runs</h2>
      <ul className="mt-2 space-y-2">
        {runs.map((r) => (
          <li key={r.id} className="flex items-center justify-between rounded-lg border border-slate-200 bg-white p-3">
            <div>
              <div className="text-sm">
                status: <span className="font-medium">{r.status}</span>
                {r.verdict ? " &middot; " + r.verdict : ""}
              </div>
              <div className="text-xs text-slate-500">seed {r.seed}</div>
            </div>
            <div className="flex gap-2">
              <button
                onClick={() => setLogRun(r)}
                className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm hover:bg-white"
              >
                Log
              </button>
              {r.status === "ready" && (
                <Link
                  href={"/runs/" + r.id + "/report"}
                  className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm hover:bg-white"
                >
                  View report
                </Link>
              )}
              {r.status === "ready" && (
                <Link
                  href={"/runs/" + r.id + "/download"}
                  className="rounded-lg bg-brand-600 px-3 py-1.5 text-sm text-white hover:bg-brand-700"
                >
                  Download
                </Link>
              )}
            </div>
          </li>
        ))}
        {runs.length === 0 && <li className="text-sm text-slate-500">No runs yet.</li>}
      </ul>

      <RunLogModal run={logRun} onClose={() => setLogRun(null)} />
    </div>
  );
}

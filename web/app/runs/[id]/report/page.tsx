"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import { getToken } from "@/lib/auth";
import EquityChart from "@/components/EquityChart";
import MetricCard from "@/components/MetricCard";

interface Metrics {
  trades: number;
  win_rate: number | null;
  net_profit: number;
  expectancy: number | null;
  profit_factor: number | null;
  max_drawdown: number;
  longest_losing_run: number;
}

interface Report {
  symbol: string;
  timeframe: string;
  seed: number;
  disclaimer: string;
  split: Record<string, unknown>;
  equity: { unfiltered: number[]; selected_kept: number[]; all_groups_kept: number[] };
  final_test: {
    unfiltered: Metrics;
    selected: {
      verdict: { label: string; reason: string };
      model: { threshold: number; n_kept: number; metrics: Metrics };
      per_trade: {
        time: string;
        direction: number;
        score: number;
        decision: string;
        win: number;
        net_profit: number;
        top_drivers: { feature: string; shap: number }[];
      }[];
    };
    all_groups: { model: { metrics: Metrics } };
  };
}

function pct(x: number | null): string {
  return x == null ? "-" : (x * 100).toFixed(1) + "%";
}

function num(x: number | null): string {
  return x == null ? "-" : x.toFixed(2);
}

export default function ReportPage({ params, searchParams }: { params: { id: string }; searchParams: { from?: string } }) {
  const token = getToken();
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!token) return;
    api<Report>("/api/runs/" + params.id + "/report", { token })
      .then(setReport)
      .catch((e) => setError((e as Error).message));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (error) return <p className="text-red-600">{error}</p>;
  if (!report) return <p className="text-slate-500">Loading report...</p>;

  const sel = report.final_test.selected;
  const unf = report.final_test.unfiltered;
  const selM = sel.model.metrics;
  const allM = report.final_test.all_groups.model.metrics;
  const v = sel.verdict;

  const banner =
    v.label === "pass"
      ? "bg-green-50 text-green-800 border-green-200"
      : v.label === "no_edge"
      ? "bg-amber-50 text-amber-800 border-amber-200"
      : "bg-slate-50 text-slate-700 border-slate-200";

  const COLORS = { unfiltered: "#64748b", selected: "#4f46e5", all_groups: "#10b981" };

  const rows = [
    { label: "Unfiltered", m: unf, color: COLORS.unfiltered },
    { label: "Selected groups", m: selM, color: COLORS.selected },
    { label: "All groups", m: allM, color: COLORS.all_groups },
  ];

  const series = [
    { name: "Unfiltered", data: report.equity.unfiltered, color: COLORS.unfiltered },
    { name: "Selected groups", data: report.equity.selected_kept, color: COLORS.selected },
    { name: "All groups", data: report.equity.all_groups_kept, color: COLORS.all_groups },
  ];

  return (
    <div className="space-y-6">
      <Link
        href={searchParams.from ? "/projects/" + searchParams.from : "/projects"}
        className="text-sm text-brand-600 hover:underline"
      >
        &larr; Back
      </Link>
      <div className={"rounded-lg border p-4 " + banner}>
        <div className="text-lg font-semibold capitalize">Verdict: {v.label.replace("_", " ")}</div>
        <p className="mt-1 text-sm">{v.reason}</p>
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <MetricCard label="Kept trades" value={String(sel.model.n_kept)} />
        <MetricCard label="Threshold" value={sel.model.threshold.toFixed(4)} />
        <MetricCard label="Symbol" value={report.symbol} />
        <MetricCard label="Timeframe" value={report.timeframe} />
      </div>

      <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b text-left text-slate-500">
              <th className="px-3 py-2">Set</th>
              <th className="px-3 py-2">Trades</th>
              <th className="px-3 py-2">Win rate</th>
              <th className="px-3 py-2">Net profit</th>
              <th className="px-3 py-2">Expectancy</th>
              <th className="px-3 py-2">Profit factor</th>
              <th className="px-3 py-2">Max DD</th>
              <th className="px-3 py-2">Longest losing run</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.label} className="border-b last:border-0">
                <td className="px-3 py-2 font-medium">
                  <span className="mr-2 inline-block h-2.5 w-2.5 rounded-full" style={{ backgroundColor: r.color }} />
                  {r.label}
                </td>
                <td className="px-3 py-2">{r.m.trades}</td>
                <td className="px-3 py-2">{pct(r.m.win_rate)}</td>
                <td className="px-3 py-2">{num(r.m.net_profit)}</td>
                <td className="px-3 py-2">{num(r.m.expectancy)}</td>
                <td className="px-3 py-2">{num(r.m.profit_factor)}</td>
                <td className="px-3 py-2">{num(r.m.max_drawdown)}</td>
                <td className="px-3 py-2">{r.m.longest_losing_run}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="rounded-lg border border-slate-200 bg-white p-4">
        <h2 className="font-medium">Equity curves (final test)</h2>
        <EquityChart series={series} />
      </div>

      <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b text-left text-slate-500">
              <th className="px-3 py-2">Time</th>
              <th className="px-3 py-2">Dir</th>
              <th className="px-3 py-2">Score</th>
              <th className="px-3 py-2">Decision</th>
              <th className="px-3 py-2">Outcome</th>
              <th className="px-3 py-2">Net</th>
              <th className="px-3 py-2">Top driver</th>
            </tr>
          </thead>
          <tbody>
            {sel.per_trade.slice(0, 50).map((t, i) => (
              <tr key={i} className="border-b last:border-0">
                <td className="px-3 py-1">{t.time}</td>
                <td className="px-3 py-1">{t.direction > 0 ? "L" : "S"}</td>
                <td className="px-3 py-1">{t.score.toFixed(4)}</td>
                <td className="px-3 py-1">{t.decision}</td>
                <td className="px-3 py-1">{t.win ? "win" : "loss"}</td>
                <td className="px-3 py-1">{t.net_profit.toFixed(2)}</td>
                <td className="px-3 py-1">
                  {t.top_drivers[0] ? t.top_drivers[0].feature + " (" + t.top_drivers[0].shap.toFixed(2) + ")" : "-"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {sel.per_trade.length > 50 && (
          <p className="px-3 py-2 text-xs text-slate-400">
            Showing 50 of {sel.per_trade.length} trades.
          </p>
        )}
      </div>

      <p className="text-xs text-slate-500">{report.disclaimer}</p>
    </div>
  );
}

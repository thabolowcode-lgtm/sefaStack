"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Alert, Button, Card, Col, Row, Space, Table, Tag, Typography } from "antd";
import { api, API_URL } from "@/lib/api";
import { getToken } from "@/lib/auth";
import EquityChart from "@/components/EquityChart";
import MetricCard from "@/components/MetricCard";
import UpdateModelModal from "@/components/UpdateModelModal";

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
      feature_importance: { feature: string; importance: number }[];
      per_trade: {
        time: string;
        direction: number;
        score: number;
        decision: string;
        win: number;
        net_profit: number;
        top_drivers: { feature: string; shap: number }[];
      }[];
      random_baseline: {
        n_sims: number;
        mean_expectancy: number;
        model_percentile: number;
      } | null;
    };
    all_groups: { model: { metrics: Metrics } };
  };
  walk_forward: {
    folds: number;
    improved_windows: number;
    total_windows: number;
    windows: {
      window: number;
      test_start: string | null;
      test_trades: number;
      n_kept: number;
      unfiltered_expectancy: number | null;
      filtered_expectancy: number | null;
      improved: boolean;
    }[];
  } | null;
  apply_results: {
    rules: { feature: string; direction: number; operator: string; threshold: number }[];
    rule_effects: {
      rule: { feature: string; direction: number; operator: string; threshold: number };
      net_removed: number;
      top10_winners_removed: number;
    }[];
    comparison: {
      base: { trades: number; win_rate: number | null; expectancy: number | null; net_profit: number };
      kept: { trades: number; win_rate: number | null; expectancy: number | null; net_profit: number };
    };
    driver_simulations: {
      feature: string;
      neutral: number;
      n_kept: number;
      expectancy: number | null;
      net_profit: number;
      win_rate: number | null;
    }[];
  };
  drift: {
    z_threshold: number;
    drifted_count: number;
    max_abs_z: number;
    drifted_features: string[];
    features: { feature: string; train_mean: number; test_mean: number; z: number; drifted: boolean }[];
  };
}

function pct(x: number | null): string {
  return x == null ? "-" : (x * 100).toFixed(1) + "%";
}

function num(x: number | null): string {
  return x == null ? "-" : x.toFixed(2);
}

function subsetMetrics(rows: { win: number; net_profit: number }[]) {
  const trades = rows.length;
  const wins = rows.reduce((s, r) => s + r.win, 0);
  const net = rows.reduce((s, r) => s + r.net_profit, 0);
  const gw = rows.filter((r) => r.net_profit > 0).reduce((s, r) => s + r.net_profit, 0);
  const gl = Math.abs(rows.filter((r) => r.net_profit < 0).reduce((s, r) => s + r.net_profit, 0));
  return {
    trades,
    win_rate: trades ? wins / trades : null,
    net_profit: net,
    expectancy: trades ? net / trades : null,
    profit_factor: gl > 0 ? gw / gl : null,
  };
}

export default function ReportPage({ params, searchParams }: { params: { id: string }; searchParams: { from?: string } }) {
  const token = getToken();
  const router = useRouter();
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState("");
  const [insight, setInsight] = useState("");
  const [insightError, setInsightError] = useState("");
  const [generating, setGenerating] = useState(false);
  const [insightChecked, setInsightChecked] = useState(false);
  const [offDriver, setOffDriver] = useState<string | null>(null);
  const [runMeta, setRunMeta] = useState<{ version: number; n_trades: number | null; parent_run_id: string | null } | null>(null);
  const [parentReport, setParentReport] = useState<Report | null>(null);
  const [updating, setUpdating] = useState(false);
  const [downloadingSet, setDownloadingSet] = useState(false);

  useEffect(() => {
    if (!token) return;
    api<Report>("/api/runs/" + params.id + "/report", { token })
      .then(setReport)
      .catch((e) => setError((e as Error).message));
    api<{ version: number; n_trades: number | null; parent_run_id: string | null }>("/api/runs/" + params.id, { token })
      .then(setRunMeta)
      .catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!token || !runMeta?.parent_run_id) return;
    api<Report>("/api/runs/" + runMeta.parent_run_id + "/report", { token })
      .then(setParentReport)
      .catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token, runMeta?.parent_run_id]);

  useEffect(() => {
    if (!token) return;
    api<{ ok: boolean; insight?: string }>("/api/runs/" + params.id + "/insights", { token })
      .then((r) => {
        if (r.ok && r.insight) setInsight(r.insight);
        setInsightChecked(true);
      })
      .catch(() => setInsightChecked(true));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function generateInsights() {
    if (!token) return;
    setGenerating(true);
    setInsightError("");
    api<{ ok: boolean; insight?: string; reason?: string }>("/api/runs/" + params.id + "/insights", { method: "POST", token })
      .then((r) => {
        if (!r.ok) setInsightError(r.reason || "Could not generate insights.");
        else setInsight(r.insight || "");
      })
      .catch((e) => setInsightError((e as Error).message))
      .finally(() => setGenerating(false));
  }

  async function downloadSet() {
    if (!token || downloadingSet) return;
    setDownloadingSet(true);
    try {
      const res = await fetch(API_URL + "/api/runs/" + params.id + "/set", { headers: { Authorization: "Bearer " + token } });
      if (!res.ok) {
        setInsightError("Could not download the .set file.");
        return;
      }
      const text = await res.text();
      const blob = new Blob([text], { type: "text/plain" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "sefastack_rules.set";
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      setInsightError((e as Error).message);
    } finally {
      setDownloadingSet(false);
    }
  }

  if (error) return <Alert type="error" message={error} showIcon />;
  if (!report) return <div style={{ textAlign: "center", padding: 48 }}>Loading report...</div>;

  const sel = report.final_test.selected;
  const unf = report.final_test.unfiltered;
  const selM = sel.model.metrics;
  const allM = report.final_test.all_groups.model.metrics;
  const v = sel.verdict;

  const COLORS = { unfiltered: "#64748b", selected: "#1B7F8E", all_groups: "#1F9D55" };
  const rows = [
    { key: "Unfiltered", set: "Unfiltered", m: unf, color: COLORS.unfiltered },
    { key: "Selected groups", set: "Selected groups", m: selM, color: COLORS.selected },
    { key: "All groups", set: "All groups", m: allM, color: COLORS.all_groups },
  ];
  const series = [
    { name: "Unfiltered", data: report.equity.unfiltered, color: COLORS.unfiltered },
    { name: "Selected groups", data: report.equity.selected_kept, color: COLORS.selected },
    { name: "All groups", data: report.equity.all_groups_kept, color: COLORS.all_groups },
  ];

  const metricCols = [
    { title: "Set", dataIndex: "set", render: (txt: string, rec: any) => <Space size={6}><span style={{ width: 10, height: 10, borderRadius: 5, background: rec.color, display: "inline-block" }} />{txt}</Space> },
    { title: "Trades", dataIndex: "trades" },
    { title: "Win rate", dataIndex: "win_rate", render: pct },
    { title: "Net profit", dataIndex: "net_profit", render: num },
    { title: "Expectancy", dataIndex: "expectancy", render: num },
    { title: "Profit factor", dataIndex: "profit_factor", render: num },
    { title: "Max DD", dataIndex: "max_drawdown", render: num },
    { title: "Longest losing run", dataIndex: "longest_losing_run" },
  ];
  const metricData = rows.map((r) => ({ key: r.key, set: r.set, color: r.color, ...r.m }));

  const tradeCols = [
    { title: "Time", dataIndex: "time" },
    { title: "Dir", dataIndex: "direction", render: (d: number) => (d > 0 ? "L" : "S") },
    { title: "Score", dataIndex: "score", render: (v: number) => v.toFixed(4) },
    { title: "Decision", dataIndex: "decision" },
    { title: "Outcome", dataIndex: "win", render: (w: number) => (w ? "win" : "loss") },
    { title: "Net", dataIndex: "net_profit", render: (v: number) => v.toFixed(2) },
    { title: "Top driver", dataIndex: "top_drivers", render: (td: { feature: string; shap: number }[]) => (td[0] ? td[0].feature + " (" + td[0].shap.toFixed(2) + ")" : "-") },
  ];
  const tradeData = sel.per_trade.map((t, i) => ({ key: i, ...t }));

  const sim = report.apply_results?.driver_simulations?.find((s) => s.feature === offDriver);
  const shown = sim
    ? { label: sim.feature + " neutralised", trades: sim.n_kept, win_rate: sim.win_rate, expectancy: sim.expectancy, net_profit: sim.net_profit }
    : { label: "All drivers on (baseline)", trades: sel.model.n_kept, win_rate: selM.win_rate, expectancy: selM.expectancy, net_profit: selM.net_profit };

  const prevM = parentReport?.final_test.selected.model.metrics;
  const cutoff = parentReport?.final_test.selected.per_trade.reduce((m, t) => (t.time > m ? t.time : m), "") || "";
  const newTrades = sel.per_trade.filter((t) => t.time > cutoff);
  const newM = subsetMetrics(newTrades);

  return (
    <Space direction="vertical" size="large" style={{ width: "100%" }}>
      <Link href={searchParams.from ? "/projects/" + searchParams.from : "/projects"}>
        <Button type="link" style={{ paddingLeft: 0 }}>← Back</Button>
      </Link>

      <Alert
        type={v.label === "pass" ? "success" : v.label === "no_edge" ? "warning" : "info"}
        showIcon
        message={"Verdict: " + v.label.replace("_", " ")}
        description={v.reason}
      />

      {sel.random_baseline && (
        <Alert
          type="info"
          showIcon
          message={
            "Robustness: the model's kept-trades expectancy beats " +
            Math.round(sel.random_baseline.model_percentile * 100) +
            "% of random same-size filters."
          }
          description={
            "Randomly selecting the same number of trades yields a mean expectancy of " +
            num(sel.random_baseline.mean_expectancy) +
            ". A higher percentile suggests the edge is not just from keeping fewer trades."
          }
        />
      )}

      {report.drift && report.drift.drifted_count > 0 && (
        <Alert
          type="warning"
          showIcon
          message={"Drift: " + report.drift.drifted_count + " feature(s) shifted between training and test."}
          description={
            "These features moved by more than " +
            report.drift.z_threshold +
            " standard deviations: " +
            report.drift.drifted_features.join(", ") +
            ". The market regime may have changed, so treat these results with extra caution."
          }
        />
      )}

      {runMeta && (
        <Card
          title={"Model v" + runMeta.version + (runMeta.version > 1 ? " · updated from v" + (runMeta.version - 1) : "")}
          extra={<Button type="primary" onClick={() => setUpdating(true)}>Update with new trades</Button>}
        >
          <Typography.Text type="secondary">
            {runMeta.n_trades != null ? "Trained on " + runMeta.n_trades + " trades. " : ""}
            Upload the trades taken since this model was built to retrain it as v{runMeta.version + 1}.
          </Typography.Text>
        </Card>
      )}

      {runMeta?.parent_run_id && prevM && (
        <Card title="Model update — before vs after">
          <Typography.Text type="secondary" style={{ fontSize: 12 }}>
            Previous model v{runMeta.version - 1} vs updated model v{runMeta.version}, with the updated
            model also measured on only the {newM.trades} new trades added since v{runMeta.version - 1}.
          </Typography.Text>
          <Table
            size="small"
            pagination={false}
            style={{ marginTop: 12 }}
            columns={[
              { title: "Metric", dataIndex: "metric" },
              { title: "Previous (v" + (runMeta.version - 1) + ")", dataIndex: "prev" },
              { title: "Updated (all trades)", dataIndex: "upd" },
              { title: "Updated (new trades)", dataIndex: "newT" },
            ]}
            dataSource={[
              { key: "trades", metric: "Trades", prev: prevM.trades, upd: selM.trades, newT: newM.trades },
              { key: "win", metric: "Win rate", prev: pct(prevM.win_rate), upd: pct(selM.win_rate), newT: pct(newM.win_rate) },
              { key: "net", metric: "Net profit", prev: num(prevM.net_profit), upd: num(selM.net_profit), newT: num(newM.net_profit) },
              { key: "exp", metric: "Expectancy", prev: num(prevM.expectancy), upd: num(selM.expectancy), newT: num(newM.expectancy) },
              { key: "pf", metric: "Profit factor", prev: num(prevM.profit_factor), upd: num(selM.profit_factor), newT: num(newM.profit_factor) },
            ]}
          />
        </Card>
      )}

      {report.apply_results && (
        <Card
          title="Simple rules"
          extra={<Button onClick={downloadSet} loading={downloadingSet}>Download .set</Button>}
        >
          {report.apply_results.rules.length === 0 ? (
            <Typography.Text type="secondary">No simple rule improved comparison-period expectancy; use the smart filter.</Typography.Text>
          ) : (
            <ul style={{ margin: 0, paddingLeft: 20 }}>
              {report.apply_results.rules.map((r, i) => {
                const eff = report.apply_results.rule_effects[i];
                return (
                  <li key={i}>
                    <strong>{r.feature} {r.operator} {r.threshold.toFixed(3)}</strong>{" "}
                    ({r.direction === 1 ? "longs" : "shorts"})
                    {eff && (
                      <Typography.Text type="secondary" style={{ fontSize: 12 }}>
                        {" — removes "}{eff.net_removed.toFixed(2)}{" net, "}{eff.top10_winners_removed}{" of the top 10 winners"}
                      </Typography.Text>
                    )}
                  </li>
                );
              })}
            </ul>
          )}
          {report.apply_results.comparison && (
            <Typography.Paragraph type="secondary" style={{ fontSize: 12, marginBottom: 0, marginTop: 12 }}>
              Comparison period: expectancy{" "}
              {report.apply_results.comparison.base.expectancy != null ? report.apply_results.comparison.base.expectancy.toFixed(2) : "-"}{" "}
              → {report.apply_results.comparison.kept.expectancy != null ? report.apply_results.comparison.kept.expectancy.toFixed(2) : "-"}{" "}
              ({report.apply_results.comparison.kept.trades} trades kept).
            </Typography.Paragraph>
          )}
        </Card>
      )}

      <Card
        title="SefaAI insights"
        extra={!insight && insightChecked ? <Button type="primary" onClick={generateInsights} loading={generating}>Generate insights</Button> : null}
      >
        {insightError && <Alert type="error" message={insightError} showIcon style={{ marginBottom: 12 }} />}
        {insight ? (
          <Typography.Paragraph style={{ whiteSpace: "pre-line", marginBottom: 0 }}>{insight}</Typography.Paragraph>
        ) : !insightChecked ? (
          <Typography.Text type="secondary">Checking for insights…</Typography.Text>
        ) : (
          <Typography.Text type="secondary">
            Have sefaAI analyse this run: how the strategy behaves, which indicators drive it, and how the filter changes performance. It is generated once and then cached.
          </Typography.Text>
        )}
      </Card>

      <Row gutter={[12, 12]}>
        <Col xs={12} sm={6}><MetricCard label="Kept trades" value={String(sel.model.n_kept)} /></Col>
        <Col xs={12} sm={6}><MetricCard label="Threshold" value={sel.model.threshold.toFixed(4)} /></Col>
        <Col xs={12} sm={6}><MetricCard label="Symbol" value={report.symbol} /></Col>
        <Col xs={12} sm={6}><MetricCard label="Timeframe" value={report.timeframe} /></Col>
      </Row>

      <Card title="Performance (final test)">
        <Table size="small" pagination={false} columns={metricCols} dataSource={metricData} scroll={{ x: true }} />
      </Card>

      {report.walk_forward && (
        <Card title="Walk-forward (rolling windows)">
          <Typography.Text type="secondary" style={{ fontSize: 12 }}>
            Retrained on an expanding window and tested on the next fold — the filter improved{" "}
            {report.walk_forward.improved_windows} of {report.walk_forward.total_windows} windows. An edge
            should survive re-training as new data arrives, not just on one slice.
          </Typography.Text>
          <Table
            size="small"
            pagination={false}
            style={{ marginTop: 12 }}
            columns={[
              { title: "Window", dataIndex: "window" },
              { title: "Test trades", dataIndex: "test_trades" },
              { title: "Kept", dataIndex: "n_kept" },
              { title: "Unfiltered exp.", dataIndex: "unfiltered_expectancy", render: num },
              { title: "Filtered exp.", dataIndex: "filtered_expectancy", render: num },
              { title: "Improved", dataIndex: "improved", render: (x: boolean) => (x ? "yes" : "no") },
            ]}
            dataSource={report.walk_forward.windows.map((w) => ({ key: w.window, ...w }))}
          />
        </Card>
      )}

      {sel.feature_importance && sel.feature_importance.length > 0 && (
        <Card title="What drives the filter">
          <Typography.Text type="secondary" style={{ fontSize: 12 }}>
            Mean absolute SHAP across the final test. Larger bars matter more to the take/skip decision.
          </Typography.Text>
          <div style={{ marginTop: 12 }}>
            {sel.feature_importance.slice(0, 12).map((f) => {
              const max = sel.feature_importance[0]?.importance || 1;
              return (
                <div key={f.feature} style={{ display: "flex", alignItems: "center", gap: 12, marginBottom: 8 }}>
                  <code style={{ width: 128, flexShrink: 0, fontSize: 12 }}>{f.feature}</code>
                  <div style={{ flex: 1, height: 8, background: "rgba(0,0,0,0.08)", borderRadius: 4, overflow: "hidden" }}>
                    <div
                      style={{
                        height: "100%",
                        width: Math.max(2, Math.round((f.importance / max) * 100)) + "%",
                        background: "#1B7F8E",
                        borderRadius: 4,
                      }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </Card>
      )}

      {report.apply_results?.driver_simulations?.length > 0 && (
        <Card title="Driver impact">
          <Typography.Text type="secondary" style={{ fontSize: 12 }}>
            Neutralise one driver at a time (set it to its training-period average) to see how the final-test result would change. This is a what-if estimate, not a new model.
          </Typography.Text>
          <Space wrap style={{ marginTop: 12 }}>
            <Tag.CheckableTag checked={offDriver === null} onChange={() => setOffDriver(null)}>All drivers on</Tag.CheckableTag>
            {report.apply_results.driver_simulations.map((s) => (
              <Tag.CheckableTag key={s.feature} checked={offDriver === s.feature} onChange={() => setOffDriver(offDriver === s.feature ? null : s.feature)}>
                {s.feature}
              </Tag.CheckableTag>
            ))}
          </Space>
          <Card size="small" style={{ marginTop: 16 }}>
            <Typography.Text strong>{shown.label}</Typography.Text>
            <Row gutter={16} style={{ marginTop: 8 }}>
              <Col span={6}><Typography.Text type="secondary">Kept trades</Typography.Text><div style={{ fontWeight: 600 }}>{shown.trades}</div></Col>
              <Col span={6}><Typography.Text type="secondary">Win rate</Typography.Text><div style={{ fontWeight: 600 }}>{pct(shown.win_rate)}</div></Col>
              <Col span={6}><Typography.Text type="secondary">Expectancy</Typography.Text><div style={{ fontWeight: 600 }}>{num(shown.expectancy)}</div></Col>
              <Col span={6}><Typography.Text type="secondary">Net profit</Typography.Text><div style={{ fontWeight: 600 }}>{num(shown.net_profit)}</div></Col>
            </Row>
            {sim && <Typography.Text type="secondary" style={{ fontSize: 12 }}>Driver neutralised to training mean ({sim.neutral.toFixed(4)}).</Typography.Text>}
          </Card>
        </Card>
      )}

      <Card title="Equity curves (final test)">
        <EquityChart series={series} />
      </Card>

      <Card title="Per-trade decisions">
        <Table
          size="small"
          columns={tradeCols}
          dataSource={tradeData}
          pagination={{
            pageSize: 50,
            showSizeChanger: { showSearch: false },
            pageSizeOptions: [20, 50, 100, 200],
            showTotal: (total) => total + " trades",
          }}
          scroll={{ x: true }}
        />
      </Card>

      <UpdateModelModal
        open={updating}
        onClose={() => setUpdating(false)}
        runId={params.id}
        version={runMeta?.version ?? 1}
        onUpdated={() => {
          if (searchParams.from) router.push("/projects/" + searchParams.from);
        }}
      />

      <Typography.Text type="secondary" style={{ fontSize: 12 }}>{report.disclaimer}</Typography.Text>
    </Space>
  );
}

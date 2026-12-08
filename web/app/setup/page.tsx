"use client";

import { useState, type ChangeEvent } from "react";
import Link from "next/link";
import { Alert, Button, Card, Input, Space, Steps, Typography } from "antd";
import { api, API_URL } from "@/lib/api";
import { useToken } from "@/lib/useToken";

interface ModifyResult {
  ok: boolean;
  code?: string;
  summary?: string;
  warnings?: string[];
  reason?: string;
}

const LOGGER_CODE = `#include <TradeLogger.mqh>

int OnInit()
  {
   if(!TL_Init(_Symbol, _Period)) return INIT_FAILED;
   return INIT_SUCCEEDED;
  }

// Call right after an entry deal fills (pass the deal ticket):
void OnTradeTransaction(const MqlTradeTransaction& trans,
                        const MqlTradeRequest& request,
                        const MqlTradeResult& result)
  {
   if(trans.type == TRADE_TRANSACTION_DEAL_ADD && trans.deal != 0)
      TL_LogEntry(trans.deal);
  }

// Export the CSV after a single (non-optimisation) backtest:
double OnTester()
  {
   TL_Export("trades_" + _Symbol + ".csv");
   return 0.0;
  }`;

const STEPS = [
  "Copy TradeLogger.mqh",
  "Wire the logger into your EA",
  "Run a single backtest",
  "Find the CSV",
  "Upload it to SefaStack",
];

export default function SetupPage() {
  const token = useToken();
  const [step, setStep] = useState(0);
  const [finished, setFinished] = useState(false);
  const [copied, setCopied] = useState(false);
  const [eaSource, setEaSource] = useState("");
  const [modifying, setModifying] = useState(false);
  const [modResult, setModResult] = useState<ModifyResult | null>(null);
  const [modError, setModError] = useState("");
  const [copiedResult, setCopiedResult] = useState(false);
  const [fileName, setFileName] = useState("");

  function advance() {
    if (step === STEPS.length - 1) setFinished(true);
    else setStep((s) => s + 1);
  }

  async function copyCode() {
    try {
      await navigator.clipboard.writeText(LOGGER_CODE);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // clipboard may be unavailable
    }
  }

  function runModify() {
    if (!token || !eaSource.trim()) return;
    setModifying(true);
    setModError("");
    setModResult(null);
    setCopiedResult(false);
    api<ModifyResult>("/api/wire-logger", { method: "POST", token, body: JSON.stringify({ source: eaSource }) })
      .then((r) => {
        if (!r.ok) setModError(r.reason || "The model could not wire the logger.");
        else setModResult(r);
      })
      .catch((e) => setModError((e as Error).message))
      .finally(() => setModifying(false));
  }

  async function copyResult() {
    if (!modResult?.code) return;
    try {
      await navigator.clipboard.writeText(modResult.code);
      setCopiedResult(true);
      setTimeout(() => setCopiedResult(false), 2000);
    } catch {
      // clipboard may be unavailable
    }
  }

  function downloadCode() {
    if (!modResult?.code) return;
    const blob = new Blob([modResult.code], { type: "text/plain" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "ea_with_sefa_logger.mq5";
    a.click();
    URL.revokeObjectURL(url);
  }

  function handleFile(e: ChangeEvent<HTMLInputElement>) {
    const f = e.target.files?.[0];
    e.target.value = "";
    if (!f) return;
    const reader = new FileReader();
    reader.onload = () => {
      const text = typeof reader.result === "string" ? reader.result : "";
      if (text) {
        setEaSource(text);
        setFileName(f.name);
      }
    };
    reader.onerror = () => setFileName("");
    reader.readAsText(f);
  }

  return (
    <Space direction="vertical" size="large" style={{ width: "100%" }}>
      <div>
        <Typography.Title level={4} style={{ margin: "0 0 4px" }}>
          Logger setup wizard
        </Typography.Title>
        <Typography.Text type="secondary">
          Wire the trade logger into your EA, run one backtest, and export the logger CSV that SefaStack trains on. It accepts v4 or v5 (with an <code>exit_time</code> column).
        </Typography.Text>
      </div>

      {finished ? (
        <Card>
          <div style={{ textAlign: "center", padding: 24 }}>
            <Typography.Title level={4}>You&apos;re all set.</Typography.Title>
            <Typography.Paragraph type="secondary">
              Your EA now logs trades to the logger CSV. Upload it to a project to train your filter.
            </Typography.Paragraph>
            <Link href="/projects">
              <Button type="primary">Go to Strategies</Button>
            </Link>
          </div>
        </Card>
      ) : (
        <Card>
          <Steps
            size="small"
            current={step}
            onChange={(i) => setStep(i)}
            items={STEPS.map((t) => ({ title: t }))}
            style={{ marginBottom: 20 }}
          />
          <Typography.Title level={5} style={{ marginTop: 0 }}>
            Step {step + 1} of {STEPS.length}: {STEPS[step]}
          </Typography.Title>
          <div>
            {step === 0 && (
              <Space direction="vertical" size="small">
                <Typography.Paragraph>
                  Download <code>TradeLogger.mqh</code> (v5) and copy it into MetaTrader 5&apos;s include folder.
                </Typography.Paragraph>
                <a href={API_URL + "/api/mql5/TradeLogger.mqh"}>
                  <Button type="primary">Download TradeLogger.mqh (v5)</Button>
                </a>
                <ol style={{ paddingLeft: 20 }}>
                  <li>In MT5, open <strong>File → Open Data Folder</strong>.</li>
                  <li>Go into <strong>MQL5 → Include</strong>.</li>
                  <li>Paste <code>TradeLogger.mqh</code> there.</li>
                </ol>
              </Space>
            )}

            {step === 1 && (
              <Space direction="vertical" size="small" style={{ width: "100%" }}>
                <Typography.Paragraph>
                  Paste your EA&apos;s <code>.mq5</code> source and SefaStack will wire the logger in for you (via sefaAI). The logger only records — it never changes your entries, exits, stops or sizing.
                </Typography.Paragraph>

                {token === undefined ? null : token === null ? (
                  <Alert type="warning" showIcon message={<><Link href="/login">Sign in</Link> to auto-wire with sefaAI, or use the manual snippet below.</>} />
                ) : (
                  <>
                    <Input.TextArea
                      value={eaSource}
                      onChange={(e) => setEaSource(e.target.value)}
                      spellCheck={false}
                      placeholder="// paste your full .mq5 Expert Advisor source here..."
                      style={{ minHeight: 240, fontFamily: "monospace", fontSize: 12 }}
                    />

                    <Space wrap>
                      <label>
                        <input type="file" accept=".mq5" onChange={handleFile} style={{ display: "none" }} />
                        <Button>Or upload an .mq5 file</Button>
                      </label>
                      {fileName && <Typography.Text type="secondary">{fileName}</Typography.Text>}
                    </Space>

                    <Space>
                      <Button type="primary" onClick={runModify} loading={modifying} disabled={!eaSource.trim()}>
                        {modifying ? "Wiring the logger…" : "Wire the logger into my EA"}
                      </Button>
                      {modifying && <Typography.Text type="secondary">Calling sefaAI, this can take ~30s…</Typography.Text>}
                    </Space>

                    <Typography.Text type="secondary" style={{ fontSize: 12 }}>
                      Your EA source is sent to sefaAI for this step — don&apos;t paste code you must keep private.
                    </Typography.Text>

                    {modError && <Alert type="error" showIcon message={"Couldn't wire the logger: " + modError} />}

                    {modResult && (
                      <Space direction="vertical" size="small" style={{ width: "100%" }}>
                        {modResult.summary && (
                          <Typography.Text type="secondary">
                            <strong>What changed:</strong> {modResult.summary}
                          </Typography.Text>
                        )}
                        {modResult.warnings && modResult.warnings.length > 0 && (
                          <ul style={{ margin: 0, paddingLeft: 20, color: "#d48806" }}>
                            {modResult.warnings.map((w, i) => (
                              <li key={i}>{w}</li>
                            ))}
                          </ul>
                        )}
                        <pre style={{ maxHeight: 384, overflow: "auto", background: "rgba(0,0,0,0.04)", padding: 12, borderRadius: 8, fontSize: 12 }}>
                          {modResult.code}
                        </pre>
                        <Space>
                          <Button onClick={copyResult}>{copiedResult ? "Copied ✓" : "Copy code"}</Button>
                          <Button onClick={downloadCode}>Download .mq5</Button>
                        </Space>
                      </Space>
                    )}
                  </>
                )}

                <details>
                  <summary style={{ cursor: "pointer", color: "rgba(0,0,0,0.45)", fontSize: 12 }}>
                    Prefer to wire it by hand? Show the code.
                  </summary>
                  <pre style={{ marginTop: 8, overflowX: "auto", background: "rgba(0,0,0,0.04)", padding: 12, borderRadius: 8, fontSize: 12 }}>
                    {LOGGER_CODE}
                  </pre>
                  <Button size="small" onClick={copyCode} style={{ marginTop: 8 }}>
                    {copied ? "Copied ✓" : "Copy code"}
                  </Button>
                </details>
              </Space>
            )}

            {step === 2 && (
              <ol style={{ paddingLeft: 20 }}>
                <li>Open the Strategy Tester (Ctrl+R) and select your <strong>symbol</strong> and <strong>timeframe</strong>.</li>
                <li>Run <strong>one</strong> backtest with optimisation turned off.</li>
                <li>The logger records every entry&apos;s features, then pairs each closed trade with its outcome and <code>exit_time</code>.</li>
              </ol>
            )}

            {step === 3 && (
              <ol style={{ paddingLeft: 20 }}>
                <li>Open <strong>File → Open Data Folder</strong>, then <strong>Common → Files</strong>.</li>
                <li>Your CSV is named <code>trades_&lt;symbol&gt;.csv</code> — <code>TL_Export</code> appends the symbol + timeframe automatically (e.g. <code>trades_XAUUSD_M30.csv</code>).</li>
                <li>Open it and confirm the header includes <code>exit_time</code> and <code>feature_version</code> (v5).</li>
              </ol>
            )}

            {step === 4 && (
              <Space direction="vertical" size="small">
                <Typography.Paragraph>
                  Upload that CSV to a SefaStack project — it will validate it and start training your filter.
                </Typography.Paragraph>
                <Link href="/projects">
                  <Button type="primary">Go to Strategies</Button>
                </Link>
              </Space>
            )}
          </div>

          <div style={{ display: "flex", justifyContent: "space-between", marginTop: 24, paddingTop: 16, borderTop: "1px solid rgba(5,5,5,0.06)" }}>
            <Button type="text" onClick={advance}>
              Skip this step
            </Button>
            <Button type="primary" onClick={advance}>
              {step === STEPS.length - 1 ? "Finish" : "Mark done & continue"}
            </Button>
          </div>
        </Card>
      )}
    </Space>
  );
}

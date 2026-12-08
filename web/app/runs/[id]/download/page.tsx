"use client";

import { useEffect, useState, type ChangeEvent } from "react";
import Link from "next/link";
import { Alert, Button, Card, Input, List, Space, Steps, Typography } from "antd";
import { DownloadOutlined } from "@ant-design/icons";
import { api, API_URL } from "@/lib/api";
import { getToken } from "@/lib/auth";

interface DownloadResponse {
  urls: Record<string, string>;
  names: Record<string, string>;
  expires_in: number;
  verdict: string;
}

interface ModifyResult {
  ok: boolean;
  code?: string;
  summary?: string;
  warnings?: string[];
  reason?: string;
}

const WIRING_CODE = `// 1) Include the filter at the top of your EA:
#include <TradeFilter.mqh>

// 2) Add an input to toggle it (near your other inputs):
input bool InpUseSefaFilter = true;  // SefaStack take/skip filter

// 3) Initialise it in OnInit() (only when enabled):
int OnInit()
  {
   ...
   if(InpUseSefaFilter && !TF_Init(_Symbol, _Period)) return INIT_FAILED;
   return INIT_SUCCEEDED;
  }

// 4) Gate each new entry with TF_Allow(direction):
void OnNewBar()
  {
   ...
   if(YOUR_LONG_SIGNAL  && (!InpUseSefaFilter || TF_Allow(1)))  YOUR_OPEN_LONG();
   if(YOUR_SHORT_SIGNAL && (!InpUseSefaFilter || TF_Allow(-1))) YOUR_OPEN_SHORT();
   ...
  }

// 5) Release it in OnDeinit():
void OnDeinit(const int reason) { if(InpUseSefaFilter) TF_Deinit(); }`;

const FILE_DESC: Record<string, string> = {
  model: "Python parity check",
  tree: "the filter MT5 loads",
  config: "generated per model",
  metadata: "model metadata",
};

const STEPS = [
  "Download the files",
  "Install the model file",
  "Install the include files",
  "Wire the filter into your EA",
  "Verify in MetaTrader 5",
];

export default function DownloadPage({ params, searchParams }: { params: { id: string }; searchParams: { from?: string } }) {
  const token = getToken();
  const [dl, setDl] = useState<DownloadResponse | null>(null);
  const [error, setError] = useState("");
  const [step, setStep] = useState(0);
  const [finished, setFinished] = useState(false);
  const [eaSource, setEaSource] = useState("");
  const [modifying, setModifying] = useState(false);
  const [modResult, setModResult] = useState<ModifyResult | null>(null);
  const [modError, setModError] = useState("");
  const [copied, setCopied] = useState(false);
  const [fileName, setFileName] = useState("");
  const [packaging, setPackaging] = useState(false);

  useEffect(() => {
    if (!token) return;
    api<DownloadResponse>("/api/runs/" + params.id + "/download", { token })
      .then(setDl)
      .catch((e) => setError((e as Error).message));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (error) return <Alert type="error" message={error} showIcon />;
  if (!dl) return <div style={{ textAlign: "center", padding: 48 }}>Preparing download…</div>;

  const warn = dl.verdict === "no_edge" || dl.verdict === "inconclusive";
  const treeName = dl.names?.tree ?? "<symbol>_<timeframe>_sefastack_model.txt";

  function advance() {
    if (step === STEPS.length - 1) setFinished(true);
    else setStep((s) => s + 1);
  }

  function runModify() {
    if (!token || !eaSource.trim()) return;
    setModifying(true);
    setModError("");
    setModResult(null);
    setCopied(false);
    api<ModifyResult>("/api/runs/" + params.id + "/modify-ea", { method: "POST", token, body: JSON.stringify({ source: eaSource }) })
      .then((r) => {
        if (!r.ok) setModError(r.reason || "The model could not modify the EA.");
        else setModResult(r);
      })
      .catch((e) => setModError((e as Error).message))
      .finally(() => setModifying(false));
  }

  async function copyCode() {
    if (!modResult?.code) return;
    try {
      await navigator.clipboard.writeText(modResult.code);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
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
    a.download = "ea_with_sefa_filter.mq5";
    a.click();
    URL.revokeObjectURL(url);
  }

  async function downloadPackage() {
    if (!token || packaging) return;
    setPackaging(true);
    try {
      const res = await fetch(API_URL + "/api/runs/" + params.id + "/download-package", {
        headers: { Authorization: "Bearer " + token },
      });
      if (!res.ok) {
        setError("Could not download the package.");
        return;
      }
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "sefastack_filter.zip";
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setPackaging(false);
    }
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
      <Link href={searchParams.from ? "/projects/" + searchParams.from : "/projects"}>
        <Button type="link" style={{ paddingLeft: 0 }}>← Back</Button>
      </Link>

      {warn && (
        <Alert
          type="warning"
          showIcon
          message={"Demo only. This model's verdict is " + dl.verdict.replace("_", " ") + "."}
          description="It has not shown a reliable edge, so treat it as a demo/testing artifact, not a filter to trade live."
        />
      )}

      {finished ? (
        <Card>
          <div style={{ textAlign: "center", padding: 24 }}>
            <Typography.Title level={4}>You&apos;re all set.</Typography.Title>
            <Typography.Paragraph type="secondary">
              The filter is installed and wired up. Run a backtest and compare a few sampled trades against Python to confirm parity.
            </Typography.Paragraph>
            <Link href={searchParams.from ? "/projects/" + searchParams.from : "/projects"}>
              <Button type="primary">Back to project</Button>
            </Link>
          </div>
        </Card>
      ) : (
        <Card>
          <Steps size="small" current={step} onChange={(i) => setStep(i)} items={STEPS.map((t) => ({ title: t }))} style={{ marginBottom: 20 }} />
          <Typography.Title level={5} style={{ marginTop: 0 }}>
            Step {step + 1} of {STEPS.length}: {STEPS[step]}
          </Typography.Title>
          <div>
            {step === 0 && (
              <Space direction="vertical" size="small">
                <Button type="primary" icon={<DownloadOutlined />} onClick={downloadPackage} loading={packaging} style={{ marginBottom: 8 }}>
                  {packaging ? "Preparing package…" : "Download full filter package (.zip)"}
                </Button>
                <Typography.Paragraph type="secondary">
                  The .zip bundles everything — <code>TradeFilter.mqh</code>, <code>TradeLogger.mqh</code>, your <code>TradeFilterConfig.mqh</code> and the tree file — already arranged into the <code>MQL5/Include</code> and <code>Common/Files</code> folders, with an <code>INSTALL.txt</code>.
                </Typography.Paragraph>
                <Typography.Paragraph type="secondary">
                  Or download individually: <code>{treeName}</code> is the filter that MT5 loads; <code>model.onnx</code> is only for a Python-side parity check.
                </Typography.Paragraph>
                <List
                  dataSource={Object.entries(dl.urls)}
                  renderItem={([k, url]) => (
                    <List.Item>
                      <a href={url} target="_blank" rel="noreferrer">
                        <Button icon={<DownloadOutlined />}>
                          Download {dl.names?.[k] ?? k}
                          {FILE_DESC[k] ? " (" + FILE_DESC[k] + ")" : ""}
                        </Button>
                      </a>
                    </List.Item>
                  )}
                />
                <Typography.Text type="secondary" style={{ fontSize: 12 }}>
                  Links expire in {Math.round(dl.expires_in / 60)} minutes.
                </Typography.Text>
              </Space>
            )}

            {step === 1 && (
              <ol style={{ paddingLeft: 20 }}>
                <li>Copy <code>{treeName}</code> into the terminal&apos;s <strong>Common → Files</strong> folder so it works both live and in the Strategy Tester.</li>
                <li>In MT5, open <strong>File → Open Data Folder</strong>.</li>
                <li>Go up to the <strong>Common</strong> folder, then into <strong>Files</strong>.</li>
                <li>Paste <code>{treeName}</code> there — this is the file <code>TradeFilter.mqh</code> loads at init.</li>
              </ol>
            )}

            {step === 2 && (
              <Space direction="vertical" size="small">
                <Typography.Paragraph>Download these and copy them into <strong>MQL5 → Include</strong>:</Typography.Paragraph>
                <Space wrap>
                  <a href={API_URL + "/api/mql5/TradeFilter.mqh"}><Button icon={<DownloadOutlined />}>TradeFilter.mqh</Button></a>
                  <a href={API_URL + "/api/mql5/TradeLogger.mqh"}><Button icon={<DownloadOutlined />}>TradeLogger.mqh</Button></a>
                </Space>
                <Typography.Text type="secondary" style={{ fontSize: 12 }}>
                  <code>TradeFilterConfig.mqh</code> — the generated one you downloaded in the first step.
                </Typography.Text>
                <Typography.Text type="secondary" style={{ fontSize: 12 }}>
                  The filter reuses the logger&apos;s feature function, so both must be present.
                </Typography.Text>
              </Space>
            )}

            {step === 3 && (
              <Space direction="vertical" size="small" style={{ width: "100%" }}>
                <Typography.Paragraph>
                  Paste your Expert Advisor&apos;s <code>.mq5</code> source below and SefaStack will wire the filter in for you (via sefaAI). Review the output, replace your EA file with it, then recompile. The filter only gates new entries — it never touches exits or stops.
                </Typography.Paragraph>
                <Typography.Text type="secondary" style={{ fontSize: 12 }}>
                  Your EA source is sent to sefaAI for this step — don&apos;t paste code you must keep private.
                </Typography.Text>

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
                    {modifying ? "Modifying your EA…" : "Wire the filter into my EA"}
                  </Button>
                  {modifying && <Typography.Text type="secondary">Calling sefaAI, this can take ~30s…</Typography.Text>}
                </Space>

                {modError && <Alert type="error" showIcon message={"Couldn't modify your EA: " + modError} />}

                {modResult && (
                  <Space direction="vertical" size="small" style={{ width: "100%" }}>
                    {modResult.summary && (
                      <Typography.Text type="secondary"><strong>What changed:</strong> {modResult.summary}</Typography.Text>
                    )}
                    {modResult.warnings && modResult.warnings.length > 0 && (
                      <ul style={{ margin: 0, paddingLeft: 20, color: "#d48806" }}>
                        {modResult.warnings.map((w, i) => <li key={i}>{w}</li>)}
                      </ul>
                    )}
                    <pre style={{ maxHeight: 384, overflow: "auto", background: "rgba(0,0,0,0.04)", padding: 12, borderRadius: 8, fontSize: 12 }}>
                      {modResult.code}
                    </pre>
                    <Space>
                      <Button onClick={copyCode}>{copied ? "Copied ✓" : "Copy code"}</Button>
                      <Button onClick={downloadCode}>Download .mq5</Button>
                    </Space>
                  </Space>
                )}

                <details>
                  <summary style={{ cursor: "pointer", color: "rgba(0,0,0,0.45)", fontSize: 12 }}>
                    Prefer to wire it by hand? Show the reference.
                  </summary>
                  <pre style={{ marginTop: 8, overflowX: "auto", background: "rgba(0,0,0,0.04)", padding: 12, borderRadius: 8, fontSize: 12 }}>
                    {WIRING_CODE}
                  </pre>
                </details>
              </Space>
            )}

            {step === 4 && (
              <Space direction="vertical" size="small">
                <ol style={{ paddingLeft: 20 }}>
                  <li>Open each <code>.mqh</code> in MetaEditor and press F7 — all must compile with zero errors and zero warnings.</li>
                  <li>Run a backtest with the filter enabled and compare a few sampled trades&apos; features and scores against Python (LightGBM) — expect &lt; 1e-4.</li>
                  <li>If scores match, the filter is ready. If not, check the symbol, timeframe and feature version in <code>TradeFilterConfig.mqh</code>.</li>
                </ol>
                <Typography.Text type="secondary" style={{ fontSize: 12 }}>
                  SefaStack could not run MetaTrader 5, so these two checks are manual.
                </Typography.Text>
              </Space>
            )}
          </div>

          <div style={{ display: "flex", justifyContent: "space-between", marginTop: 24, paddingTop: 16, borderTop: "1px solid rgba(5,5,5,0.06)" }}>
            <Button type="text" onClick={advance}>Skip this step</Button>
            <Button type="primary" onClick={advance}>{step === STEPS.length - 1 ? "Finish" : "Mark done & continue"}</Button>
          </div>
        </Card>
      )}
    </Space>
  );
}

"use client";

import { useState, type ChangeEvent } from "react";
import Link from "next/link";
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
   TL_Export("trades_myea_v4.csv");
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
  const [marks, setMarks] = useState<Record<number, "done" | "skipped">>({});
  const [finished, setFinished] = useState(false);
  const [copied, setCopied] = useState(false);
  const [eaSource, setEaSource] = useState("");
  const [modifying, setModifying] = useState(false);
  const [modResult, setModResult] = useState<ModifyResult | null>(null);
  const [modError, setModError] = useState("");
  const [copiedResult, setCopiedResult] = useState(false);
  const [fileName, setFileName] = useState("");

  function advance(mark: "done" | "skipped") {
    setMarks((m) => ({ ...m, [step]: mark }));
    if (step === STEPS.length - 1) setFinished(true);
    else setStep((s) => s + 1);
  }

  function circleClass(i: number) {
    const mark = marks[i];
    if (mark === "done") return "bg-green-600 text-white border-green-600";
    if (mark === "skipped") return "bg-slate-300 text-white border-slate-300";
    if (i === step) return "bg-brand-600 text-white border-brand-600";
    return "bg-white text-slate-500 border-slate-300";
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
    api<ModifyResult>("/api/wire-logger", {
      method: "POST",
      token,
      body: JSON.stringify({ source: eaSource }),
    })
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
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Logger setup wizard</h1>
        <p className="mt-1 text-sm text-slate-600">
          Wire the trade logger into your EA, run one backtest, and export the v4 CSV that
          SefaStack trains on. V1 accepts the v4 CSV only (with an <code>exit_time</code> column).
        </p>
      </div>

      {finished ? (
        <div className="rounded-lg border border-green-200 bg-green-50 p-8 text-center">
          <div className="text-lg font-semibold text-green-800">You&apos;re all set.</div>
          <p className="mt-2 text-sm text-green-700">
            Your EA now logs trades to a v4 CSV. Upload it to a project to train your filter.
          </p>
          <Link
            href="/projects"
            className="mt-4 inline-block rounded-lg bg-brand-600 px-4 py-2 text-sm text-white hover:bg-brand-700"
          >
            Go to Projects
          </Link>
        </div>
      ) : (
        <div className="rounded-lg border border-slate-200 bg-white p-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-lg font-semibold">
              Step {step + 1} of {STEPS.length}: {STEPS[step]}
            </h2>
            <ol className="flex items-center">
              {STEPS.map((t, i) => (
                <li key={t} className="flex items-center">
                  <button
                    onClick={() => setStep(i)}
                    title={t}
                    aria-label={"Go to step " + (i + 1) + ": " + t}
                    className={
                      "flex h-7 w-7 items-center justify-center rounded-full border text-xs font-medium transition " +
                      circleClass(i)
                    }
                  >
                    {marks[i] === "done" ? "✓" : marks[i] === "skipped" ? "–" : i + 1}
                  </button>
                  {i < STEPS.length - 1 && <span className="mx-1 h-px w-4 bg-slate-300" />}
                </li>
              ))}
            </ol>
          </div>

          <div className="mt-5">
            {step === 0 && (
              <div className="space-y-3 text-sm text-slate-700">
                <p>
                  Download <code>TradeLogger.mqh</code> (v4) and copy it into MetaTrader 5&apos;s include
                  folder.
                </p>
                <a
                  href={API_URL + "/api/mql5/TradeLogger.mqh"}
                  className="inline-block rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700"
                >
                  Download TradeLogger.mqh (v4)
                </a>
                <ol className="list-decimal space-y-1 pl-5">
                  <li>In MT5, open <strong>File &rarr; Open Data Folder</strong>.</li>
                  <li>Go into <strong>MQL5 &rarr; Include</strong>.</li>
                  <li>Paste <code>TradeLogger.mqh</code> there.</li>
                </ol>
              </div>
            )}

            {step === 1 && (
              <div className="space-y-3 text-sm text-slate-700">
                <p>
                  Paste your EA&apos;s <code>.mq5</code> source and SefaStack will wire the logger in
                  for you (via sefaAI). The logger only records &mdash; it never changes your
                  entries, exits, stops or sizing.
                </p>

                {token === undefined ? null : token === null ? (
                  <p className="rounded-lg bg-amber-50 p-3 text-amber-800">
                    <Link href="/login" className="font-medium underline">
                      Sign in
                    </Link>{" "}
                    to auto-wire with sefaAI, or use the manual snippet below.
                  </p>
                ) : (
                  <>
                    <textarea
                      value={eaSource}
                      onChange={(e) => setEaSource(e.target.value)}
                      spellCheck={false}
                      placeholder={"// paste your full .mq5 Expert Advisor source here..."}
                      className="h-64 w-full rounded-lg border border-slate-300 bg-slate-50 p-3 font-mono text-xs leading-relaxed text-slate-800 outline-none focus:border-brand-400 focus:ring-2 focus:ring-brand-100"
                    />

                    <div className="flex flex-wrap items-center gap-2">
                      <label className="inline-flex cursor-pointer items-center rounded-lg border border-slate-300 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-white">
                        <input type="file" accept=".mq5" className="hidden" onChange={handleFile} />
                        Or upload an .mq5 file
                      </label>
                      {fileName && <span className="text-xs text-slate-400">{fileName}</span>}
                    </div>

                    <div className="flex items-center gap-3">
                      <button
                        onClick={runModify}
                        disabled={modifying || !eaSource.trim()}
                        className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700 disabled:cursor-not-allowed disabled:opacity-50"
                      >
                        {modifying ? "Wiring the logger…" : "Wire the logger into my EA"}
                      </button>
                      {modifying && (
                        <span className="text-xs text-slate-400">Calling sefaAI, this can take ~30s…</span>
                      )}
                    </div>

                    <p className="text-xs text-slate-400">
                      Your EA source is sent to sefaAI for this step &mdash; don&apos;t paste code you must
                      keep private.
                    </p>

                    {modError && (
                      <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-700">
                        <strong>Couldn&apos;t wire the logger:</strong> {modError}
                      </div>
                    )}

                    {modResult && (
                      <div className="space-y-3 rounded-lg border border-slate-200 bg-slate-50 p-4">
                        {modResult.summary && (
                          <p className="text-xs text-slate-600">
                            <strong>What changed:</strong> {modResult.summary}
                          </p>
                        )}
                        {modResult.warnings && modResult.warnings.length > 0 && (
                          <ul className="list-disc space-y-1 pl-5 text-xs text-amber-700">
                            {modResult.warnings.map((w, i) => (
                              <li key={i}>{w}</li>
                            ))}
                          </ul>
                        )}
                        <pre className="max-h-96 overflow-auto rounded-lg bg-slate-900 p-4 text-xs leading-relaxed text-slate-100">
                          {modResult.code}
                        </pre>
                        <div className="flex items-center gap-2">
                          <button
                            onClick={copyResult}
                            className="rounded-lg border border-slate-300 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-white"
                          >
                            {copiedResult ? "Copied ✓" : "Copy code"}
                          </button>
                          <button
                            onClick={downloadCode}
                            className="rounded-lg border border-slate-300 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-white"
                          >
                            Download .mq5
                          </button>
                        </div>
                      </div>
                    )}
                  </>
                )}

                <details className="text-xs text-slate-400">
                  <summary className="cursor-pointer">Prefer to wire it by hand? Show the code.</summary>
                  <pre className="mt-2 overflow-x-auto rounded-lg bg-slate-900 p-4 text-xs leading-relaxed text-slate-100">
                    {LOGGER_CODE}
                  </pre>
                  <button
                    onClick={copyCode}
                    className="mt-2 rounded-lg border border-slate-300 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-white"
                  >
                    {copied ? "Copied ✓" : "Copy code"}
                  </button>
                </details>
              </div>
            )}

            {step === 2 && (
              <div className="space-y-3 text-sm text-slate-700">
                <ol className="list-decimal space-y-2 pl-5">
                  <li>
                    Open the Strategy Tester (Ctrl+R) and select your <strong>symbol</strong> and{" "}
                    <strong>timeframe</strong>.
                  </li>
                  <li>
                    Run <strong>one</strong> backtest with optimisation turned off.
                  </li>
                  <li>
                    The logger records every entry&apos;s features, then pairs each closed trade with
                    its outcome and <code>exit_time</code>.
                  </li>
                </ol>
                <p className="text-xs text-slate-500">
                  You need enough closed trades &mdash; SefaStack requires at least ~200 for a model it
                  will report on.
                </p>
              </div>
            )}

            {step === 3 && (
              <div className="space-y-3 text-sm text-slate-700">
                <ol className="list-decimal space-y-1 pl-5">
                  <li>
                    Open <strong>File &rarr; Open Data Folder</strong>, then{" "}
                    <strong>Common &rarr; Files</strong>.
                  </li>
                  <li>
                    Your CSV is named whatever you passed to <code>TL_Export</code> (e.g.{" "}
                    <code>trades_myea_v4.csv</code>).
                  </li>
                  <li>
                    Open it and confirm the header includes <code>exit_time</code> and{" "}
                    <code>feature_version</code> (v4).
                  </li>
                </ol>
              </div>
            )}

            {step === 4 && (
              <div className="space-y-3 text-sm text-slate-700">
                <p>
                  Upload that CSV to a SefaStack project &mdash; it will validate it and start
                  training your filter.
                </p>
                <Link
                  href="/projects"
                  className="inline-block rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700"
                >
                  Go to Projects
                </Link>
              </div>
            )}
          </div>

          <div className="mt-6 flex items-center justify-between border-t border-slate-100 pt-4">
            <button
              onClick={() => advance("skipped")}
              className="rounded-lg px-3 py-2 text-sm text-slate-500 hover:bg-slate-50 hover:text-slate-700"
            >
              Skip this step
            </button>
            <button
              onClick={() => advance("done")}
              className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700"
            >
              {step === STEPS.length - 1 ? "Finish" : "Mark done & continue"}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import { getToken } from "@/lib/auth";

interface DownloadResponse {
  urls: Record<string, string>;
  expires_in: number;
  verdict: string;
}

const WIRING_CODE = `// 1) Include the filter at the top of your EA:
#include <TradeFilter.mqh>

// 2) Initialise it in OnInit():
int OnInit()
  {
   ...
   if(!TF_Init(_Symbol, _Period)) return INIT_FAILED;  // blocks entries on failure
   return INIT_SUCCEEDED;
  }

// 3) Gate each new entry with TF_Allow(direction). Replace the placeholder
//    names with YOUR EA's own signal and open functions:
void OnNewBar()
  {
   ...
   if(YOUR_LONG_SIGNAL  && TF_Allow(1))  YOUR_OPEN_LONG();
   if(YOUR_SHORT_SIGNAL && TF_Allow(-1)) YOUR_OPEN_SHORT();
   ...
  }

// 4) Release it in OnDeinit():
void OnDeinit(const int reason) { TF_Deinit(); }`;

const STEPS = [
  "Download the files",
  "Install the ONNX model",
  "Install the include files",
  "Wire the filter into your EA",
  "Verify in MetaTrader 5",
];

export default function DownloadPage({
  params,
  searchParams,
}: {
  params: { id: string };
  searchParams: { from?: string };
}) {
  const token = getToken();
  const [dl, setDl] = useState<DownloadResponse | null>(null);
  const [error, setError] = useState("");
  const [step, setStep] = useState(0);
  const [marks, setMarks] = useState<Record<number, "done" | "skipped">>({});
  const [finished, setFinished] = useState(false);

  useEffect(() => {
    if (!token) return;
    api<DownloadResponse>("/api/runs/" + params.id + "/download", { token })
      .then(setDl)
      .catch((e) => setError((e as Error).message));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (error) return <p className="text-red-600">{error}</p>;
  if (!dl) return <p className="text-slate-500">Preparing download&hellip;</p>;

  const warn = dl.verdict === "no_edge" || dl.verdict === "inconclusive";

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

  return (
    <div className="max-w-3xl space-y-6">
      <Link
        href={searchParams.from ? "/projects/" + searchParams.from : "/projects"}
        className="text-sm text-brand-600 hover:underline"
      >
        &larr; Back
      </Link>

      {warn && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">
          <strong>Demo only.</strong> This model&apos;s verdict is {dl.verdict.replace("_", " ")}. It has
          not shown a reliable edge, so treat it as a demo/testing artifact, not a filter to trade live.
        </div>
      )}

      {finished ? (
        <div className="rounded-lg border border-green-200 bg-green-50 p-8 text-center">
          <div className="text-lg font-semibold text-green-800">You&apos;re all set.</div>
          <p className="mt-2 text-sm text-green-700">
            The filter is installed and wired up. Run a backtest and compare a few sampled trades
            against Python to confirm parity.
          </p>
          <Link
            href={searchParams.from ? "/projects/" + searchParams.from : "/projects"}
            className="mt-4 inline-block rounded-lg bg-brand-600 px-4 py-2 text-sm text-white hover:bg-brand-700"
          >
            Back to project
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
              <div>
                <p className="text-sm text-slate-600">
                  Download the three artifacts. You&apos;ll also need <code>TradeFilter.mqh</code> and{" "}
                  <code>TradeLogger.mqh</code> (v4) from the repo&apos;s <code>mql5/</code> folder.
                </p>
                <ul className="mt-3 space-y-2">
                  {Object.entries(dl.urls).map(([k, url]) => (
                    <li key={k}>
                      <a
                        href={url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-2 rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium text-brand-600 hover:bg-slate-50"
                      >
                        Download {k}
                      </a>
                    </li>
                  ))}
                </ul>
                <p className="mt-3 text-xs text-slate-400">
                  Links expire in {Math.round(dl.expires_in / 60)} minutes.
                </p>
              </div>
            )}

            {step === 1 && (
              <div className="space-y-3 text-sm text-slate-700">
                <p>
                  Copy <code>model.onnx</code> into the terminal&apos;s <strong>Common &rarr; Files</strong>{" "}
                  folder so it works both live and in the Strategy Tester.
                </p>
                <ol className="list-decimal space-y-1 pl-5">
                  <li>In MT5, open <strong>File &rarr; Open Data Folder</strong>.</li>
                  <li>
                    Go up to the <strong>Common</strong> folder, then into <strong>Files</strong>.
                  </li>
                  <li>
                    Paste <code>model.onnx</code> there.
                  </li>
                </ol>
              </div>
            )}

            {step === 2 && (
              <div className="space-y-3 text-sm text-slate-700">
                <p>
                  Copy these into <strong>MQL5 &rarr; Include</strong>:
                </p>
                <ul className="list-disc space-y-1 pl-5">
                  <li>
                    <code>TradeFilter.mqh</code> (from the repo&apos;s <code>mql5/</code> folder)
                  </li>
                  <li>
                    <code>TradeLogger.mqh</code> (from the repo&apos;s <code>mql5/</code> folder)
                  </li>
                  <li>
                    <code>TradeFilterConfig.mqh</code> (the downloaded one &mdash; generated per model)
                  </li>
                </ul>
                <p className="text-xs text-slate-500">
                  The filter reuses the logger&apos;s feature function, so both must be present.
                </p>
              </div>
            )}

            {step === 3 && (
              <div className="space-y-3 text-sm text-slate-700">
                <p>Wire the filter into your EA so it gates new entries only (never exits or stops):</p>
                <pre className="overflow-x-auto rounded-lg bg-slate-900 p-4 text-xs leading-relaxed text-slate-100">
                  {WIRING_CODE}
                </pre>
              </div>
            )}

            {step === 4 && (
              <div className="space-y-3 text-sm text-slate-700">
                <ol className="list-decimal space-y-2 pl-5">
                  <li>
                    Open each <code>.mqh</code> in MetaEditor and press F7 &mdash; all must compile with
                    zero errors and zero warnings.
                  </li>
                  <li>
                    Run a backtest with the filter enabled and compare a few sampled trades&apos;
                    features and scores against Python (onnxruntime) &mdash; expect &lt; 1e-4.
                  </li>
                  <li>
                    If scores match, the filter is ready. If not, check the symbol, timeframe and
                    feature version in <code>TradeFilterConfig.mqh</code>.
                  </li>
                </ol>
                <p className="text-xs text-slate-500">
                  SefaStack could not run MetaTrader 5, so these two checks are manual.
                </p>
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

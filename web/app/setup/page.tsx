export default function SetupPage() {
  return (
    <div className="prose max-w-3xl">
      <h1 className="text-2xl font-semibold">Setup guide</h1>
      <ol className="mt-4 list-decimal space-y-3 pl-6 text-slate-700">
        <li>
          Download <strong>TradeLogger.mqh</strong> (v4) and add it to your EA&apos;s
          includes. Call <code>TL_Init</code> in <code>OnInit</code>,{" "}
          <code>TL_LogEntry</code> after each entry fill, and <code>TL_Export</code>{" "}
          in <code>OnTester</code>.
        </li>
        <li>Run a single (non-optimisation) backtest in MetaTrader 5.</li>
        <li>
          Find the CSV in the terminal&apos;s Common &rarr; Files folder and upload it to a
          project here.
        </li>
        <li>Toggle feature groups, lock a setup, then download the ONNX model.</li>
        <li>
          Copy <strong>TradeFilter.mqh</strong>, <strong>TradeFilterConfig.mqh</strong> and{" "}
          <strong>model.onnx</strong> into MT5 as described in the integration guide on the
          download screen.
        </li>
      </ol>
      <div className="mt-6 rounded-lg bg-amber-50 p-4 text-sm text-amber-800">
        V1 accepts the v4 CSV only (with an <code>exit_time</code> column). The filter only
        gates new entries; it never blocks exits or stops.
      </div>
    </div>
  );
}

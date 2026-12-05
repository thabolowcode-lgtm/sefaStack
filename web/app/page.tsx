import Link from "next/link";

export default function Home() {
  return (
    <div className="mx-auto max-w-2xl py-16 text-center">
      <h1 className="text-4xl font-bold text-brand-700">SefaStack</h1>
      <p className="mt-4 text-lg text-slate-600">
        Train a win/loss filter for your MetaTrader 5 Expert Advisor from its own
        backtest, then export an ONNX model that runs locally inside MT5.
      </p>
      <p className="mt-2 text-sm text-slate-500">
        SefaStack only decides whether to take or skip each signal. Your EA keeps
        deciding direction, entry, stop and exit.
      </p>
      <div className="mt-8 flex justify-center gap-4">
        <Link
          href="/login"
          className="rounded-lg bg-brand-600 px-6 py-3 text-white hover:bg-brand-700"
        >
          Sign in
        </Link>
        <Link
          href="/setup"
          className="rounded-lg border border-slate-300 px-6 py-3 hover:bg-white"
        >
          See the setup
        </Link>
      </div>
      <p className="mt-10 text-xs text-slate-400">
        A research tool, not financial advice. Nothing here promises or implies profit.
      </p>
    </div>
  );
}

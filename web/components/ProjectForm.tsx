"use client";

import { useState } from "react";
import { SYMBOLS, TIMEFRAMES } from "@/lib/trading";

export interface ProjectFormValues {
  name: string;
  description: string;
  symbol: string;
  timeframe: string;
}

export default function ProjectForm({
  initial,
  submitLabel,
  busy,
  onSubmit,
}: {
  initial?: ProjectFormValues;
  submitLabel: string;
  busy?: boolean;
  onSubmit: (values: ProjectFormValues) => void;
}) {
  const [name, setName] = useState(initial?.name ?? "");
  const [description, setDescription] = useState(initial?.description ?? "");
  const [symbol, setSymbol] = useState(initial?.symbol ?? SYMBOLS[0]);
  const [timeframe, setTimeframe] = useState(initial?.timeframe ?? "H1");

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        onSubmit({ name, description, symbol, timeframe });
      }}
      className="space-y-4"
    >
      <div>
        <label className="block text-sm font-medium text-slate-700">Name</label>
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2"
          required
          autoFocus
        />
      </div>
      <div>
        <label className="block text-sm font-medium text-slate-700">
          Description <span className="font-normal text-slate-400">(optional)</span>
        </label>
        <textarea
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          rows={3}
          className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2"
          placeholder="What is this project about?"
        />
      </div>
      <div>
        <label className="block text-sm font-medium text-slate-700">Symbol</label>
        <select
          value={symbol}
          onChange={(e) => setSymbol(e.target.value)}
          className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2"
        >
          {SYMBOLS.map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>
      </div>
      <div>
        <label className="block text-sm font-medium text-slate-700">Timeframe</label>
        <select
          value={timeframe}
          onChange={(e) => setTimeframe(e.target.value)}
          className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2"
        >
          {TIMEFRAMES.map((t) => (
            <option key={t} value={t}>
              {t}
            </option>
          ))}
        </select>
      </div>
      <button
        type="submit"
        disabled={busy}
        className="w-full rounded-lg bg-brand-600 px-4 py-2 text-white hover:bg-brand-700 disabled:opacity-50"
      >
        {busy ? "Saving..." : submitLabel}
      </button>
    </form>
  );
}

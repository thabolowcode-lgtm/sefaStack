"use client";

import Modal from "./Modal";
import StatusBadge from "./StatusBadge";
import type { Run } from "@/lib/types";

export default function RunLogModal({ run, onClose }: { run: Run | null; onClose: () => void }) {
  if (!run) return null;

  return (
    <Modal open={true} onClose={onClose} title="Run log">
      <dl className="space-y-2 text-sm">
        <div className="flex items-center justify-between gap-4">
          <dt className="shrink-0 text-slate-500">Status</dt>
          <dd className="flex items-center gap-2">
            <StatusBadge status={run.status} />
            {run.verdict && (
              <span className="capitalize">{run.verdict.replace("_", " ")}</span>
            )}
          </dd>
        </div>
        <div className="flex justify-between gap-4">
          <dt className="text-slate-500">Seed</dt>
          <dd>{run.seed}</dd>
        </div>
        <div>
          <dt className="text-slate-500">Groups</dt>
          <dd className="mt-0.5">{run.groups.length ? run.groups.join(", ") : "—"}</dd>
        </div>
        {run.threshold != null && (
          <div className="flex justify-between gap-4">
            <dt className="text-slate-500">Threshold</dt>
            <dd>{run.threshold.toFixed(4)}</dd>
          </div>
        )}
        {run.expectancy != null && (
          <div className="flex justify-between gap-4">
            <dt className="text-slate-500">Expectancy</dt>
            <dd>{run.expectancy.toFixed(2)}</dd>
          </div>
        )}
        {run.net_profit != null && (
          <div className="flex justify-between gap-4">
            <dt className="text-slate-500">Net profit</dt>
            <dd>{run.net_profit.toFixed(2)}</dd>
          </div>
        )}
        {run.n_kept != null && (
          <div className="flex justify-between gap-4">
            <dt className="text-slate-500">Trades kept</dt>
            <dd>{run.n_kept}</dd>
          </div>
        )}
        <div className="flex justify-between gap-4">
          <dt className="text-slate-500">Created</dt>
          <dd>{new Date(run.created_at).toLocaleString()}</dd>
        </div>
      </dl>

      {run.error && (
        <div className="mt-4">
          <div className="text-sm font-semibold text-red-600">Error</div>
          <pre className="mt-1 max-h-64 overflow-auto whitespace-pre-wrap rounded-lg bg-slate-900 p-3 text-xs leading-relaxed text-red-200">
            {run.error}
          </pre>
        </div>
      )}
    </Modal>
  );
}

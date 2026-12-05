"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { useToken } from "@/lib/useToken";
import { useRunWatcher } from "@/lib/runWatcher";
import StatusBadge from "@/components/StatusBadge";
import Modal from "@/components/Modal";
import ProjectForm, { type ProjectFormValues } from "@/components/ProjectForm";
import RunLogModal from "@/components/RunLogModal";
import UploadCsvModal from "@/components/UploadCsvModal";
import type { Project, Run } from "@/lib/types";

interface Dataset {
  id: string;
  filename: string;
  description: string | null;
  status: string;
  symbol: string | null;
  n_trades: number | null;
  created_at: string;
}

export default function ProjectDetailPage({ params }: { params: { id: string } }) {
  const router = useRouter();
  const token = useToken();
  const { watchRun } = useRunWatcher();
  const [project, setProject] = useState<Project | null>(null);
  const [runs, setRuns] = useState<Run[]>([]);
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [loadError, setLoadError] = useState("");
  const [error, setError] = useState("");
  const [editing, setEditing] = useState(false);
  const [confirmingDelete, setConfirmingDelete] = useState(false);
  const [busy, setBusy] = useState(false);
  const [logRun, setLogRun] = useState<Run | null>(null);
  const [uploading, setUploading] = useState(false);

  const load = useCallback(async () => {
    if (!token) return;
    try {
      const [p, r, d] = await Promise.all([
        api<Project>("/api/projects/" + params.id, { token }),
        api<Run[]>("/api/projects/" + params.id + "/runs", { token }),
        api<Dataset[]>("/api/projects/" + params.id + "/datasets", { token }),
      ]);
      setProject(p);
      setRuns(r);
      setDatasets(d);
      for (const run of r) {
        if (run.status === "queued" || run.status === "training") watchRun(run.id);
      }
    } catch (e) {
      setLoadError((e as Error).message);
    }
  }, [token, params.id]);

  useEffect(() => {
    if (token) load();
    const t = setInterval(() => {
      if (runs.some((r) => r.status === "queued" || r.status === "training")) load();
    }, 4000);
    return () => clearInterval(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token, load]);

  async function updateProject(values: ProjectFormValues) {
    if (!token) return;
    setBusy(true);
    setError("");
    try {
      const p = await api<Project>("/api/projects/" + params.id, {
        method: "PATCH",
        token,
        body: JSON.stringify(values),
      });
      setProject(p);
      setEditing(false);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function deleteProject() {
    if (!token || !project) return;
    setBusy(true);
    setError("");
    try {
      await api("/api/projects/" + project.id, { method: "DELETE", token });
      router.push("/projects");
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }

  if (token === undefined) return <p className="py-16 text-center">Loading&hellip;</p>;
  if (token === null)
    return (
      <p className="py-16 text-center">
        Please <Link href="/login" className="text-brand-600">sign in</Link> to continue.
      </p>
    );
  if (loadError) return <p className="text-red-600">{loadError}</p>;
  if (!project) return <p className="py-16 text-center">Loading&hellip;</p>;

  const sortedRuns = [...runs].sort((a, b) => (b.created_at < a.created_at ? -1 : 1));

  return (
    <div className="space-y-8">
      <div>
        <Link href="/projects" className="text-sm text-brand-600 hover:underline">
          &larr; Projects
        </Link>
        <div className="mt-3 flex flex-wrap items-start justify-between gap-4">
          <div>
            <h1 className="text-2xl font-semibold">{project.name}</h1>
            {project.description && (
              <p className="mt-1 max-w-xl text-sm text-slate-600">{project.description}</p>
            )}
            <p className="text-sm text-slate-500">
              {project.symbol} &middot; {project.timeframe}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button
              onClick={() => {
                setError("");
                setEditing(true);
              }}
              className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium hover:bg-slate-50"
            >
              Edit
            </button>
            <button
              onClick={() => setUploading(true)}
              className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700"
            >
              Upload logger CSV
            </button>
            <Link
              href={"/projects/" + project.id + "/experiments"}
              className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium hover:bg-slate-50"
            >
              Run another test
            </Link>
            <button
              onClick={() => setConfirmingDelete(true)}
              className="rounded-lg px-3 py-2 text-sm text-red-600 hover:bg-red-50"
            >
              Delete
            </button>
          </div>
        </div>
      </div>

      <section>
        <h2 className="text-lg font-medium">Past runs</h2>
        {sortedRuns.length === 0 ? (
          <p className="mt-2 rounded-lg border border-dashed border-slate-300 p-6 text-center text-sm text-slate-500">
            No runs yet. Upload a logger CSV to train your first filter.
          </p>
        ) : (
          <ul className="mt-3 space-y-2">
            {sortedRuns.map((r) => (
              <li key={r.id} className="rounded-lg border border-slate-200 bg-white p-4">
                <div className="flex items-center justify-between gap-4">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <StatusBadge status={r.status} />
                      {r.verdict && (
                        <span className="text-sm font-medium capitalize">
                          {r.verdict.replace("_", " ")}
                        </span>
                      )}
                      <span className="text-xs text-slate-400">seed {r.seed}</span>
                    </div>
                    <div className="mt-1 text-sm text-slate-600">
                      {r.expectancy != null ? "expectancy " + r.expectancy.toFixed(2) : ""}
                      {r.net_profit != null ? " &middot; net " + r.net_profit.toFixed(2) : ""}
                      {r.n_kept != null ? " &middot; " + r.n_kept + " trades kept" : ""}
                    </div>
                    <div className="text-xs text-slate-400">
                      {new Date(r.created_at).toLocaleString()}
                    </div>
                  </div>
                  <div className="flex shrink-0 gap-2">
                    <button
                      onClick={() => setLogRun(r)}
                      className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm hover:bg-slate-50"
                    >
                      Log
                    </button>
                    {r.status === "ready" && (
                      <Link
                        href={"/runs/" + r.id + "/report?from=" + project.id}
                        className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm hover:bg-slate-50"
                      >
                        Report
                      </Link>
                    )}
                    {r.status === "ready" && (
                      <Link
                        href={"/runs/" + r.id + "/download?from=" + project.id}
                        className="rounded-lg bg-brand-600 px-3 py-1.5 text-sm text-white hover:bg-brand-700"
                      >
                        Download
                      </Link>
                    )}
                  </div>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      {datasets.length > 0 && (
        <section>
          <h2 className="text-lg font-medium">Uploads</h2>
          <ul className="mt-3 space-y-2">
            {datasets.map((d) => (
              <li key={d.id} className="rounded-lg border border-slate-200 bg-white px-4 py-3 text-sm">
                <div className="flex items-center justify-between gap-4">
                  <div>
                    <div>
                      <span className="font-medium">{d.filename}</span>
                      <span className="ml-2 text-slate-500">
                        {d.n_trades != null ? d.n_trades + " trades" : ""}
                      </span>
                    </div>
                    {d.description && (
                      <div className="mt-1 text-xs text-slate-500">{d.description}</div>
                    )}
                  </div>
                  <div className="flex items-center gap-3">
                    <StatusBadge status={d.status} />
                    {d.status === "ready" && (
                      <Link
                        href={"/projects/" + project.id + "/experiments?dataset=" + d.id}
                        className="rounded-lg border border-brand-600 px-3 py-1.5 text-sm font-medium text-brand-600 hover:bg-brand-50"
                      >
                        Run test
                      </Link>
                    )}
                    <span className="text-xs text-slate-400">{new Date(d.created_at).toLocaleString()}</span>
                  </div>
                </div>
              </li>
            ))}
          </ul>
        </section>
      )}

      <Modal open={editing} onClose={() => setEditing(false)} title="Edit project">
        <ProjectForm
          initial={{ name: project.name, description: project.description ?? "", symbol: project.symbol, timeframe: project.timeframe }}
          submitLabel="Save changes"
          busy={busy}
          onSubmit={updateProject}
        />
        {error && <p className="mt-3 text-sm text-red-600">{error}</p>}
      </Modal>

      <Modal open={confirmingDelete} onClose={() => setConfirmingDelete(false)} title="Delete project?">
        <p className="text-sm text-slate-600">
          This permanently deletes &ldquo;{project.name}&rdquo; and all of its datasets, runs and
          models. This cannot be undone.
        </p>
        <div className="mt-4 flex justify-end gap-2">
          <button
            onClick={() => setConfirmingDelete(false)}
            className="rounded-lg border border-slate-300 px-4 py-2 text-sm hover:bg-slate-50"
          >
            Cancel
          </button>
          <button
            onClick={deleteProject}
            disabled={busy}
            className="rounded-lg bg-red-600 px-4 py-2 text-sm text-white hover:bg-red-700 disabled:opacity-50"
          >
            {busy ? "Deleting..." : "Delete project"}
          </button>
        </div>
      </Modal>

      <RunLogModal run={logRun} onClose={() => setLogRun(null)} />

      <UploadCsvModal
        open={uploading}
        onClose={() => setUploading(false)}
        projectId={project.id}
        onUploaded={load}
      />
    </div>
  );
}

"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { useToken } from "@/lib/useToken";
import Modal from "@/components/Modal";
import ProjectForm, { type ProjectFormValues } from "@/components/ProjectForm";
import type { Project } from "@/lib/types";

export default function ProjectsPage() {
  const router = useRouter();
  const token = useToken();
  const [projects, setProjects] = useState<Project[]>([]);
  const [creating, setCreating] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    if (!token) return;
    try {
      setProjects(await api<Project[]>("/api/projects", { token }));
    } catch (e) {
      setError((e as Error).message);
    }
  }, [token]);

  useEffect(() => {
    if (token) load();
  }, [token, load]);

  async function createProject(values: ProjectFormValues) {
    if (!token) return;
    setBusy(true);
    setError("");
    try {
      const p = await api<Project>("/api/projects", {
        method: "POST",
        token,
        body: JSON.stringify(values),
      });
      setCreating(false);
      router.push("/projects/" + p.id);
    } catch (e) {
      setError((e as Error).message);
    } finally {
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

  return (
    <div>
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">Projects</h1>
        <button
          onClick={() => {
            setError("");
            setCreating(true);
          }}
          className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700"
        >
          New project
        </button>
      </div>

      {error && !creating && <p className="mt-3 text-sm text-red-600">{error}</p>}

      <ul className="mt-6 space-y-3">
        {projects.map((p) => (
          <li key={p.id}>
            <Link
              href={"/projects/" + p.id}
              className="flex items-center justify-between rounded-lg border border-slate-200 bg-white p-4 transition hover:border-brand-300 hover:shadow-sm"
            >
              <div>
                <div className="font-medium text-slate-900">{p.name}</div>
                <div className="text-sm text-slate-500">
                  {p.symbol} &middot; {p.timeframe}
                </div>
              </div>
              <span className="text-slate-400">&rarr;</span>
            </Link>
          </li>
        ))}
        {projects.length === 0 && (
          <li className="rounded-lg border border-dashed border-slate-300 p-8 text-center text-sm text-slate-500">
            No projects yet. Click &ldquo;New project&rdquo; to create one.
          </li>
        )}
      </ul>

      <Modal open={creating} onClose={() => setCreating(false)} title="New project">
        <ProjectForm submitLabel="Create project" busy={busy} onSubmit={createProject} />
        {error && <p className="mt-3 text-sm text-red-600">{error}</p>}
      </Modal>
    </div>
  );
}

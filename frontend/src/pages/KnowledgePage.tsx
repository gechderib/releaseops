import { useEffect, useState } from "react";
import { knowledge } from "../api/endpoints";
import type { KnowledgeSource } from "../api/types";
import StatusPill from "../components/common/StatusPill";
import EmptyState from "../components/common/EmptyState";
import { RoleGate } from "../auth/RequireRole";
import { ApiError } from "../api/client";

export default function KnowledgePage() {
  const [items, setItems] = useState<KnowledgeSource[]>([]);
  const [loading, setLoading] = useState(true);
  const [title, setTitle] = useState("");
  const [sourceType, setSourceType] = useState("runbook");
  const [rawText, setRawText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  function load() {
    setLoading(true);
    knowledge.list().then(setItems).finally(() => setLoading(false));
  }

  useEffect(load, []);

  async function submit() {
    setError(null);
    setSubmitting(true);
    try {
      await knowledge.create({ source_type: sourceType, title, raw_text: rawText });
      setTitle("");
      setRawText("");
      load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to add source");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-semibold">Knowledge base</h1>

      <RoleGate roles={["administrator"]}>
        <div className="space-y-3 rounded-lg border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <h2 className="text-sm font-semibold">Add a runbook or resolved incident</h2>
          <div className="flex gap-3">
            <input
              placeholder="Title"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="flex-1 rounded-md border border-slate-300 px-2 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
            <select
              value={sourceType}
              onChange={(e) => setSourceType(e.target.value)}
              className="rounded-md border border-slate-300 px-2 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-800"
            >
              <option value="runbook">Runbook</option>
              <option value="resolved_incident">Resolved incident</option>
              <option value="documentation">Documentation</option>
            </select>
          </div>
          <textarea
            placeholder="Paste the full text here..."
            value={rawText}
            onChange={(e) => setRawText(e.target.value)}
            rows={5}
            className="w-full rounded-md border border-slate-300 p-2 text-sm dark:border-slate-700 dark:bg-slate-800"
          />
          {error && <p className="text-sm text-red-600 dark:text-red-400">{error}</p>}
          <button
            onClick={submit}
            disabled={!title || !rawText || submitting}
            className="rounded-md bg-slate-900 px-4 py-1.5 text-sm font-medium text-white hover:bg-slate-700 disabled:opacity-50 dark:bg-slate-100 dark:text-slate-900"
          >
            {submitting ? "Ingesting..." : "Add source"}
          </button>
        </div>
      </RoleGate>

      {loading ? (
        <p className="text-sm text-slate-500">Loading...</p>
      ) : items.length === 0 ? (
        <EmptyState title="No knowledge sources yet" />
      ) : (
        <ul className="divide-y divide-slate-200 rounded-lg border border-slate-200 bg-white dark:divide-slate-800 dark:border-slate-800 dark:bg-slate-900">
          {items.map((source) => (
            <li key={source.id} className="flex items-center justify-between px-4 py-3 text-sm">
              <div>
                <p className="font-medium">{source.title}</p>
                <p className="text-xs text-slate-500">{source.source_type.replace(/_/g, " ")}</p>
              </div>
              <StatusPill status={source.ingestion_status} />
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { actions } from "../api/endpoints";
import type { ProposedAction } from "../api/types";
import StatusPill from "../components/common/StatusPill";
import EmptyState from "../components/common/EmptyState";
import { RoleGate } from "../auth/RequireRole";
import { ApiError } from "../api/client";

export default function ApprovalsPage() {
  const [items, setItems] = useState<ProposedAction[]>([]);
  const [loading, setLoading] = useState(true);
  const [comments, setComments] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);

  function load() {
    setLoading(true);
    actions
      .list({ status: "proposed" })
      .then((res) => setItems(res))
      .finally(() => setLoading(false));
  }

  useEffect(load, []);

  async function decide(id: string, decision: "approve" | "reject") {
    setError(null);
    try {
      if (decision === "approve") await actions.approve(id, comments[id]);
      else await actions.reject(id, comments[id]);
      load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to record decision");
    }
  }

  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold">Pending approvals</h1>
      {error && <p className="text-sm text-red-600 dark:text-red-400">{error}</p>}

      {loading ? (
        <p className="text-sm text-slate-500">Loading...</p>
      ) : items.length === 0 ? (
        <EmptyState title="No actions awaiting approval" />
      ) : (
        <ul className="space-y-3">
          {items.map((action) => (
            <li
              key={action.id}
              className="rounded-lg border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900"
            >
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span className="font-medium">{action.action_type.replace(/_/g, " ")}</span>
                  <StatusPill status={action.risk_level} />
                </div>
                <Link to={`/incidents/${action.incident_id}`} className="text-xs text-blue-600 hover:underline dark:text-blue-400">
                  View incident
                </Link>
              </div>
              {action.rationale && <p className="mt-1 text-xs text-slate-500">{action.rationale}</p>}
              <pre className="mt-2 overflow-x-auto rounded bg-slate-50 p-2 text-xs dark:bg-slate-800">
                {JSON.stringify(action.parameters_json, null, 2)}
              </pre>

              <RoleGate roles={["devops_sre", "eng_lead", "administrator"]}>
                <div className="mt-3 flex items-center gap-2">
                  <input
                    placeholder="Comment (optional)"
                    value={comments[action.id] ?? ""}
                    onChange={(e) => setComments((c) => ({ ...c, [action.id]: e.target.value }))}
                    className="flex-1 rounded-md border border-slate-300 px-2 py-1 text-sm dark:border-slate-700 dark:bg-slate-800"
                  />
                  <button
                    onClick={() => decide(action.id, "approve")}
                    className="rounded-md bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-500"
                  >
                    Approve
                  </button>
                  <button
                    onClick={() => decide(action.id, "reject")}
                    className="rounded-md bg-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-300 dark:bg-slate-700 dark:text-slate-200"
                  >
                    Reject
                  </button>
                </div>
              </RoleGate>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { incidents } from "../api/endpoints";
import type { Incident } from "../api/types";
import DataTable, { type Column } from "../components/common/DataTable";
import StatusPill from "../components/common/StatusPill";
import EmptyState from "../components/common/EmptyState";

const STATUS_OPTIONS = ["", "open", "investigating", "awaiting_approval", "resolved", "closed"];

export default function IncidentListPage() {
  const navigate = useNavigate();
  const [items, setItems] = useState<Incident[]>([]);
  const [status, setStatus] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    incidents
      .list({ status: status || undefined, page_size: 50 })
      .then((res) => setItems(res.items))
      .finally(() => setLoading(false));
  }, [status]);

  const columns: Column<Incident>[] = [
    { header: "Title", render: (i) => i.title },
    { header: "Status", render: (i) => <StatusPill status={i.status} /> },
    { header: "Severity", render: (i) => <StatusPill status={i.severity} /> },
    { header: "Run", render: (i) => i.external_run_id },
    { header: "First seen", render: (i) => new Date(i.first_seen_at).toLocaleString() },
  ];

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-semibold">Incidents</h1>
        <select
          value={status}
          onChange={(e) => setStatus(e.target.value)}
          className="rounded-md border border-slate-300 px-2 py-1 text-sm dark:border-slate-700 dark:bg-slate-800"
        >
          {STATUS_OPTIONS.map((s) => (
            <option key={s} value={s}>
              {s ? s.replace(/_/g, " ") : "All statuses"}
            </option>
          ))}
        </select>
      </div>

      {loading ? (
        <p className="text-sm text-slate-500">Loading...</p>
      ) : items.length === 0 ? (
        <EmptyState title="No incidents found" />
      ) : (
        <DataTable columns={columns} rows={items} onRowClick={(i) => navigate(`/incidents/${i.id}`)} />
      )}
    </div>
  );
}

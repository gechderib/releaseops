import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { analytics, incidents } from "../api/endpoints";
import type { Incident, ReliabilityAnalytics } from "../api/types";
import StatTile from "../components/charts/StatTile";
import BarRow from "../components/charts/BarRow";
import StatusPill from "../components/common/StatusPill";
import EmptyState from "../components/common/EmptyState";

export default function DashboardPage() {
  const [data, setData] = useState<ReliabilityAnalytics | null>(null);
  const [recent, setRecent] = useState<Incident[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([analytics.reliability(30), incidents.list({ page_size: 5 })])
      .then(([metrics, list]) => {
        setData(metrics);
        setRecent(list.items);
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <p className="text-sm text-slate-500">Loading...</p>;
  if (!data) return <EmptyState title="Couldn't load analytics" />;

  const maxCategoryCount = Math.max(1, ...data.failure_categories.map((c) => c.count));

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-semibold">Overview</h1>

      <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        <StatTile label="Open incidents" value={data.open_incident_count} />
        <StatTile label="Incidents (30d)" value={data.incident_count} />
        <StatTile
          label="MTTA"
          value={data.mtta_minutes !== null ? `${Math.round(data.mtta_minutes)}m` : "--"}
          hint={data.mtta_minutes === null ? "No acknowledged incidents yet" : undefined}
        />
        <StatTile
          label="MTTR"
          value={data.mttr_minutes !== null ? `${Math.round(data.mttr_minutes)}m` : "--"}
          hint={data.mttr_minutes === null ? "No resolved incidents yet" : undefined}
        />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-lg border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <h2 className="mb-3 text-sm font-semibold">Recurring failure categories</h2>
          {data.failure_categories.length === 0 ? (
            <EmptyState title="No investigated incidents yet" />
          ) : (
            <div className="space-y-2">
              {data.failure_categories.map((c) => (
                <BarRow key={c.category} label={c.category} count={c.count} max={maxCategoryCount} />
              ))}
            </div>
          )}
        </div>

        <div className="rounded-lg border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <h2 className="mb-3 text-sm font-semibold">Recent incidents</h2>
          {recent.length === 0 ? (
            <EmptyState title="No incidents yet" description="Trigger a failing workflow to see one here." />
          ) : (
            <ul className="divide-y divide-slate-200 dark:divide-slate-800">
              {recent.map((incident) => (
                <li key={incident.id} className="flex items-center justify-between gap-2 py-2 text-sm">
                  <Link to={`/incidents/${incident.id}`} className="truncate hover:underline">
                    {incident.title}
                  </Link>
                  <StatusPill status={incident.status} />
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}

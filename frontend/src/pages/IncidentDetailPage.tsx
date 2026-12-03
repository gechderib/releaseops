import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { incidents } from "../api/endpoints";
import type { IncidentDetail, IncidentTimeline } from "../api/types";
import StatusPill from "../components/common/StatusPill";
import ConfidenceBar from "../components/common/ConfidenceBar";
import EmptyState from "../components/common/EmptyState";

export default function IncidentDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [incident, setIncident] = useState<IncidentDetail | null>(null);
  const [timeline, setTimeline] = useState<IncidentTimeline | null>(null);
  const [loading, setLoading] = useState(true);
  const [feedbackSent, setFeedbackSent] = useState(false);
  const [rootCause, setRootCause] = useState("");

  function load() {
    if (!id) return;
    setLoading(true);
    Promise.all([incidents.get(id), incidents.timeline(id)])
      .then(([detail, tl]) => {
        setIncident(detail);
        setTimeline(tl);
        setRootCause(detail.feedback_confirmed_root_cause ?? "");
      })
      .finally(() => setLoading(false));
  }

  useEffect(load, [id]);

  async function sendFeedback(useful: boolean) {
    if (!id) return;
    await incidents.feedback(id, useful, rootCause || undefined);
    setFeedbackSent(true);
  }

  if (loading) return <p className="text-sm text-slate-500">Loading...</p>;
  if (!incident) return <EmptyState title="Incident not found" />;

  const report = incident.report;

  return (
    <div className="space-y-6">
      <div>
        <div className="flex items-center gap-2">
          <h1 className="text-xl font-semibold">{incident.title}</h1>
          <StatusPill status={incident.status} />
          <StatusPill status={incident.severity} />
        </div>
        <p className="mt-1 text-xs text-slate-500">
          Run {incident.external_run_id} -- first seen {new Date(incident.first_seen_at).toLocaleString()}
        </p>
      </div>

      {!report ? (
        <EmptyState title="No investigation report yet" description="Investigation may still be in progress." />
      ) : (
        <>
          <section className="rounded-lg border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
            <h2 className="text-sm font-semibold">Summary</h2>
            <p className="mt-1 text-sm">{report.summary}</p>
            <p className="mt-2 text-xs text-slate-500">{report.impact_assessment}</p>
            {report.uncertainty_notes.length > 0 && (
              <ul className="mt-3 space-y-1 rounded-md bg-amber-50 p-3 text-xs text-amber-800 dark:bg-amber-900/20 dark:text-amber-300">
                {report.uncertainty_notes.map((note, i) => (
                  <li key={i}>- {note}</li>
                ))}
              </ul>
            )}
          </section>

          <section className="rounded-lg border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
            <h2 className="text-sm font-semibold">Probable causes</h2>
            <ul className="mt-2 space-y-3">
              {report.probable_causes.map((cause, i) => (
                <li key={i} className="text-sm">
                  <div className="flex items-center justify-between gap-4">
                    <span>{cause.description}</span>
                    <ConfidenceBar value={cause.confidence} />
                  </div>
                  <p className="mt-0.5 text-xs text-slate-500">{cause.rationale}</p>
                </li>
              ))}
            </ul>
          </section>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <section className="rounded-lg border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
              <h2 className="text-sm font-semibold">Evidence</h2>
              <ul className="mt-2 space-y-2 text-xs">
                {report.evidence.map((e, i) => (
                  <li key={i} className="rounded bg-slate-50 p-2 font-mono dark:bg-slate-800">
                    <span className="text-slate-400">[{e.source_type}:{e.source_id}]</span> {e.excerpt}
                  </li>
                ))}
                {report.evidence.length === 0 && <EmptyState title="No evidence excerpts" />}
              </ul>
            </section>

            <section className="rounded-lg border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
              <h2 className="text-sm font-semibold">Related changes</h2>
              <ul className="mt-2 space-y-2 text-xs">
                {report.related_changes.map((c, i) => (
                  <li key={i}>
                    <span className="font-mono text-slate-400">{c.commit_sha.slice(0, 7)}</span> {c.file_path}
                    <p className="text-slate-500">{c.description}</p>
                  </li>
                ))}
                {report.related_changes.length === 0 && <EmptyState title="No related changes identified" />}
              </ul>
            </section>
          </div>

          <section className="rounded-lg border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
            <h2 className="text-sm font-semibold">Retrieved knowledge</h2>
            {report.retrieved_knowledge.length === 0 ? (
              <EmptyState title="No relevant historical incidents or runbooks were found" />
            ) : (
              <ul className="mt-2 space-y-2 text-sm">
                {report.retrieved_knowledge.map((k) => (
                  <li key={k.chunk_id} className="rounded bg-slate-50 p-2 dark:bg-slate-800">
                    <div className="flex items-center justify-between">
                      <span className="font-medium">{k.title}</span>
                      <span className="text-xs text-slate-400">relevance {k.relevance_score.toFixed(2)}</span>
                    </div>
                    <p className="mt-1 text-xs text-slate-500">{k.excerpt}</p>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="rounded-lg border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
            <h2 className="text-sm font-semibold">Feedback</h2>
            {feedbackSent || incident.feedback_useful !== null ? (
              <p className="mt-2 text-sm text-slate-500">Thanks -- your feedback was recorded.</p>
            ) : (
              <div className="mt-2 space-y-2">
                <textarea
                  value={rootCause}
                  onChange={(e) => setRootCause(e.target.value)}
                  placeholder="Confirmed root cause (optional)"
                  className="w-full rounded-md border border-slate-300 p-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                  rows={2}
                />
                <div className="flex gap-2">
                  <button
                    onClick={() => sendFeedback(true)}
                    className="rounded-md bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-500"
                  >
                    Useful
                  </button>
                  <button
                    onClick={() => sendFeedback(false)}
                    className="rounded-md bg-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-300 dark:bg-slate-700 dark:text-slate-200"
                  >
                    Not useful
                  </button>
                </div>
              </div>
            )}
          </section>
        </>
      )}

      {timeline && timeline.entries.length > 0 && (
        <section className="rounded-lg border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <h2 className="text-sm font-semibold">Timeline</h2>
          <ul className="mt-2 space-y-2 border-l border-slate-200 pl-4 text-xs dark:border-slate-700">
            {timeline.entries.map((entry, i) => (
              <li key={i}>
                <span className="text-slate-400">{new Date(entry.timestamp).toLocaleString()}</span>{" "}
                <span className="font-medium">{entry.event_type}</span> -- {entry.description}
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}

import { useEffect, useState } from "react";
import { repositories, risk } from "../api/endpoints";
import type { Repository, RiskAssessment } from "../api/types";
import StatusPill from "../components/common/StatusPill";
import { ApiError } from "../api/client";

export default function RiskViewPage() {
  const [repos, setRepos] = useState<Repository[]>([]);
  const [repositoryId, setRepositoryId] = useState("");
  const [prNumber, setPrNumber] = useState("42");
  const [result, setResult] = useState<RiskAssessment | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    repositories.list().then((repos) => {
      setRepos(repos);
      if (repos[0]) setRepositoryId(repos[0].id);
    });
  }, []);

  async function assess() {
    setError(null);
    setLoading(true);
    try {
      const assessment = await risk.assess(repositoryId, Number(prNumber));
      setResult(assessment);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to assess risk");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-semibold">Release risk assessment</h1>

      <div className="flex flex-wrap items-end gap-3 rounded-lg border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
        <div>
          <label className="block text-xs font-medium text-slate-600 dark:text-slate-400">Repository</label>
          <select
            value={repositoryId}
            onChange={(e) => setRepositoryId(e.target.value)}
            className="mt-1 rounded-md border border-slate-300 px-2 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-800"
          >
            {repos.map((r) => (
              <option key={r.id} value={r.id}>
                {r.name}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-600 dark:text-slate-400">Pull request #</label>
          <input
            value={prNumber}
            onChange={(e) => setPrNumber(e.target.value)}
            className="mt-1 w-24 rounded-md border border-slate-300 px-2 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-800"
          />
        </div>
        <button
          onClick={assess}
          disabled={!repositoryId || loading}
          className="rounded-md bg-slate-900 px-4 py-1.5 text-sm font-medium text-white hover:bg-slate-700 disabled:opacity-50 dark:bg-slate-100 dark:text-slate-900"
        >
          {loading ? "Assessing..." : "Assess risk"}
        </button>
      </div>

      {error && <p className="text-sm text-red-600 dark:text-red-400">{error}</p>}

      {result && (
        <div className="rounded-lg border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center gap-3">
            <span className="text-3xl font-semibold">{result.score}</span>
            <StatusPill status={result.level} />
          </div>

          {result.factors_json.missing_inputs.length > 0 && (
            <p className="mt-2 rounded-md bg-amber-50 p-2 text-xs text-amber-800 dark:bg-amber-900/20 dark:text-amber-300">
              Missing data (used neutral default): {result.factors_json.missing_inputs.join(", ")}
            </p>
          )}

          <h3 className="mt-4 text-sm font-semibold">Contributing factors</h3>
          <table className="mt-2 w-full text-sm">
            <thead>
              <tr className="text-left text-xs text-slate-500">
                <th className="py-1">Factor</th>
                <th className="py-1">Weight</th>
                <th className="py-1">Subscore</th>
                <th className="py-1">Contribution</th>
              </tr>
            </thead>
            <tbody>
              {Object.keys(result.factors_json.weights).map((key) => (
                <tr key={key} className="border-t border-slate-100 dark:border-slate-800">
                  <td className="py-1">{key.replace(/_/g, " ")}</td>
                  <td className="py-1">{Math.round(result.factors_json.weights[key] * 100)}%</td>
                  <td className="py-1">{result.factors_json.subscores[key]}</td>
                  <td className="py-1">{result.factors_json.contributions[key].toFixed(1)}</td>
                </tr>
              ))}
            </tbody>
          </table>

          {result.ai_rationale && (
            <div className="mt-4">
              <h3 className="text-sm font-semibold">AI rationale</h3>
              <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">{result.ai_rationale}</p>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

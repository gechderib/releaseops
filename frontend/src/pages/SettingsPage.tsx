import { useEffect, useState } from "react";
import { audit, repositories, workspace } from "../api/endpoints";
import type { AuditEvent, Repository } from "../api/types";
import EmptyState from "../components/common/EmptyState";
import { RoleGate, RequireAuth } from "../auth/RequireRole";
import { useAuth } from "../auth/AuthContext";
import { ApiError } from "../api/client";

const TABS = ["Repositories", "Notifications", "Users", "Audit Log"] as const;

const SEEDED_USERS = [
  { email: "developer@releasops.demo", role: "developer" },
  { email: "sre@releasops.demo", role: "devops_sre" },
  { email: "lead@releasops.demo", role: "eng_lead" },
  { email: "admin@releasops.demo", role: "administrator" },
];

function RepositoriesTab() {
  const [repos, setRepos] = useState<Repository[]>([]);
  const [name, setName] = useState("");
  const [externalRepoId, setExternalRepoId] = useState("");
  const [error, setError] = useState<string | null>(null);

  function load() {
    repositories.list().then(setRepos);
  }
  useEffect(load, []);

  async function create() {
    setError(null);
    try {
      await repositories.create({ provider: "github", external_repo_id: externalRepoId, name });
      setName("");
      setExternalRepoId("");
      load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to connect repository");
    }
  }

  return (
    <div className="space-y-4">
      <RoleGate roles={["administrator"]}>
        <div className="flex flex-wrap items-end gap-2 rounded-lg border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <div>
            <label className="block text-xs text-slate-500">external_repo_id (owner/name)</label>
            <input
              value={externalRepoId}
              onChange={(e) => setExternalRepoId(e.target.value)}
              className="mt-1 rounded-md border border-slate-300 px-2 py-1 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
          </div>
          <div>
            <label className="block text-xs text-slate-500">Display name</label>
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="mt-1 rounded-md border border-slate-300 px-2 py-1 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
          </div>
          <button
            onClick={create}
            disabled={!name || !externalRepoId}
            className="rounded-md bg-slate-900 px-3 py-1.5 text-sm text-white disabled:opacity-50 dark:bg-slate-100 dark:text-slate-900"
          >
            Connect
          </button>
        </div>
      </RoleGate>
      {error && <p className="text-sm text-red-600 dark:text-red-400">{error}</p>}
      {repos.length === 0 ? (
        <EmptyState title="No repositories connected" />
      ) : (
        <ul className="divide-y divide-slate-200 rounded-lg border border-slate-200 bg-white dark:divide-slate-800 dark:border-slate-800 dark:bg-slate-900">
          {repos.map((r) => (
            <li key={r.id} className="flex items-center justify-between px-4 py-3 text-sm">
              <span>{r.name}</span>
              <span className="text-xs text-slate-500">{r.enabled ? "enabled" : "disabled"}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function NotificationsTab() {
  const [chatId, setChatId] = useState("");
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    workspace
      .getSettings()
      .then((s) => setChatId(s.telegram_chat_id ?? ""))
      .finally(() => setLoading(false));
  }, []);

  async function save() {
    setError(null);
    setSaved(false);
    try {
      await workspace.updateSettings({ telegram_chat_id: chatId || null });
      setSaved(true);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save");
    }
  }

  if (loading) return <p className="text-sm text-slate-500">Loading...</p>;

  return (
    <div className="space-y-3 rounded-lg border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
      <h2 className="text-sm font-semibold">Telegram destination</h2>
      <p className="text-xs text-slate-500">
        Incident and action-decision notifications are sent here. Leave blank to disable Telegram
        notifications (the mock connector logs them instead of sending).
      </p>
      <RoleGate roles={["administrator"]}>
        <div className="flex items-center gap-2">
          <input
            placeholder="Telegram chat id"
            value={chatId}
            onChange={(e) => setChatId(e.target.value)}
            className="flex-1 rounded-md border border-slate-300 px-2 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-800"
          />
          <button
            onClick={save}
            className="rounded-md bg-slate-900 px-3 py-1.5 text-sm text-white dark:bg-slate-100 dark:text-slate-900"
          >
            Save
          </button>
        </div>
        {saved && <p className="text-xs text-emerald-600 dark:text-emerald-400">Saved.</p>}
        {error && <p className="text-xs text-red-600 dark:text-red-400">{error}</p>}
      </RoleGate>
    </div>
  );
}

function UsersTab() {
  return (
    <ul className="divide-y divide-slate-200 rounded-lg border border-slate-200 bg-white dark:divide-slate-800 dark:border-slate-800 dark:bg-slate-900">
      {SEEDED_USERS.map((u) => (
        <li key={u.email} className="flex items-center justify-between px-4 py-3 text-sm">
          <span>{u.email}</span>
          <span className="text-xs text-slate-500">{u.role.replace(/_/g, " ")}</span>
        </li>
      ))}
    </ul>
  );
}

function AuditLogTab() {
  const [events, setEvents] = useState<AuditEvent[] | null>(null);
  const [forbidden, setForbidden] = useState(false);

  useEffect(() => {
    audit
      .list()
      .then((res) => setEvents(res.items))
      .catch((err) => {
        if (err instanceof ApiError && err.status === 403) setForbidden(true);
      });
  }, []);

  if (forbidden) {
    return <EmptyState title="Administrator or Engineering Lead role required" />;
  }
  if (!events) return <p className="text-sm text-slate-500">Loading...</p>;
  if (events.length === 0) return <EmptyState title="No audit events yet" />;

  return (
    <ul className="divide-y divide-slate-200 rounded-lg border border-slate-200 bg-white text-xs dark:divide-slate-800 dark:border-slate-800 dark:bg-slate-900">
      {events.map((e) => (
        <li key={e.id} className="px-4 py-2">
          <span className="text-slate-400">{new Date(e.created_at).toLocaleString()}</span>{" "}
          <span className="font-medium">{e.event_type}</span>{" "}
          <span className="text-slate-500">
            by {e.actor_type}
            {e.actor_id ? ` (${e.actor_id})` : ""}
          </span>
        </li>
      ))}
    </ul>
  );
}

export default function SettingsPage() {
  const [tab, setTab] = useState<(typeof TABS)[number]>("Repositories");
  const { user } = useAuth();

  return (
    <RequireAuth>
      <div className="space-y-4">
        <h1 className="text-xl font-semibold">Settings</h1>
        <p className="text-xs text-slate-500">Signed in as {user?.email}</p>

        <div className="flex gap-1 border-b border-slate-200 dark:border-slate-800">
          {TABS.map((t) => (
            <button
              key={t}
              onClick={() => setTab(t)}
              className={`px-3 py-2 text-sm ${
                tab === t
                  ? "border-b-2 border-slate-900 font-medium dark:border-slate-100"
                  : "text-slate-500"
              }`}
            >
              {t}
            </button>
          ))}
        </div>

        {tab === "Repositories" && <RepositoriesTab />}
        {tab === "Notifications" && <NotificationsTab />}
        {tab === "Users" && <UsersTab />}
        {tab === "Audit Log" && <AuditLogTab />}
      </div>
    </RequireAuth>
  );
}

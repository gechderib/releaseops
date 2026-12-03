import { useAuth } from "../../auth/AuthContext";

export default function Topbar() {
  const { user, logout } = useAuth();
  return (
    <header className="flex items-center justify-between border-b border-slate-200 px-4 py-3 dark:border-slate-800">
      <p className="text-sm font-medium sm:hidden">ReleaseOps AI</p>
      <div />
      {user && (
        <div className="flex items-center gap-3 text-sm">
          <span className="text-slate-600 dark:text-slate-300">
            {user.email} <span className="text-slate-400">({user.role.replace(/_/g, " ")})</span>
          </span>
          <button
            onClick={logout}
            className="rounded-md border border-slate-300 px-2 py-1 text-xs hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
          >
            Sign out
          </button>
        </div>
      )}
    </header>
  );
}

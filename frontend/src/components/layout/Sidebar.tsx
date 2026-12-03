import { NavLink } from "react-router-dom";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", end: true },
  { to: "/incidents", label: "Incidents" },
  { to: "/risk", label: "Risk View" },
  { to: "/approvals", label: "Approvals" },
  { to: "/knowledge", label: "Knowledge" },
  { to: "/settings", label: "Settings" },
];

export default function Sidebar() {
  return (
    <nav className="hidden w-56 shrink-0 border-r border-slate-200 p-4 sm:block dark:border-slate-800">
      <p className="mb-4 px-2 text-sm font-semibold">ReleaseOps AI</p>
      <ul className="space-y-1">
        {NAV_ITEMS.map((item) => (
          <li key={item.to}>
            <NavLink
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                `block rounded-md px-2 py-1.5 text-sm ${
                  isActive
                    ? "bg-slate-900 text-white dark:bg-slate-100 dark:text-slate-900"
                    : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
                }`
              }
            >
              {item.label}
            </NavLink>
          </li>
        ))}
      </ul>
    </nav>
  );
}

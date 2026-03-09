/**
 * Sidebar Navigation — persistent sidebar for all dashboard pages.
 *
 * Shows: Overview, Leads, Bookings, Conversations, Follow-Ups, Settings
 * Highlights the active page. Shows gym name at bottom.
 */
"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { logout, getCurrentUser } from "@/lib/api";

const NAV_ITEMS = [
  { href: "/dashboard", label: "Overview", icon: "📊" },
  { href: "/leads", label: "Leads", icon: "👥" },
  { href: "/leads?status=trial_booked", label: "Bookings", icon: "📅" },
  { href: "/chat", label: "Conversations", icon: "💬" },
];

export default function Sidebar() {
  const pathname = usePathname();
  const user = getCurrentUser();

  return (
    <aside className="w-56 h-screen bg-[var(--card)] border-r border-[var(--border)] flex flex-col fixed left-0 top-0">
      {/* Logo */}
      <div className="p-4 border-b border-[var(--border)]">
        <h1 className="text-lg font-bold">🏋️ AI Gym Growth</h1>
      </div>

      {/* Nav Links */}
      <nav className="flex-1 p-3 space-y-1">
        {NAV_ITEMS.map((item) => {
          const isActive =
            pathname === item.href ||
            pathname.startsWith(item.href.split("?")[0] + "/");
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`flex items-center gap-3 px-3 py-2 rounded-lg text-sm transition-colors ${
                isActive
                  ? "bg-[var(--primary)] text-white"
                  : "text-[var(--text-muted)] hover:text-[var(--text)] hover:bg-[var(--bg)]"
              }`}
            >
              <span>{item.icon}</span>
              <span>{item.label}</span>
            </Link>
          );
        })}
      </nav>

      {/* User Info + Logout */}
      <div className="p-4 border-t border-[var(--border)]">
        <p className="text-sm font-medium truncate">
          {user?.full_name || "Gym Owner"}
        </p>
        <p className="text-xs text-[var(--text-muted)] truncate">
          {user?.role}
        </p>
        <button
          onClick={logout}
          className="mt-2 text-xs text-[var(--danger)] hover:underline"
        >
          Sign Out
        </button>
      </div>
    </aside>
  );
}

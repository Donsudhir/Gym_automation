/**
 * Leads Page — CRM view of all leads with filtering.
 *
 * ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
 * Shows:
 *   - All leads in a table with status badges
 *   - Filters by status and source
 *   - Search by name or phone
 *   - Click to view lead details
 * ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
 */
"use client";

import { useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { getLeads, isLoggedIn } from "@/lib/api";

const STATUS_COLORS: Record<string, string> = {
  new: "bg-blue-500/20 text-blue-400",
  contacted: "bg-yellow-500/20 text-yellow-400",
  trial_booked: "bg-purple-500/20 text-purple-400",
  trial_done: "bg-indigo-500/20 text-indigo-400",
  converted: "bg-green-500/20 text-green-400",
  follow_up: "bg-orange-500/20 text-orange-400",
  lost: "bg-red-500/20 text-red-400",
};

const STATUS_OPTIONS = [
  "all",
  "new",
  "contacted",
  "trial_booked",
  "trial_done",
  "converted",
  "lost",
];
const SOURCE_OPTIONS = [
  "all",
  "whatsapp",
  "instagram",
  "webchat",
  "website",
  "google_ads",
  "walk_in",
  "referral",
];

export default function LeadsPage() {
  const router = useRouter();
  const searchParams = useSearchParams();

  const [leads, setLeads] = useState<any[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState(
    searchParams.get("status") || "all",
  );
  const [sourceFilter, setSourceFilter] = useState("all");

  useEffect(() => {
    if (!isLoggedIn()) {
      router.push("/login");
      return;
    }
    loadLeads();
  }, [statusFilter, sourceFilter]);

  async function loadLeads() {
    setLoading(true);
    try {
      const result = await getLeads({
        status: statusFilter !== "all" ? statusFilter : undefined,
        source: sourceFilter !== "all" ? sourceFilter : undefined,
        search: search || undefined,
      });
      setLeads(result.leads);
      setTotal(result.total);
    } catch (err) {
      console.error("Failed to load leads:", err);
    } finally {
      setLoading(false);
    }
  }

  function handleSearch(e: React.FormEvent) {
    e.preventDefault();
    loadLeads();
  }

  function formatDate(dateStr: string) {
    return new Date(dateStr).toLocaleDateString("en-IN", {
      day: "numeric",
      month: "short",
      hour: "2-digit",
      minute: "2-digit",
    });
  }

  return (
    <div>
      {/* Header */}
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-bold">Leads</h1>
          <p className="text-[var(--text-muted)] text-sm">
            {total} total leads
          </p>
        </div>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap gap-3 mb-6">
        {/* Search */}
        <form onSubmit={handleSearch} className="flex gap-2">
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search name or phone..."
            className="px-3 py-1.5 rounded-lg bg-[var(--bg)] border border-[var(--border)] text-sm text-[var(--text)] focus:border-[var(--primary)] focus:outline-none w-56"
          />
          <button
            type="submit"
            className="px-3 py-1.5 rounded-lg bg-[var(--primary)] text-white text-sm hover:bg-[var(--primary-hover)]"
          >
            Search
          </button>
        </form>

        {/* Status filter */}
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-3 py-1.5 rounded-lg bg-[var(--bg)] border border-[var(--border)] text-sm text-[var(--text)]"
        >
          {STATUS_OPTIONS.map((s) => (
            <option key={s} value={s}>
              Status: {s === "all" ? "All" : s.replace("_", " ")}
            </option>
          ))}
        </select>

        {/* Source filter */}
        <select
          value={sourceFilter}
          onChange={(e) => setSourceFilter(e.target.value)}
          className="px-3 py-1.5 rounded-lg bg-[var(--bg)] border border-[var(--border)] text-sm text-[var(--text)]"
        >
          {SOURCE_OPTIONS.map((s) => (
            <option key={s} value={s}>
              Source: {s === "all" ? "All" : s.replace("_", " ")}
            </option>
          ))}
        </select>
      </div>

      {/* Leads Table */}
      <div className="bg-[var(--card)] border border-[var(--border)] rounded-xl overflow-hidden">
        {loading ? (
          <div className="p-8 text-center text-[var(--text-muted)]">
            Loading leads...
          </div>
        ) : leads.length === 0 ? (
          <div className="p-8 text-center text-[var(--text-muted)]">
            No leads found
          </div>
        ) : (
          <table className="w-full">
            <thead>
              <tr className="border-b border-[var(--border)] text-left">
                <th className="px-4 py-3 text-xs font-medium text-[var(--text-muted)] uppercase">
                  Name
                </th>
                <th className="px-4 py-3 text-xs font-medium text-[var(--text-muted)] uppercase">
                  Phone
                </th>
                <th className="px-4 py-3 text-xs font-medium text-[var(--text-muted)] uppercase">
                  Source
                </th>
                <th className="px-4 py-3 text-xs font-medium text-[var(--text-muted)] uppercase">
                  Status
                </th>
                <th className="px-4 py-3 text-xs font-medium text-[var(--text-muted)] uppercase">
                  Goal
                </th>
                <th className="px-4 py-3 text-xs font-medium text-[var(--text-muted)] uppercase">
                  Date
                </th>
              </tr>
            </thead>
            <tbody>
              {leads.map((lead) => (
                <tr
                  key={lead.id}
                  className="border-b border-[var(--border)] hover:bg-[var(--bg)] cursor-pointer transition-colors"
                >
                  <td className="px-4 py-3 text-sm font-medium">
                    {lead.name || "—"}
                  </td>
                  <td className="px-4 py-3 text-sm text-[var(--text-muted)]">
                    {lead.phone || "—"}
                  </td>
                  <td className="px-4 py-3">
                    <span className="text-xs px-2 py-0.5 rounded-full bg-[var(--bg)] text-[var(--text-muted)] capitalize">
                      {lead.source.replace("_", " ")}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    <span
                      className={`text-xs px-2 py-0.5 rounded-full capitalize ${
                        STATUS_COLORS[lead.status] ||
                        "bg-gray-500/20 text-gray-400"
                      }`}
                    >
                      {lead.status.replace("_", " ")}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-sm text-[var(--text-muted)] capitalize">
                    {lead.data?.goal || "—"}
                  </td>
                  <td className="px-4 py-3 text-sm text-[var(--text-muted)]">
                    {formatDate(lead.created_at)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

/**
 * Dashboard Overview — the main stats page gym owners see after login.
 *
 * ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
 * Shows at a glance:
 *   - Today's leads, total leads, active members
 *   - Upcoming bookings, conversion rate
 *   - Lead sources breakdown (pie chart)
 *   - Follow-up stats
 * ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
 */
"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { getDashboardStats, getFollowUpStats, isLoggedIn } from "@/lib/api";
import StatCard from "@/components/ui/StatCard";

export default function DashboardPage() {
  const router = useRouter();
  const [stats, setStats] = useState<any>(null);
  const [followUp, setFollowUp] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!isLoggedIn()) {
      router.push("/login");
      return;
    }

    async function load() {
      try {
        const [dashStats, fuStats] = await Promise.all([
          getDashboardStats(),
          getFollowUpStats(),
        ]);
        setStats(dashStats);
        setFollowUp(fuStats);
      } catch (err) {
        console.error("Failed to load stats:", err);
      } finally {
        setLoading(false);
      }
    }
    load();
  }, [router]);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <p className="text-[var(--text-muted)]">Loading dashboard...</p>
      </div>
    );
  }

  if (!stats) {
    return (
      <div className="text-center py-12">
        <p className="text-[var(--danger)]">Failed to load dashboard data</p>
      </div>
    );
  }

  return (
    <div>
      {/* Header */}
      <div className="mb-6">
        <h1 className="text-2xl font-bold">Dashboard</h1>
        <p className="text-[var(--text-muted)] text-sm">Your gym at a glance</p>
      </div>

      {/* Stats Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
        <StatCard
          icon="👥"
          label="Total Leads"
          value={stats.total_leads}
          color="var(--primary)"
        />
        <StatCard
          icon="📈"
          label="Today's Leads"
          value={stats.today_leads}
          trend={
            stats.today_leads > 0 ? `+${stats.today_leads} today` : undefined
          }
          color="var(--success)"
        />
        <StatCard
          icon="🏋️"
          label="Active Members"
          value={stats.active_members}
          color="#f59e0b"
        />
        <StatCard
          icon="📅"
          label="Upcoming Bookings"
          value={stats.upcoming_bookings}
          color="#06b6d4"
        />
      </div>

      {/* Second Row */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 mb-8">
        <StatCard
          icon="🔄"
          label="Conversion Rate"
          value={`${stats.conversion_rate}%`}
          color="var(--success)"
        />
        <StatCard
          icon="📬"
          label="Follow-Ups Scheduled"
          value={followUp?.total_scheduled || 0}
          color="var(--primary)"
        />
        <StatCard
          icon="✅"
          label="Follow-Ups Sent"
          value={followUp?.total_sent || 0}
          color="var(--success)"
        />
      </div>

      {/* Lead Sources */}
      <div className="bg-[var(--card)] border border-[var(--border)] rounded-xl p-6">
        <h2 className="text-lg font-semibold mb-4">Lead Sources</h2>
        {Object.keys(stats.leads_by_source || {}).length === 0 ? (
          <p className="text-[var(--text-muted)] text-sm">No lead data yet</p>
        ) : (
          <div className="space-y-3">
            {Object.entries(stats.leads_by_source as Record<string, number>)
              .sort(([, a], [, b]) => b - a)
              .map(([source, count]) => (
                <div key={source} className="flex items-center gap-3">
                  <span className="text-sm font-medium capitalize w-32">
                    {source.replace("_", " ")}
                  </span>
                  <div className="flex-1 h-3 bg-[var(--bg)] rounded-full overflow-hidden">
                    <div
                      className="h-full bg-[var(--primary)] rounded-full transition-all"
                      style={{
                        width: `${Math.min((count / stats.total_leads) * 100, 100)}%`,
                      }}
                    />
                  </div>
                  <span className="text-sm text-[var(--text-muted)] w-10 text-right">
                    {count}
                  </span>
                </div>
              ))}
          </div>
        )}
      </div>
    </div>
  );
}

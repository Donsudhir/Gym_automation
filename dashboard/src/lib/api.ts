/**
 * API Client — all backend API calls go through here.
 *
 * ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
 * WHY A CENTRALIZED API CLIENT?
 * ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
 *
 * 1. Every request automatically includes the JWT auth token
 * 2. One place to handle errors (401 → redirect to login)
 * 3. Type-safe response handling
 * 4. Easy to add headers, caching, retry logic later
 */

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

/** Get the JWT token from localStorage */
function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("token");
}

/** Generic fetch wrapper with auth */
async function apiFetch<T>(
  endpoint: string,
  options: RequestInit = {},
): Promise<T> {
  const token = getToken();

  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string>),
  };

  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${endpoint}`, {
    ...options,
    headers,
  });

  if (res.status === 401) {
    // Token expired or invalid → redirect to login
    if (typeof window !== "undefined") {
      localStorage.removeItem("token");
      window.location.href = "/login";
    }
    throw new Error("Unauthorized");
  }

  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: "Request failed" }));
    throw new Error(error.detail || `HTTP ${res.status}`);
  }

  return res.json();
}

// ━━━━━━━━━━ AUTH ━━━━━━━━━━

export async function login(email: string, password: string) {
  const data = await apiFetch<{
    access_token: string;
    user: { id: string; full_name: string; role: string; tenant_id: string };
  }>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
  localStorage.setItem("token", data.access_token);
  localStorage.setItem("user", JSON.stringify(data.user));
  return data;
}

export function logout() {
  localStorage.removeItem("token");
  localStorage.removeItem("user");
  window.location.href = "/login";
}

export function getCurrentUser() {
  if (typeof window === "undefined") return null;
  const user = localStorage.getItem("user");
  return user ? JSON.parse(user) : null;
}

export function isLoggedIn(): boolean {
  return !!getToken();
}

// ━━━━━━━━━━ DASHBOARD ━━━━━━━━━━

export async function getDashboardStats() {
  return apiFetch<{
    total_leads: number;
    today_leads: number;
    week_leads: number;
    active_members: number;
    upcoming_bookings: number;
    converted_this_month: number;
    conversion_rate: number;
    leads_by_source: Record<string, number>;
  }>("/dashboard/stats");
}

// ━━━━━━━━━━ LEADS ━━━━━━━━━━

export async function getLeads(params?: {
  status?: string;
  source?: string;
  search?: string;
  page?: number;
}) {
  const query = new URLSearchParams();
  if (params?.status) query.set("status", params.status);
  if (params?.source) query.set("source", params.source);
  if (params?.search) query.set("search", params.search);
  if (params?.page) query.set("page", String(params.page));

  return apiFetch<{
    leads: Array<{
      id: string;
      name: string | null;
      phone: string | null;
      email: string | null;
      source: string;
      status: string;
      data: Record<string, any> | null;
      created_at: string;
    }>;
    total: number;
    page: number;
    per_page: number;
  }>(`/leads/?${query.toString()}`);
}

export async function updateLead(leadId: string, data: Record<string, any>) {
  return apiFetch(`/leads/${leadId}`, {
    method: "PATCH",
    body: JSON.stringify(data),
  });
}

// ━━━━━━━━━━ BOOKINGS ━━━━━━━━━━

export async function getBookings(status?: string) {
  const query = status ? `?status=${status}` : "";
  return apiFetch<
    Array<{
      id: string;
      booking_type: string;
      scheduled_at: string;
      status: string;
      notes: string | null;
    }>
  >(`/bookings/${query}`);
}

// ━━━━━━━━━━ TENANT ━━━━━━━━━━

export async function getMyTenant() {
  return apiFetch<{
    id: string;
    name: string;
    slug: string;
    plan: string;
    settings: Record<string, any> | null;
  }>("/tenants/me");
}

export async function updateTenant(data: Record<string, any>) {
  return apiFetch("/tenants/me", {
    method: "PUT",
    body: JSON.stringify(data),
  });
}

// ━━━━━━━━━━ ENGAGEMENT ━━━━━━━━━━

export async function getFollowUpStats() {
  return apiFetch<{
    total_scheduled: number;
    sent_today: number;
    total_sent: number;
    total_cancelled: number;
  }>("/engagement/follow-ups/stats");
}

export async function getMotivationPreview(name: string = "Champion") {
  return apiFetch<{ message: string }>(
    `/engagement/motivation/preview?name=${name}`,
  );
}

// ━━━━━━━━━━ GROWTH ━━━━━━━━━━

export async function getRetentionStats(days: number = 30) {
  return apiFetch<Record<string, any>>(`/growth/retention/stats?days=${days}`);
}

export async function getSalesAnalytics() {
  return apiFetch<{
    total_objections: number;
    by_type: Record<string, number>;
    most_common: string | null;
  }>("/growth/sales/analytics");
}

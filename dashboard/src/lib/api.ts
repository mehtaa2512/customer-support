import type { NewMessageNotification } from "@/lib/types";

const KEY = "dashboard-login";
const SESSION_DATA_KEY = "dashboard-session-data";

export type DashboardSession = {
  previous_login_at: string | null;
  logged_in_at: string;
  new_messages: NewMessageNotification[];
};

function encodeCredentials(username: string, password: string): string {
  const bytes = new TextEncoder().encode(`${username}:${password}`);
  return btoa(Array.from(bytes, (byte) => String.fromCharCode(byte)).join(""));
}

export function saveLogin(username: string, password: string): void {
  sessionStorage.setItem(KEY, encodeCredentials(username, password));
}

export function logout(): void {
  sessionStorage.removeItem(KEY);
  sessionStorage.removeItem(SESSION_DATA_KEY);
}

export function isLoggedIn(): boolean {
  return sessionStorage.getItem(KEY) !== null;
}

export function getDashboardSession(): DashboardSession | null {
  const saved = sessionStorage.getItem(SESSION_DATA_KEY);
  if (!saved) return null;
  try {
    return JSON.parse(saved) as DashboardSession;
  } catch {
    sessionStorage.removeItem(SESSION_DATA_KEY);
    return null;
  }
}

export function saveDashboardSession(session: DashboardSession): void {
  sessionStorage.setItem(SESSION_DATA_KEY, JSON.stringify(session));
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(`/api${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      Authorization: `Basic ${sessionStorage.getItem(KEY) ?? ""}`,
      ...init.headers,
    },
  });
  if (response.status === 401) {
    logout();
    window.dispatchEvent(new Event("dashboard-logout"));
    throw new Error("Your session ended. Please sign in again.");
  }
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      message = body.detail ?? message;
    } catch {
      // Keep the generic error when the response is not JSON.
    }
    throw new Error(message);
  }
  return response.json() as Promise<T>;
}

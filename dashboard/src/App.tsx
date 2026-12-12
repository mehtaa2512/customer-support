import { useEffect, useRef, useState } from "react";
import { EventsPage } from "@/pages/events";
import { KnowledgeBasePage } from "@/pages/knowledge-base";
import { NotificationsPage } from "@/pages/notifications";
import { TicketsPage } from "@/pages/tickets";
import {
  api,
  getDashboardSession,
  isLoggedIn,
  logout,
  saveDashboardSession,
  saveLogin,
  type DashboardSession,
} from "@/lib/api";
import type { NewMessageNotification } from "@/lib/types";
import { Button, Loading } from "@/components/ui";

type Page = "events" | "tickets" | "knowledge" | "notifications";
type PollState = "starting" | "active" | "polling" | "error";
const pageNames: Record<Page, string> = {
  events: "Activity",
  tickets: "Tickets",
  knowledge: "Knowledge base",
  notifications: "New messages",
};

function mergeNotifications(
  existing: NewMessageNotification[],
  incoming: NewMessageNotification[],
): NewMessageNotification[] {
  const unique = new Map<string, NewMessageNotification>();
  [...existing, ...incoming].forEach((message) => unique.set(message.gmail_message_id, message));
  return [...unique.values()].sort((a, b) => Date.parse(b.created_at) - Date.parse(a.created_at));
}

export default function App() {
  const initiallyLoggedIn = isLoggedIn();
  const [loggedIn, setLoggedIn] = useState(initiallyLoggedIn);
  const [checkingSession, setCheckingSession] = useState(initiallyLoggedIn);
  const [session, setSession] = useState<DashboardSession | null>(getDashboardSession());
  const [page, setPage] = useState<Page>("events");
  const [focusedTicketId, setFocusedTicketId] = useState<number | null>(null);
  const [toast, setToast] = useState("");
  const [pollState, setPollState] = useState<PollState>("starting");
  const [lastPollAt, setLastPollAt] = useState<string | null>(null);
  const pollInFlight = useRef(false);
  const sessionRecoveryStarted = useRef(false);

  useEffect(() => {
    function onLogout() {
      setLoggedIn(false);
      setCheckingSession(false);
      setSession(null);
    }
    function onToast(event: Event) {
      const message = (event as CustomEvent<string>).detail;
      setToast(message);
      window.setTimeout(() => setToast(""), 4000);
    }
    window.addEventListener("dashboard-logout", onLogout);
    window.addEventListener("dashboard-toast", onToast);
    if (initiallyLoggedIn && !sessionRecoveryStarted.current) {
      sessionRecoveryStarted.current = true;
      api<{ ok: boolean }>("/login")
        .then(async () => {
          let current = getDashboardSession();
          if (!current) {
            current = await api<DashboardSession>("/login", { method: "POST" });
            saveDashboardSession(current);
          }
          setSession(current);
          setCheckingSession(false);
        })
        .catch(() => {
          logout();
          setLoggedIn(false);
          setCheckingSession(false);
        });
    }
    return () => {
      window.removeEventListener("dashboard-logout", onLogout);
      window.removeEventListener("dashboard-toast", onToast);
    };
  }, [initiallyLoggedIn]);

  useEffect(() => {
    const loginAt = session?.logged_in_at;
    if (!loggedIn || !loginAt) return;
    const loginBoundary = loginAt;
    let active = true;
    let timer: number | undefined;
    let intervalMs = 60_000;

    async function pollInbox() {
      if (!active || pollInFlight.current || document.visibilityState === "hidden") return;
      pollInFlight.current = true;
      setPollState("polling");
      try {
        const result = await api<{ messages: number; already_running: boolean }>("/poll", { method: "POST" });
        const arrivals = await api<NewMessageNotification[]>(
          `/notifications?since=${encodeURIComponent(loginBoundary)}`,
        );
        if (!active) return;
        setSession((current) => {
          if (!current) return current;
          const updated = {
            ...current,
            new_messages: mergeNotifications(current.new_messages, arrivals),
          };
          saveDashboardSession(updated);
          return updated;
        });
        setLastPollAt(new Date().toISOString());
        setPollState("active");
        window.dispatchEvent(new CustomEvent("dashboard-poll-complete", { detail: result }));
      } catch {
        if (active) setPollState("error");
      } finally {
        pollInFlight.current = false;
      }
    }

    void pollInbox();
    api<{ poll_interval_seconds: number }>("/dashboard-config")
      .then((config) => {
        if (!active) return;
        intervalMs = Math.max(10, config.poll_interval_seconds) * 1000;
        timer = window.setInterval(() => { void pollInbox(); }, intervalMs);
      })
      .catch(() => {
        if (active) timer = window.setInterval(() => { void pollInbox(); }, intervalMs);
      });

    const onVisibilityChange = () => {
      if (document.visibilityState === "visible") void pollInbox();
    };
    document.addEventListener("visibilitychange", onVisibilityChange);
    return () => {
      active = false;
      if (timer !== undefined) window.clearInterval(timer);
      document.removeEventListener("visibilitychange", onVisibilityChange);
    };
  }, [loggedIn, session?.logged_in_at]);

  function signOut() {
    logout();
    setLoggedIn(false);
    setSession(null);
    setPage("events");
  }

  function openTicket(ticketId: number) {
    setFocusedTicketId(ticketId);
    setPage("tickets");
  }

  if (checkingSession) return <Loading label="Checking your session…" />;
  if (!loggedIn) return <LoginPage onLogin={(data) => { setSession(data); setLoggedIn(true); }} />;

  const notifications = session?.new_messages ?? [];

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a className="brand" href="#activity" onClick={(event) => { event.preventDefault(); setPage("events"); }}>
          <span className="brand-mark">H<span>&amp;</span>P</span>
          <span className="brand-copy"><strong>Harbor &amp; Pine</strong><small>Support desk</small></span>
        </a>
        <p className="sidebar-label">WORKSPACE</p>
        <nav className="nav-list" aria-label="Dashboard pages">
          <NavButton page="events" active={page === "events"} onClick={setPage} icon="◷" />
          <NavButton page="tickets" active={page === "tickets"} onClick={setPage} icon="▤" />
          <NavButton page="knowledge" active={page === "knowledge"} onClick={setPage} icon="▧" />
          <NavButton page="notifications" active={page === "notifications"} onClick={setPage} icon="♧" count={notifications.length} />
        </nav>
        <div className="sidebar-bottom">
          <div className="database-status"><span className="status-dot" /><span><strong>Local database</strong><small>PostgreSQL</small></span></div>
          <button className="signout-button" onClick={signOut}>Sign out <span>↗</span></button>
        </div>
      </aside>

      <main className="workspace">
        <header className="topbar">
          <div className="breadcrumbs"><span>Workspace</span><span className="separator">/</span><strong>{pageNames[page]}</strong></div>
          <div className="topbar-right">
            <span className={`poll-indicator poll-${pollState}`}><i />{pollState === "polling" ? "Checking inbox" : pollState === "error" ? "Poll error" : pollState === "starting" ? "Starting auto-poll" : "Auto-poll active"}</span>
            {lastPollAt && <span className="last-poll">Last checked {new Date(lastPollAt).toLocaleTimeString()}</span>}
            <Button onClick={() => window.location.reload()}>Reload</Button>
          </div>
        </header>
        <div className="page-content">
          {page === "events" && <EventsPage />}
          {page === "tickets" && <TicketsPage initialTicketId={focusedTicketId} onTicketSelected={() => setFocusedTicketId(null)} />}
          {page === "knowledge" && <KnowledgeBasePage />}
          {page === "notifications" && <NotificationsPage messages={notifications} onOpenTicket={openTicket} />}
        </div>
      </main>
      {toast && <div className="toast" role="status">{toast}</div>}
    </div>
  );
}

function NavButton({
  page,
  active,
  onClick,
  icon,
  count = 0,
}: {
  page: Page;
  active: boolean;
  onClick: (page: Page) => void;
  icon: string;
  count?: number;
}) {
  return (
    <button className={`nav-item ${active ? "active" : ""}`} aria-current={active ? "page" : undefined} onClick={() => onClick(page)}>
      <span className="nav-icon">{icon}</span>{pageNames[page]}
      {count > 0 && <span className="nav-count new-count">{count}</span>}
    </button>
  );
}

function LoginPage({ onLogin }: { onLogin: (session: DashboardSession) => void }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    saveLogin(username.trim(), password);
    try {
      const data = await api<DashboardSession>("/login", { method: "POST" });
      saveDashboardSession(data);
      setPassword("");
      onLogin(data);
    } catch (reason) {
      logout();
      setError(reason instanceof Error ? "Wrong username or password." : "Could not sign in.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="login-screen">
      <form className="login-card" onSubmit={submit}>
        <span className="brand-mark login-mark">H<span>&amp;</span>P</span>
        <p className="eyebrow">HARBOR &amp; PINE</p>
        <h1>Support desk</h1>
        <p className="login-description">Sign in to view your local support workspace.</p>
        <p className="login-auto-poll">While you are signed in, the dashboard checks Gmail automatically. New emails may be classified and receive automatic replies.</p>
        <label htmlFor="username">Username</label>
        <input id="username" autoComplete="username" value={username} required onChange={(event) => setUsername(event.target.value)} />
        <label htmlFor="password">Password</label>
        <input id="password" type="password" autoComplete="current-password" value={password} required onChange={(event) => setPassword(event.target.value)} />
        {error && <p className="login-error" role="alert">{error}</p>}
        <Button type="submit" variant="primary" disabled={busy}>{busy ? "Signing in…" : "Sign in →"}</Button>
      </form>
    </main>
  );
}

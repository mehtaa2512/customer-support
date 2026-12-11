import { useEffect, useState } from "react";
import { EventsPage } from "@/pages/events";
import { KnowledgeBasePage } from "@/pages/knowledge-base";
import { TicketsPage } from "@/pages/tickets";
import { api, isLoggedIn, logout, saveLogin } from "@/lib/api";
import { Button, Loading } from "@/components/ui";

type Page = "events" | "tickets" | "knowledge";
const pageNames: Record<Page, string> = {
  events: "Activity",
  tickets: "Tickets",
  knowledge: "Knowledge base",
};

export default function App() {
  const [loggedIn, setLoggedIn] = useState(isLoggedIn());
  const [checkingSession, setCheckingSession] = useState(isLoggedIn());
  const [page, setPage] = useState<Page>("events");
  const [toast, setToast] = useState("");

  useEffect(() => {
    function onLogout() { setLoggedIn(false); setCheckingSession(false); }
    function onToast(event: Event) {
      const message = (event as CustomEvent<string>).detail;
      setToast(message);
      window.setTimeout(() => setToast(""), 4000);
    }
    window.addEventListener("dashboard-logout", onLogout);
    window.addEventListener("dashboard-toast", onToast);
    if (loggedIn) {
      api<{ ok: boolean }>("/login")
        .then(() => setCheckingSession(false))
        .catch(() => { setLoggedIn(false); setCheckingSession(false); });
    }
    return () => {
      window.removeEventListener("dashboard-logout", onLogout);
      window.removeEventListener("dashboard-toast", onToast);
    };
  // Session validation runs once when the app mounts.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function signOut() {
    logout();
    setLoggedIn(false);
    setPage("events");
  }

  if (checkingSession) return <Loading label="Checking your session…" />;
  if (!loggedIn) return <LoginPage onLogin={() => setLoggedIn(true)} />;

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
        </nav>
        <div className="sidebar-bottom">
          <div className="database-status"><span className="status-dot" /><span><strong>Local database</strong><small>PostgreSQL</small></span></div>
          <button className="signout-button" onClick={signOut}>Sign out <span>↗</span></button>
        </div>
      </aside>

      <main className="workspace">
        <header className="topbar">
          <div className="breadcrumbs"><span>Workspace</span><span className="separator">/</span><strong>{pageNames[page]}</strong></div>
          <div className="topbar-right"><span className="connected"><i /> Connected</span><Button onClick={() => window.location.reload()}>Reload</Button></div>
        </header>
        <div className="page-content">
          {page === "events" && <EventsPage />}
          {page === "tickets" && <TicketsPage />}
          {page === "knowledge" && <KnowledgeBasePage />}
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
}: {
  page: Page;
  active: boolean;
  onClick: (page: Page) => void;
  icon: string;
}) {
  return <button className={`nav-item ${active ? "active" : ""}`} aria-current={active ? "page" : undefined} onClick={() => onClick(page)}><span className="nav-icon">{icon}</span>{pageNames[page]}</button>;
}

function LoginPage({ onLogin }: { onLogin: () => void }) {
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
      await api<{ ok: boolean }>("/login");
      setPassword("");
      onLogin();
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

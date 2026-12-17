import { useEffect, useState } from "react";
import { Backtesting } from "../features/backtesting/Backtesting";
import { DiagnosticPanel } from "../features/diagnostics/DiagnosticPanel";
import { HealthCards } from "../features/health/HealthCards";
import { History } from "../features/history/History";
import { ImportJobMonitor } from "../features/imports/ImportJobMonitor";
import { SourceData } from "../features/source-data/SourceData";
import { Watchlist } from "../features/watchlist/Watchlist";
import { Dashboard } from "../features/dashboard/Dashboard";
import { Settings } from "../features/settings/Settings";
import { Terminal } from "../features/terminal/Terminal";
import type { components } from "../generated/api";
import { json } from "../shared/api";
import { date } from "../shared/formatting";

type Health = components["schemas"]["Health"];
type Links = components["schemas"]["Links"];
const HEALTH = "/api/v1/system/health";

const SOURCES = "/settings/sources";
const MONITOR = "/agents";
const WATCHLIST = "/watchlist";
const DASHBOARD = "/dashboard";
const SETTINGS = "/settings";
const CONFIGURATION = "/analysis/configuration";
const NEW_ANALYSIS = "/analysis/new";

function currentRoute() {
  const { pathname, search } = window.location;
  if (pathname === "/" || pathname === MONITOR) return MONITOR + search;
  if (pathname === WATCHLIST) return WATCHLIST;
  if (
    pathname === DASHBOARD ||
    pathname === SETTINGS ||
    pathname === CONFIGURATION ||
    pathname.startsWith("/analysis/")
  )
    return pathname;
  return pathname === "/backtesting" || pathname === SOURCES
    ? pathname
    : "/system";
}

export function AppShell() {
  const [route, setRoute] = useState(currentRoute),
    [collapsed, setCollapsed] = useState(
      () => localStorage.getItem("traiding.sidebar.collapsed") === "true",
    ),
    [health, setHealth] = useState<Health | null>(null),
    [api, setApi] = useState("checking"),
    [healthError, setHealthError] = useState(false),
    [links, setLinks] = useState<Links | null>(null),
    [refresh, setRefresh] = useState(0);
  const loadHealth = async () => {
    try {
      const value = await json<Health>(
        await fetch(HEALTH, { credentials: "same-origin" }),
      );
      setHealth(value);
      setApi(
        value.status === "UP"
          ? "healthy"
          : value.status === "DEGRADED"
            ? "degraded"
            : "unknown",
      );
      setHealthError(false);
    } catch {
      setApi("unknown");
      setHealthError(true);
    }
  };
  useEffect(() => {
    void loadHealth();
    const onPop = () => setRoute(currentRoute());
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);
  useEffect(() => {
    if (route === "/system" && refresh)
      void Promise.resolve(
        fetch("/api/v1/system/links", { credentials: "same-origin" }),
      )
        .then((response) =>
          response ? json<Links>(response) : Promise.reject(),
        )
        .then(setLinks)
        .catch(() => setLinks(null));
  }, [route, refresh]);
  const nav = (
    event: React.MouseEvent<HTMLAnchorElement>,
    destination: string,
  ) => {
    event.preventDefault();
    window.history.pushState({}, "", destination);
    setRoute(destination);
  };
  const [path, query] = route.split("?", 2);
  const monitorQuery = new URLSearchParams(query);
  const toggle = () => {
    const value = !collapsed;
    setCollapsed(value);
    localStorage.setItem("traiding.sidebar.collapsed", String(value));
  };
  return (
    <div className={`app-shell ${collapsed ? "sidebar-collapsed" : ""}`}>
      <header>
        <button
          aria-label={collapsed ? "Open navigation" : "Collapse navigation"}
          type="button"
          onClick={toggle}
        >
          <span className="menu-icon" aria-hidden="true">
            <i />
            <i />
            <i />
          </span>
        </button>
        <a
          className="brand"
          href={MONITOR}
          onClick={(event) => nav(event, MONITOR)}
        >
          <span className="sr-only">tr[A]d[I]ng</span>
          <span aria-hidden="true">
            <span className="brand-muted">tr</span>
            <span className="brand-accent">[A]</span>
            <span className="brand-muted">d</span>
            <span className="brand-accent">[I]</span>
            <span className="brand-muted">ng</span>
          </span>
        </a>
        <form
          className="header-search"
          onSubmit={(event) => {
            event.preventDefault();
            nav(
              event as unknown as React.MouseEvent<HTMLAnchorElement>,
              WATCHLIST,
            );
          }}
        >
          <label htmlFor="global-search">Szukaj instrumentu</label>
          <input id="global-search" placeholder="Ticker lub nazwa" />
          <span aria-hidden="true">⌕</span>
        </form>
        <a
          className="header-new-analysis"
          href={NEW_ANALYSIS}
          onClick={(event) => nav(event, NEW_ANALYSIS)}
        >
          + Nowa analiza
        </a>
        <span className="environment">Paper</span>
      </header>
      <aside aria-label="Main navigation">
        <div className="nav-section nav-primary">
          <span>Centrum operacyjne</span>
          <a
            aria-current={path === DASHBOARD ? "page" : undefined}
            className={path === DASHBOARD ? "active" : ""}
            href={DASHBOARD}
            onClick={(event) => nav(event, DASHBOARD)}
          >
            Pulpit
          </a>
          <a
            aria-current={path === WATCHLIST ? "page" : undefined}
            className={path === WATCHLIST ? "active" : ""}
            href={WATCHLIST}
            onClick={(event) => nav(event, WATCHLIST)}
          >
            Obserwowane
          </a>
          <a
            aria-current={path === SETTINGS ? "page" : undefined}
            className={path === SETTINGS ? "active" : ""}
            href={SETTINGS}
            onClick={(event) => nav(event, SETTINGS)}
          >
            Ustawienia
          </a>
          <a
            aria-current={path === CONFIGURATION ? "page" : undefined}
            className={path === CONFIGURATION ? "active" : ""}
            href={CONFIGURATION}
            onClick={(event) => nav(event, CONFIGURATION)}
          >
            Konfiguracja analizy
          </a>
        </div>
        <a
          aria-current={path === MONITOR ? "page" : undefined}
          className={path === MONITOR ? "active" : ""}
          href={MONITOR}
          onClick={(event) => nav(event, MONITOR)}
        >
          Monitoring zadań
        </a>
        <a
          className={route === "/system" ? "active" : ""}
          href="/system"
          onClick={(event) => nav(event, "/system")}
        >
          System diagnostics
        </a>
        <a
          className={route === "/backtesting" ? "active" : ""}
          href="/backtesting"
          onClick={(event) => nav(event, "/backtesting")}
        >
          Backtesting <small>Po MVP</small>
        </a>
        <a
          aria-current={route === SOURCES ? "page" : undefined}
          className={route === SOURCES ? "active" : ""}
          href={SOURCES}
          onClick={(event) => nav(event, SOURCES)}
        >
          Źródła danych
        </a>
      </aside>
      <main className={path === MONITOR ? "monitor-content" : undefined}>
        {route === DASHBOARD ? (
          <Dashboard />
        ) : route === WATCHLIST ? (
          <Watchlist />
        ) : route === SETTINGS ? (
          <Settings />
        ) : route === CONFIGURATION ? (
          <Settings mode="configuration" />
        ) : path === NEW_ANALYSIS ? (
          <ImportJobMonitor jobId={null} newTask="technical" />
        ) : path.startsWith("/analysis/") ? (
          <Terminal
            instrumentId={path.split("/")[2] ?? ""}
            ticker={new URLSearchParams(query).get("ticker") ?? "Instrument"}
          />
        ) : route === SOURCES ? (
          <SourceData />
        ) : route === "/backtesting" ? (
          <Backtesting />
        ) : path === MONITOR ? (
          <ImportJobMonitor
            jobId={monitorQuery.get("job")}
            newTask={monitorQuery.get("new")}
            instrumentId={monitorQuery.get("instrument")}
          />
        ) : (
          <>
            <div className="page-heading">
              <div>
                <p className="eyebrow">SYSTEM</p>
                <h1>System diagnostics</h1>
                <p className="muted">
                  Observe the application path with a deterministic diagnostic
                  job.
                </p>
              </div>
              <div className="heading-actions">
                <button
                  type="button"
                  className="secondary-action"
                  onClick={() => {
                    void loadHealth();
                    setRefresh((x) => x + 1);
                  }}
                >
                  Odśwież status
                </button>
                <span
                  aria-label={
                    healthError ? "API status unavailable" : `API status ${api}`
                  }
                  className={`api-state api-${api}`}
                  role="status"
                >
                  <span aria-hidden="true">●</span> API {api.toUpperCase()}
                </span>
              </div>
            </div>
            <HealthCards value={health} />
            <DiagnosticPanel refresh={() => setRefresh((x) => x + 1)} />
            <History
              links={links}
              refreshLinks={() => setRefresh((x) => x + 1)}
            />
          </>
        )}
      </main>
      <footer>
        v{health?.version ?? "0.1.0"} ·{" "}
        {health?.checked_at
          ? `Ostatni health check: ${date(health.checked_at)}`
          : "Health check nieznany"}
      </footer>
    </div>
  );
}

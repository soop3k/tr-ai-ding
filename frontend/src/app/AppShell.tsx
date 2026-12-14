import { useEffect, useState } from "react";
import { Backtesting } from "../features/backtesting/Backtesting";
import { DiagnosticPanel } from "../features/diagnostics/DiagnosticPanel";
import { HealthCards } from "../features/health/HealthCards";
import { History } from "../features/history/History";
import { ImportJobMonitor } from "../features/imports/ImportJobMonitor";
import { SourceData } from "../features/source-data/SourceData";
import type { components } from "../generated/api";
import { json } from "../shared/api";
import { date } from "../shared/formatting";

type Health = components["schemas"]["Health"];
type Links = components["schemas"]["Links"];
const HEALTH = "/api/v1/system/health";

const SOURCES = "/settings/sources";
const MONITOR = "/agents";

function currentRoute() {
  const { pathname, search } = window.location;
  if (pathname === "/" || pathname === MONITOR) return MONITOR + search;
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
          ☰
        </button>
        <a
          className="brand"
          href={MONITOR}
          onClick={(event) => nav(event, MONITOR)}
        >
          tr[A]d[I]ng
        </a>
        <span className="environment">Paper</span>
      </header>
      <aside aria-label="Main navigation">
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
        <div className="nav-section">
          <span>Centrum operacyjne</span>
          <button type="button" disabled>
            Dashboard <small>MVP-1</small>
          </button>
          <button type="button" disabled>
            Watchlist <small>MVP-1</small>
          </button>
        </div>
      </aside>
      <main className={path === MONITOR ? "monitor-content" : undefined}>
        {route === SOURCES ? (
          <SourceData />
        ) : route === "/backtesting" ? (
          <Backtesting />
        ) : path === MONITOR ? (
          <ImportJobMonitor
            jobId={monitorQuery.get("job")}
            newTask={monitorQuery.get("new")}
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

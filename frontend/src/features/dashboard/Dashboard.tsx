import { useEffect, useState } from "react";
import { StatusBadge } from "../../shared/StatusBadge";

type DashboardData = {
  observed: number;
  analyses_today: number;
  stale_data: number;
  ai_cost_today: string | null;
  observed_instruments: {
    id: string;
    ticker: string;
    name: string;
    price: string | null;
    currency: string | null;
    change_percent: string | null;
    stale: boolean | null;
    last_analysis: { status: string; created_at: string } | null;
  }[];
  active_jobs: { id: string; type: string; status: string; progress: number }[];
  recent_analyses: {
    id: string;
    ticker: string;
    status: string;
    created_at: string;
  }[];
  errors: {
    id: string;
    type: string;
    status: string;
    message: string | null;
  }[];
};

export function Dashboard() {
  const [data, setData] = useState<DashboardData | null>(null);
  const [error, setError] = useState(false);
  const load = async () => {
    try {
      const response = await fetch("/api/v1/dashboard", {
        credentials: "same-origin",
      });
      if (!response.ok) throw new Error();
      setData((await response.json()) as DashboardData);
      setError(false);
    } catch {
      setError(true);
    }
  };
  useEffect(() => {
    void load();
  }, []);
  return (
    <section className="workspace-page" aria-labelledby="dashboard-title">
      <div className="page-heading">
        <div>
          <p className="eyebrow">UI-01 · PULPIT</p>
          <h1 id="dashboard-title">Pulpit analityczny</h1>
          <p className="muted">
            Agregaty z zapisanych danych. Odświeżenie nie uruchamia importu ani
            analizy.
          </p>
        </div>
        <div className="heading-actions">
          <a className="primary-action" href="/analysis/new">
            Nowa analiza
          </a>
          <button
            type="button"
            className="secondary-action"
            onClick={() => void load()}
          >
            Odśwież
          </button>
        </div>
      </div>
      {error && (
        <p className="form-error" role="alert">
          Pulpit jest chwilowo niedostępny.
        </p>
      )}
      {!data && !error ? (
        <p role="status">Ładowanie pulpitu…</p>
      ) : (
        data && (
          <>
            <div className="kpi-grid">
              <article>
                <span>Obserwowane</span>
                <strong>{data.observed}</strong>
              </article>
              <article>
                <span>Analizy dziś</span>
                <strong>{data.analyses_today}</strong>
              </article>
              <article>
                <span>Nieaktualne dane</span>
                <strong>{data.stale_data}</strong>
              </article>
              <article>
                <span>Koszt AI dziś</span>
                <strong>{data.ai_cost_today ?? "N/D"}</strong>
              </article>
            </div>
            <div className="dashboard-grid">
              <article className="panel dashboard-observed">
                <div className="panel-heading">
                  <h2>Obserwowane instrumenty</h2>
                  <a className="text-link" href="/watchlist">
                    Wszystkie
                  </a>
                </div>
                {data.observed_instruments.length ? (
                  <div className="table-wrap compact-table">
                    <table>
                      <thead>
                        <tr>
                          <th>Instrument</th>
                          <th>Cena</th>
                          <th>Zmiana</th>
                          <th>Aktualność</th>
                          <th>Analiza</th>
                        </tr>
                      </thead>
                      <tbody>
                        {data.observed_instruments.map((item) => (
                          <tr key={item.id}>
                            <td>
                              <a
                                href={`/analysis/${item.id}?ticker=${encodeURIComponent(item.ticker)}`}
                              >
                                {item.ticker}
                              </a>
                              <small>{item.name}</small>
                            </td>
                            <td>
                              {item.price ?? "N/D"}
                              {item.price != null && item.currency
                                ? ` ${item.currency}`
                                : ""}
                            </td>
                            <td>
                              {item.change_percent == null
                                ? "N/D"
                                : `${Number(item.change_percent).toFixed(2)}%`}
                            </td>
                            <td>
                              {item.stale == null
                                ? "N/D"
                                : item.stale
                                  ? "Nieaktualne"
                                  : "Zapisane"}
                            </td>
                            <td>{item.last_analysis?.status ?? "Brak"}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <p className="muted">Brak obserwowanych instrumentów.</p>
                )}
              </article>
              <article className="panel dashboard-recent-analyses">
                <div className="panel-heading">
                  <h2>Ostatnie analizy</h2>
                  <a className="text-link" href="/agents">
                    Monitoring
                  </a>
                </div>
                {data.recent_analyses.length ? (
                  <ul>
                    {data.recent_analyses.map((item) => (
                      <li key={item.id}>
                        <span>
                          <strong>{item.ticker}</strong>
                          <small>Analiza techniczna</small>
                        </span>
                        <StatusBadge status={item.status} />
                        <time dateTime={item.created_at}>
                          {new Date(item.created_at).toLocaleString()}
                        </time>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="muted">Brak analiz.</p>
                )}
              </article>
              <article className="panel">
                <h2>Aktywne zadania</h2>
                {data.active_jobs.length ? (
                  <ul>
                    {data.active_jobs.map((job) => (
                      <li key={job.id}>
                        <strong>{job.type}</strong> · {job.status} ·{" "}
                        {job.progress}%
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="muted">Brak aktywnych zadań.</p>
                )}
              </article>
              <article className="panel">
                <h2>Błędy i ostrzeżenia</h2>
                {data.errors.length ? (
                  <ul>
                    {data.errors.map((job) => (
                      <li key={job.id}>
                        <strong>{job.type}</strong> ·{" "}
                        {job.message ?? job.status}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="muted">Brak błędów.</p>
                )}
              </article>
            </div>
          </>
        )
      )}
    </section>
  );
}

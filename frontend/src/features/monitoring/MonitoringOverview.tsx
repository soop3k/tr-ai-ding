import { useEffect, useState } from "react";
import type { components } from "../../generated/api";
import { BudgetDetails, usd } from "../analysis/BudgetDetails";
import { StatusBadge } from "../../shared/StatusBadge";
import { date } from "../../shared/formatting";
import { roles, stepLabel, unit } from "./monitoringLabels";
import { useMonitorRead } from "./useMonitorRead";

type Statistics = components["schemas"]["JobStatistics"];
type Budget = components["schemas"]["LLMBudget"];
type Jobs = components["schemas"]["JobPage"];
type Role = components["schemas"]["AIRole"];

const day = 86_400_000;

function period(days: number, anchor: string) {
  const end = new Date(Date.parse(anchor) + day);
  return new URLSearchParams({
    from: new Date(end.getTime() - days * day).toISOString(),
    to: end.toISOString(),
    granularity: days === 1 ? "hour" : "day",
  });
}

function Trend({
  name,
  values,
  show,
}: {
  name: string;
  values: [string, number | null][];
  show: (value: number | null) => string;
}) {
  const known = values.flatMap(([, value]) =>
    value !== null && Number.isFinite(value) ? [value] : [],
  );
  const peak = Math.max(0, ...known);
  return (
    <figure className="monitor-trend">
      <figcaption>{name}</figcaption>
      {!known.length ? (
        <p className="muted">Brak pomiarów w tym okresie.</p>
      ) : (
        <>
          <div className="monitor-bars" aria-hidden="true">
            {values.map(([bucket, value]) => (
              <span className="monitor-bar-cell" key={bucket}>
                {value !== null && Number.isFinite(value) && (
                  <meter min={0} max={peak || 1} value={value} />
                )}
              </span>
            ))}
          </div>
          <details>
            <summary>Dane trendu: {name}</summary>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th scope="col">Okres (UTC)</th>
                    <th scope="col">Wartość</th>
                  </tr>
                </thead>
                <tbody>
                  {values.map(([bucket, value]) => (
                    <tr key={bucket}>
                      <th scope="row">
                        {bucket.replace("T", " ").replace(/:00Z$/, " UTC")}
                      </th>
                      <td>{show(value)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
        </>
      )}
    </figure>
  );
}

export function MonitoringOverview() {
  const [days, setDays] = useState(7);
  const [agent, setAgent] = useState<Role | "">("");
  const [model, setModel] = useState("");
  const [applied, setApplied] = useState({ days: 7, agent: "", model: "" });
  const [today, setToday] = useState(() =>
    new Date().toISOString().slice(0, 10),
  );
  useEffect(() => {
    const updateDay = () => setToday(new Date().toISOString().slice(0, 10));
    const timer = setInterval(updateDay, 30_000);
    window.addEventListener("focus", updateDay);
    document.addEventListener("visibilitychange", updateDay);
    return () => {
      clearInterval(timer);
      window.removeEventListener("focus", updateDay);
      document.removeEventListener("visibilitychange", updateDay);
    };
  }, []);
  const params = period(applied.days, today);
  if (applied.agent) params.set("agent", applied.agent);
  if (applied.model) params.set("model", applied.model);
  const query = params.toString();
  const stats = useMonitorRead<Statistics>(
    `/api/v1/system/jobs/statistics?${query}`,
    30_000,
  );
  const budget = useMonitorRead<Budget>("/api/v1/llm/budget", 30_000);
  const active = useMonitorRead<Jobs>(
    "/api/v1/system/jobs?status=RUNNING&page_size=8",
    10_000,
  );
  const data = stats.data;

  function apply(event: React.FormEvent) {
    event.preventDefault();
    const next = { days, agent, model: model.trim() };
    if (JSON.stringify(next) === JSON.stringify(applied)) stats.refresh();
    else setApplied(next);
  }

  return (
    <section
      className="diagnostic-panel monitor-overview"
      aria-labelledby="monitor-kpi-title"
    >
      <div className="panel-heading">
        <h2 id="monitor-kpi-title">Stan wykonania i koszty</h2>
        <button
          type="button"
          className="secondary-action"
          onClick={() => {
            stats.refresh();
            budget.refresh();
            active.refresh();
          }}
        >
          Odśwież monitoring
        </button>
      </div>
      <dl className="monitor-kpis">
        <div>
          <dt>Aktywne zadania</dt>
          <dd>{active.data?.count ?? "—"}</dd>
        </div>
        <div>
          <dt>Zakończone w okresie</dt>
          <dd>{data?.status_counts.COMPLETED ?? "—"}</dd>
        </div>
        <div>
          <dt>Błędy w okresie</dt>
          <dd>{data?.status_counts.FAILED ?? "—"}</dd>
        </div>
        <div>
          <dt>Ponowienia w okresie</dt>
          <dd>{data?.retry_count ?? "—"}</dd>
        </div>
        <div>
          <dt>Koszt dziś</dt>
          <dd>{usd(budget.data?.daily.spent_usd)}</dd>
        </div>
      </dl>
      {budget.data && <BudgetDetails budget={budget.data} />}
      {budget.error && (
        <p className="muted" role="status">
          {budget.data
            ? "Dane budżetu mogą być nieaktualne."
            : "Budżet chwilowo niedostępny."}
        </p>
      )}
      <section aria-label="Aktywne procesy">
        <h3>Aktywne procesy</h3>
        {active.loading && <p role="status">Ładowanie aktywnych procesów…</p>}
        {active.error && (
          <p className="muted" role="status">
            {active.data
              ? `Lista może być nieaktualna · ${date(active.updated)}.`
              : "Nie można pobrać aktywnych procesów."}
          </p>
        )}
        {active.data?.results.length === 0 && (
          <p className="empty-state">Brak aktywnych procesów.</p>
        )}
        {!!active.data?.results.length && (
          <ul className="monitor-active-list">
            {active.data.results.map((job) => (
              <li key={job.id}>
                <a
                  className="text-link"
                  href={`/agents?job=${encodeURIComponent(job.id)}`}
                >
                  {job.instrument
                    ? `${job.instrument.ticker} · ${job.instrument.exchange}`
                    : job.job_type}{" "}
                  · {job.id.slice(0, 8)}
                </a>
                <StatusBadge status={job.status} />
                <span>{job.progress}%</span>
              </li>
            ))}
          </ul>
        )}
        {active.data && active.data.count > active.data.results.length && (
          <p className="muted">
            Pozostałe aktywne zadania znajdziesz w historii.
          </p>
        )}
      </section>

      <section aria-label="Statystyki wykonania">
        <h3>Statystyki wykonania</h3>
        <form className="filter-row" onSubmit={apply}>
          <label>
            Okres statystyk{" "}
            <select
              value={days}
              onChange={(event) => setDays(Number(event.target.value))}
            >
              <option value="1">Dziś (UTC)</option>
              <option value="7">7 dni (UTC)</option>
              <option value="30">30 dni (UTC)</option>
            </select>
          </label>
          <label>
            Agent statystyk{" "}
            <select
              value={agent}
              onChange={(event) => {
                const value = event.target.value;
                setAgent(value in roles ? (value as Role) : "");
              }}
            >
              <option value="">Wszyscy</option>
              {Object.entries(roles).map(([key, label]) => (
                <option key={key} value={key}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <label>
            Model statystyk{" "}
            <input
              value={model}
              maxLength={128}
              onChange={(event) => setModel(event.target.value)}
            />
          </label>
          <button type="submit" className="secondary-action">
            Zastosuj okres i filtry
          </button>
        </form>
        {stats.loading && <p role="status">Ładowanie statystyk…</p>}
        {stats.error && (
          <p className="error-message" role="status">
            {data
              ? `Statystyki mogą być nieaktualne · ${date(stats.updated)}.`
              : "Nie można pobrać statystyk."}
          </p>
        )}
        {data && (
          <>
            <p className="muted">
              Zakres UTC: {data.from} – {data.to}. Ostatni odczyt:{" "}
              {date(stats.updated)}.
            </p>
            <dl className="details-list">
              <dt>Średni czas zadania</dt>
              <dd>{unit(data.average_duration_ms, "ms")}</dd>
              <dt>Anulowane zadania</dt>
              <dd>{data.status_counts.CANCELLED ?? "—"}</dd>
              <dt>Aktywne kroki agentów</dt>
              <dd>
                {Object.entries(roles)
                  .map(
                    ([key, label]) =>
                      `${label}: ${data.active_agents[key] ?? "—"}`,
                  )
                  .join(" · ")}
              </dd>
              <dt>Znany koszt w okresie</dt>
              <dd>{usd(data.usage.known_cost_usd)}</dd>
              <dt>Nierozliczone wywołania</dt>
              <dd>
                {data.usage.unknown_count} · rezerwa{" "}
                {usd(data.usage.unknown_hold_usd)}
              </dd>
              <dt>Zarezerwowane wywołania</dt>
              <dd>
                {data.usage.reserved_count} · {usd(data.usage.reserved_usd)}
              </dd>
            </dl>
            <div className="monitor-trends">
              <Trend
                name="Znany koszt"
                values={data.usage_timeline.map((row) => [
                  row.bucket,
                  row.known_cost_usd === null
                    ? null
                    : Number(row.known_cost_usd),
                ])}
                show={(value) => usd(value == null ? null : value.toFixed(12))}
              />
              <Trend
                name="Błędy"
                values={data.execution_timeline.map((row) => [
                  row.bucket,
                  row.failed,
                ])}
                show={(value) => unit(value, "zadań")}
              />
              <Trend
                name="Ponowienia"
                values={data.execution_timeline.map((row) => [
                  row.bucket,
                  row.retry_count,
                ])}
                show={(value) => unit(value, "prób")}
              />
              <Trend
                name="Średni czas"
                values={data.execution_timeline.map((row) => [
                  row.bucket,
                  row.average_duration_ms,
                ])}
                show={(value) => unit(value, "ms")}
              />
            </div>
            {data.usage_by_agent_model.length ? (
              <div className="table-wrap">
                <table>
                  <caption>Użycie według agenta i modelu</caption>
                  <thead>
                    <tr>
                      <th scope="col">Agent</th>
                      <th scope="col">Model</th>
                      <th scope="col">Wywołania</th>
                      <th scope="col">Tokeny (wej. / wyj.)</th>
                      <th scope="col">Znany koszt</th>
                      <th scope="col">Nierozliczone</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.usage_by_agent_model.map((row) => (
                      <tr
                        key={JSON.stringify([
                          row.step_key,
                          row.model,
                          row.actual_model,
                        ])}
                      >
                        <th scope="row">{stepLabel(row.step_key)}</th>
                        <td>{row.actual_model ?? row.model}</td>
                        <td>{row.calls}</td>
                        <td>
                          {row.prompt_tokens ?? "—"} /{" "}
                          {row.completion_tokens ?? "—"}
                        </td>
                        <td>{usd(row.known_cost_usd)}</td>
                        <td>
                          {row.unknown_count} · {usd(row.unknown_hold_usd)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="empty-state">
                Brak użycia modeli dla wybranych filtrów.
              </p>
            )}
            {data.usage_groups_truncated && (
              <p className="muted">
                Zawęź filtry, aby zobaczyć pozostałe grupy.
              </p>
            )}
          </>
        )}
      </section>
    </section>
  );
}

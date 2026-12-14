import { useState } from "react";
import type { components, operations } from "../../generated/api";
import { useMonitorRead } from "../monitoring/useMonitorRead";
import { roles } from "../monitoring/monitoringLabels";
import { date, jobStepLabel } from "../../shared/formatting";
import { StatusBadge } from "../../shared/StatusBadge";

type JobPage = components["schemas"]["JobPage"];
type Query = NonNullable<operations["listJobs"]["parameters"]["query"]>;
type Filters = {
  status: Query["status"] | "";
  type: Query["type"] | "";
  instrument: string;
  from: string;
  to: string;
  agent: Query["agent"] | "";
  model: string;
};
type Request = { filters: Filters; page: number; active: boolean };
const empty: Filters = {
  status: "",
  type: "",
  instrument: "",
  from: "",
  to: "",
  agent: "",
  model: "",
};
const jobTypes = [
  ["MARKET_IMPORT", "Import danych"],
  ["SOURCE_TEST", "Test źródła"],
  ["SYSTEM_DIAGNOSTIC", "Diagnostyka"],
  ["TECHNICAL_ANALYSIS", "Analiza techniczna"],
  ["AI_ANALYSIS", "Analiza AI"],
  ["FULL_ANALYSIS", "Pełna analiza"],
] as const satisfies readonly [Query["type"], string][];
const UUID = /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i;
const activeStatuses = [
  ["PENDING", "Oczekujące"],
  ["RUNNING", "W toku"],
  ["RETRYING", "Ponawiane"],
] as const satisfies readonly [Query["status"], string][];
const statuses = [
  ...activeStatuses,
  ["COMPLETED", "Zakończone"],
  ["FAILED", "Błędne"],
  ["INTERRUPTED", "Przerwane"],
  ["CANCELLED", "Anulowane"],
] as const satisfies readonly [Query["status"], string][];

export function ImportHistory() {
  const [draft, setDraft] = useState(empty);
  const [filterError, setFilterError] = useState<string | null>(null);
  const [request, setRequest] = useState<Request>({
    filters: empty,
    page: 1,
    active: true,
  });
  const params = new URLSearchParams({
    page: String(request.page),
    page_size: "20",
  });
  if (request.active) params.set("active", "true");
  const { status, type, instrument, from, to, agent, model } = request.filters;
  if (type) params.set("type", type);
  if (instrument) params.set("instrument", instrument);
  if (status) params.set("status", status);
  if (agent) params.set("agent", agent);
  if (model) params.set("model", model);
  if (from && to) {
    params.set("from", `${from}T00:00:00Z`);
    // The form's last day is inclusive; the server's instant is exclusive.
    params.set("to", new Date(Date.parse(to) + 86_400_000).toISOString());
  }
  const history = useMonitorRead<JobPage>(
    `/api/v1/system/jobs?${params}`,
    request.page === 1 ? (request.active ? 10_000 : 30_000) : undefined,
  );
  const page = history.data;

  function applyFilters(event: React.FormEvent) {
    event.preventDefault();
    const { from, to } = draft;
    const days = (Date.parse(to) - Date.parse(from)) / 86_400_000;
    const instrument = draft.instrument.trim();
    const error =
      instrument && !UUID.test(instrument)
        ? "ID instrumentu musi mieć format UUID."
        : (from || to) && !(days >= 0 && days < 366)
          ? "Podaj oba dni w poprawnej kolejności (maks. 366 dni)."
          : null;
    setFilterError(error);
    if (!error)
      setRequest({
        ...request,
        filters: { ...draft, instrument, model: draft.model.trim() },
        page: 1,
      });
  }

  const availableStatuses = request.active ? activeStatuses : statuses;

  function showScope(active: boolean) {
    if (active === request.active) return;
    const keepStatus = (status: Filters["status"]) =>
      !active || activeStatuses.some(([value]) => value === status)
        ? status
        : "";
    setDraft({ ...draft, status: keepStatus(draft.status) });
    setRequest({
      active,
      filters: {
        ...request.filters,
        status: keepStatus(request.filters.status),
      },
      page: 1,
    });
  }

  return (
    <section
      className="history-panel job-queue"
      aria-labelledby="import-history-title"
    >
      <div className="panel-heading">
        <h2 id="import-history-title">Kolejka zadań</h2>
        <button
          type="button"
          className="secondary-action"
          onClick={history.refresh}
        >
          Odśwież
        </button>
      </div>
      <div
        className="mode-picker job-queue-scope"
        role="group"
        aria-label="Zakres kolejki"
      >
        <button
          type="button"
          className={`mode-button${request.active ? " selected" : ""}`}
          aria-pressed={request.active}
          onClick={() => showScope(true)}
        >
          Aktywne
        </button>
        <button
          type="button"
          className={`mode-button${request.active ? "" : " selected"}`}
          aria-pressed={!request.active}
          onClick={() => showScope(false)}
        >
          Wszystkie
        </button>
        {history.updated && (
          <span className="muted">Ostatni odczyt {date(history.updated)}</span>
        )}
      </div>
      <form className="filter-row" onSubmit={applyFilters}>
        <label>
          Typ zadania{" "}
          <select
            value={draft.type}
            onChange={(event) => {
              const type = jobTypes.find(
                ([value]) => value === event.target.value,
              );
              setDraft({ ...draft, type: type?.[0] ?? "" });
            }}
          >
            <option value="">Wszystkie</option>
            {jobTypes.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <label>
          ID instrumentu{" "}
          <input
            value={draft.instrument}
            maxLength={36}
            placeholder="UUID"
            onChange={(event) =>
              setDraft({ ...draft, instrument: event.target.value })
            }
          />
        </label>
        <label>
          Status{" "}
          <select
            value={draft.status}
            onChange={(event) => {
              const selected = availableStatuses.find(
                ([value]) => value === event.target.value,
              );
              setDraft({ ...draft, status: selected?.[0] ?? "" });
            }}
          >
            <option value="">Wszystkie</option>
            {availableStatuses.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <label>
          Od (UTC){" "}
          <input
            type="date"
            value={draft.from}
            max="9999-12-30"
            onChange={(event) =>
              setDraft({ ...draft, from: event.target.value })
            }
          />
        </label>
        <label>
          Do (UTC){" "}
          <input
            type="date"
            value={draft.to}
            max="9999-12-30"
            onChange={(event) => setDraft({ ...draft, to: event.target.value })}
          />
        </label>
        <label>
          Agent zadania{" "}
          <select
            value={draft.agent}
            onChange={(event) => {
              const value = event.target.value;
              setDraft({
                ...draft,
                agent: value in roles ? (value as keyof typeof roles) : "",
              });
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
          Model zadania{" "}
          <input
            value={draft.model}
            maxLength={128}
            onChange={(event) =>
              setDraft({ ...draft, model: event.target.value })
            }
          />
        </label>
        <button className="secondary-action" type="submit">
          Filtruj
        </button>
      </form>
      {filterError && <p role="alert">{filterError}</p>}
      {history.loading && <p role="status">Ładowanie zadań…</p>}
      {history.error && !page && (
        <div className="error-message" role="alert">
          Nie można odczytać zadań.{" "}
          <button type="button" onClick={history.refresh}>
            Ponów odczyt
          </button>
        </div>
      )}
      {history.error && page && (
        <p className="error-message" role="status">
          Nie udało się odświeżyć kolejki. Widoczne dane pochodzą z ostatniego
          odczytu.
        </p>
      )}
      {page?.results.length === 0 && (
        <p className="empty-state">
          {request.active
            ? "Brak pasujących aktywnych zadań."
            : "Brak pasujących zadań."}
        </p>
      )}
      {!!page?.results.length && (
        <div className="table-wrap">
          <table>
            <caption className="sr-only">Zadania</caption>
            <thead>
              <tr>
                <th scope="col">ID zadania</th>
                <th scope="col">Typ</th>
                <th scope="col">Instrument</th>
                <th scope="col">Status</th>
                <th scope="col">Etap i postęp</th>
                <th scope="col">Aktualizacja</th>
              </tr>
            </thead>
            <tbody>
              {page.results.map((job) => (
                <tr key={job.id}>
                  <td>
                    <a
                      className="table-link"
                      aria-label={job.id}
                      title={job.id}
                      href={`/agents?job=${encodeURIComponent(job.id)}`}
                    >
                      {job.id.slice(0, 8)}
                    </a>
                  </td>
                  <td>
                    {jobTypes.find(([value]) => value === job.job_type)?.[1] ??
                      job.job_type}
                  </td>
                  <td>
                    {job.instrument
                      ? `${job.instrument.ticker} · ${job.instrument.exchange}`
                      : "—"}
                  </td>
                  <td>
                    <StatusBadge status={job.status} />
                  </td>
                  <td>
                    {job.current_step && (
                      <span className="job-queue-step">
                        {jobStepLabel(job.current_step)}
                      </span>
                    )}
                    <span>{job.progress}%</span>
                  </td>
                  <td>{date(job.updated_at ?? job.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {page && (page.count > 0 || page.previous) && (
        <div className="pagination">
          <span>
            Strona {request.page} · {page.count} zadań
          </span>
          <button
            type="button"
            className="secondary-action"
            disabled={!page.previous}
            onClick={() => setRequest({ ...request, page: request.page - 1 })}
          >
            Poprzednia
          </button>
          <button
            type="button"
            className="secondary-action"
            disabled={!page.next}
            onClick={() => setRequest({ ...request, page: request.page + 1 })}
          >
            Następna
          </button>
        </div>
      )}
    </section>
  );
}

import { useEffect, useState } from "react";
import type { components, operations } from "../../generated/api";
import { json } from "../../shared/api";
import { date } from "../../shared/formatting";
import { StatusBadge } from "../../shared/StatusBadge";

type JobPage = components["schemas"]["JobPage"];
type Query = NonNullable<operations["listJobs"]["parameters"]["query"]>;
type Filters = {
  status: Query["status"] | "";
  type: Query["type"] | "";
  instrument: string;
  from: string;
  to: string;
};
type Request = { filters: Filters; page: number };
type State =
  | { request: Request; kind: "loaded"; page: JobPage }
  | { request: Request; kind: "error" };
const empty: Filters = {
  status: "",
  type: "MARKET_IMPORT",
  instrument: "",
  from: "",
  to: "",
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
const statuses = [
  ["PENDING", "Oczekujące"],
  ["RUNNING", "W toku"],
  ["RETRYING", "Ponawiane"],
  ["COMPLETED", "Zakończone"],
  ["FAILED", "Błędne"],
  ["INTERRUPTED", "Przerwane"],
  ["CANCELLED", "Anulowane"],
] as const satisfies readonly [Query["status"], string][];

export function ImportHistory() {
  const [draft, setDraft] = useState(empty);
  const [filterError, setFilterError] = useState<string | null>(null);
  const [request, setRequest] = useState<Request>({ filters: empty, page: 1 });
  const [state, setState] = useState<State | null>(null);
  const current = state?.request === request ? state : null;
  const page = current?.kind === "loaded" ? current.page : null;

  useEffect(() => {
    const controller = new AbortController();
    const params = new URLSearchParams({
      page: String(request.page),
      page_size: "20",
    });
    const { status, type, instrument, from, to } = request.filters;
    if (type) params.set("type", type);
    if (instrument) params.set("instrument", instrument);
    if (status) params.set("status", status);
    if (from && to) {
      params.set("from", `${from}T00:00:00Z`);
      // The form's last day is inclusive; the server's instant is exclusive.
      params.set("to", new Date(Date.parse(to) + 86_400_000).toISOString());
    }
    void (async () => {
      try {
        const response = await fetch(`/api/v1/system/jobs?${params}`, {
          credentials: "same-origin",
          signal: AbortSignal.any([
            controller.signal,
            AbortSignal.timeout(15000),
          ]),
        });
        const page = await json<JobPage>(response);
        if (!controller.signal.aborted)
          setState({ request, kind: "loaded", page });
      } catch {
        if (!controller.signal.aborted) setState({ request, kind: "error" });
      }
    })();
    return () => controller.abort();
  }, [request]);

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
    if (!error) setRequest({ filters: { ...draft, instrument }, page: 1 });
  }

  return (
    <section className="history-panel" aria-labelledby="import-history-title">
      <div className="panel-heading">
        <h2 id="import-history-title">Historia zadań</h2>
        <button
          type="button"
          className="secondary-action"
          disabled={!current}
          onClick={() => setRequest({ ...request })}
        >
          Odśwież historię
        </button>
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
              const selected = statuses.find(
                ([value]) => value === event.target.value,
              );
              setDraft({ ...draft, status: selected?.[0] ?? "" });
            }}
          >
            <option value="">Wszystkie</option>
            {statuses.map(([value, label]) => (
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
        <button className="secondary-action" type="submit">
          Filtruj
        </button>
      </form>
      {filterError && <p role="alert">{filterError}</p>}
      {!current && <p role="status">Ładowanie historii importów…</p>}
      {current?.kind === "error" && (
        <div className="error-message" role="alert">
          Nie można pobrać historii importów.{" "}
          <button type="button" onClick={() => setRequest({ ...request })}>
            Ponów odczyt
          </button>
        </div>
      )}
      {page?.results.length === 0 && (
        <p className="empty-state">
          {request.filters.type === "MARKET_IMPORT"
            ? "Brak pasujących importów."
            : "Brak pasujących zadań."}
        </p>
      )}
      {!!page?.results.length && (
        <div className="table-wrap">
          <table>
            <caption className="sr-only">Zapisane zadania</caption>
            <thead>
              <tr>
                <th scope="col">ID zadania</th>
                <th scope="col">Typ</th>
                <th scope="col">Instrument</th>
                <th scope="col">Status</th>
                <th scope="col">Postęp</th>
                <th scope="col">Utworzono</th>
              </tr>
            </thead>
            <tbody>
              {page.results.map((job) => (
                <tr key={job.id}>
                  <td>
                    <a
                      className="table-link"
                      href={`/agents?job=${encodeURIComponent(job.id)}`}
                    >
                      {job.id}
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
                  <td>{job.progress}%</td>
                  <td>{date(job.created_at)}</td>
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

import { useEffect, useState } from "react";
import type { components, operations } from "../../generated/marketApi";
import { json } from "../../shared/api";
import { date } from "../../shared/formatting";
import { StatusBadge } from "../../shared/StatusBadge";

type JobPage = components["schemas"]["JobPage"];
type Query = NonNullable<operations["listJobs"]["parameters"]["query"]>;
type Filters = { status: Query["status"] | ""; from: string; to: string };
type Request = { filters: Filters; page: number };
type State =
  | { request: Request; kind: "loaded"; page: JobPage }
  | { request: Request; kind: "error" };
const empty: Filters = { status: "", from: "", to: "" };
const statuses = [
  ["PENDING", "Oczekujące"],
  ["RUNNING", "W toku"],
  ["RETRYING", "Ponawiane"],
  ["COMPLETED", "Zakończone"],
  ["FAILED", "Błędne"],
  ["INTERRUPTED", "Przerwane"],
] as const satisfies readonly [Query["status"], string][];

export function ImportHistory() {
  const [draft, setDraft] = useState(empty);
  const [invalidRange, setInvalidRange] = useState(false);
  const [request, setRequest] = useState<Request>({ filters: empty, page: 1 });
  const [state, setState] = useState<State | null>(null);
  const current = state?.request === request ? state : null;
  const page = current?.kind === "loaded" ? current.page : null;

  useEffect(() => {
    const controller = new AbortController();
    const params = new URLSearchParams({
      type: "MARKET_IMPORT",
      page: String(request.page),
      page_size: "20",
    });
    const { status, from, to } = request.filters;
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
          signal: controller.signal,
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
    const invalid = (from || to) && !(days >= 0 && days < 366);
    setInvalidRange(Boolean(invalid));
    if (!invalid) setRequest({ filters: draft, page: 1 });
  }

  return (
    <section className="history-panel" aria-labelledby="import-history-title">
      <div className="panel-heading">
        <h2 id="import-history-title">Historia importów</h2>
        <a className="text-link" href="/settings/sources">
          Uruchom import
        </a>
      </div>
      <form className="filter-row" onSubmit={applyFilters}>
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
      {invalidRange && (
        <p role="alert">
          Podaj oba dni w poprawnej kolejności (maks. 366 dni).
        </p>
      )}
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
        <p className="empty-state">Brak pasujących importów.</p>
      )}
      {!!page?.results.length && (
        <>
          <div className="table-wrap">
            <table>
              <caption className="sr-only">Zapisane zadania importu</caption>
              <thead>
                <tr>
                  <th scope="col">ID zadania</th>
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
        </>
      )}
    </section>
  );
}

import { useEffect, useRef, useState } from "react";
import type { components } from "../../generated/api";
import type { components as market } from "../../generated/marketApi";
import { json, mutate } from "../../shared/api";
import { date, makeIdempotencyKey, TERMINAL } from "../../shared/formatting";
import { StatusBadge as Badge } from "../../shared/StatusBadge";

type Job = components["schemas"]["Job"];
type Accepted = components["schemas"]["JobAccepted"];
type Links = components["schemas"]["Links"];
type Execution = components["schemas"]["Execution"];
type JobPage = market["schemas"]["JobPage"];
type JobSummary = market["schemas"]["JobSummary"];
type SelectedJob = Job | JobSummary;
type ExecutionPage = components["schemas"]["ExecutionPage"];

function id(job: SelectedJob) {
  return job.id;
}

export function History({
  links,
  refreshLinks,
}: {
  links: Links | null;
  refreshLinks: () => void;
}) {
  const [page, setPage] = useState<JobPage | null>(null),
    [filter, setFilter] = useState(""),
    [loading, setLoading] = useState(false),
    [error, setError] = useState<string | null>(null),
    [selectedStale, setSelectedStale] = useState(false),
    [selected, setSelected] = useState<SelectedJob | null>(null),
    [attempts, setAttempts] = useState<Execution[]>([]),
    [executionPage, setExecutionPage] = useState<ExecutionPage | null>(null),
    [retrying, setRetrying] = useState(false);
  const watch = useRef(0);
  const watchTimer = useRef<number | null>(null);
  const detailController = useRef<AbortController | null>(null);
  const executionPageController = useRef<AbortController | null>(null);
  useEffect(
    () => () => {
      watch.current++;
      if (watchTimer.current !== null) window.clearTimeout(watchTimer.current);
      detailController.current?.abort();
      executionPageController.current?.abort();
    },
    [],
  );
  const load = async (target: number | string = 1) => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams({ page: "1", page_size: "20" });
      if (typeof target === "number") {
        params.set("page", String(target));
        if (filter) params.set("status", filter);
      }
      const url =
        typeof target === "string" ? target : `/api/v1/system/jobs?${params}`;
      setPage(
        await json<JobPage>(
          await fetch(url, {
            credentials: "same-origin",
          }),
        ),
      );
    } catch {
      setError("Nie można pobrać historii zadań.");
    } finally {
      setLoading(false);
    }
  };
  const pollSelected = async (jobId: string, wait: number, token: number) => {
    if (token !== watch.current) return;
    try {
      const controller = new AbortController();
      detailController.current = controller;
      const [detail, executionPage] = await Promise.all([
        json<Job>(
          await fetch(`/api/v1/system/jobs/${jobId}`, {
            credentials: "same-origin",
            signal: controller.signal,
          }),
        ),
        json<ExecutionPage>(
          await fetch(
            `/api/v1/system/jobs/${jobId}/executions?page=1&page_size=20`,
            { credentials: "same-origin", signal: controller.signal },
          ),
        ),
      ]);
      if (token !== watch.current) return;
      setSelected(detail);
      setExecutionPage(executionPage);
      setAttempts(executionPage.results);
      setSelectedStale(false);
      if (!TERMINAL.includes(detail.status) && token === watch.current) {
        if (watchTimer.current !== null)
          window.clearTimeout(watchTimer.current);
        watchTimer.current = window.setTimeout(
          () => void pollSelected(jobId, Math.min(wait * 2, 4000), token),
          wait,
        );
      }
    } catch (pollError) {
      if (token !== watch.current || (pollError as Error).name === "AbortError")
        return;
      setSelectedStale(true);
      setError("Nie można odświeżyć zadania; pokazujemy ostatni stan.");
      if (watchTimer.current !== null) window.clearTimeout(watchTimer.current);
      watchTimer.current = window.setTimeout(
        () => void pollSelected(jobId, Math.min(wait * 2, 4000), token),
        wait,
      );
    }
  };
  const open = async (item: JobSummary) => {
    detailController.current?.abort();
    executionPageController.current?.abort();
    if (watchTimer.current !== null) window.clearTimeout(watchTimer.current);
    const token = ++watch.current;
    const jobId = id(item);
    setSelected(item);
    setSelectedStale(false);
    setAttempts([]);
    setExecutionPage(null);
    try {
      const controller = new AbortController();
      detailController.current = controller;
      const [detail, executionPage] = await Promise.all([
        json<Job>(
          await fetch(`/api/v1/system/jobs/${jobId}`, {
            credentials: "same-origin",
            signal: controller.signal,
          }),
        ),
        json<ExecutionPage>(
          await fetch(
            `/api/v1/system/jobs/${jobId}/executions?page=1&page_size=20`,
            { credentials: "same-origin", signal: controller.signal },
          ),
        ),
      ]);
      if (token !== watch.current) return;
      setSelected(detail);
      setExecutionPage(executionPage);
      setAttempts(executionPage.results);
      if (!TERMINAL.includes(detail.status))
        watchTimer.current = window.setTimeout(
          () => void pollSelected(jobId, 250, token),
          250,
        );
    } catch (openError) {
      if (token !== watch.current || (openError as Error).name === "AbortError")
        return;
      setSelectedStale(true);
      setError("Nie można pobrać szczegółów zadania.");
    }
  };
  const retry = async () => {
    if (
      !selected ||
      !("generation" in selected) ||
      retrying ||
      !window.confirm("Ponowić to zadanie diagnostyczne?")
    )
      return;
    const requestToken = watch.current;
    setRetrying(true);
    try {
      detailController.current?.abort();
      executionPageController.current?.abort();
      if (watchTimer.current !== null) window.clearTimeout(watchTimer.current);
      const next = await mutate<Accepted>(
        `/api/v1/system/jobs/${id(selected)}/retry`,
        makeIdempotencyKey(),
        {},
      );
      if (requestToken !== watch.current) return;
      const token = ++watch.current;
      setSelected({
        ...selected,
        status: next.status,
        generation: next.generation,
        error_code: null,
        error_message: null,
      });
      setSelectedStale(false);
      setError(null);
      watchTimer.current = window.setTimeout(
        () => void pollSelected(next.job_id, 250, token),
        250,
      );
    } catch (e) {
      if (requestToken !== watch.current) return;
      setError(e instanceof Error ? e.message : "Ponowienie nie powiodło się.");
    } finally {
      setRetrying(false);
    }
  };
  const loadExecutionPage = async (url: string) => {
    const token = watch.current;
    const controller = new AbortController();
    executionPageController.current?.abort();
    executionPageController.current = controller;
    try {
      const next = await json<ExecutionPage>(
        await fetch(url, {
          credentials: "same-origin",
          signal: controller.signal,
        }),
      );
      if (token !== watch.current) return;
      setExecutionPage(next);
      setAttempts(next.results);
    } catch (pageError) {
      if (token !== watch.current || (pageError as Error).name === "AbortError")
        return;
      setSelectedStale(true);
      setError("Nie można pobrać dalszej historii prób.");
    }
  };
  const closeSelected = () => {
    watch.current++;
    detailController.current?.abort();
    executionPageController.current?.abort();
    if (watchTimer.current !== null) window.clearTimeout(watchTimer.current);
    setSelected(null);
  };
  return (
    <section className="history-panel" aria-labelledby="history-title">
      <div className="panel-heading">
        <div>
          <p className="eyebrow">JOB REGISTRY</p>
          <h2 id="history-title">Historia diagnostyki</h2>
          <p className="muted">Ostatnie zadania i wszystkie próby wykonania.</p>
        </div>
        <div className="toolbar">
          <button
            type="button"
            className="secondary-action"
            onClick={() => void load()}
            disabled={loading}
          >
            {loading ? "Odświeżanie…" : "Odśwież historię"}
          </button>
          <button
            type="button"
            className="secondary-action"
            onClick={refreshLinks}
          >
            Narzędzia
          </button>
        </div>
      </div>
      <div className="filter-row">
        <label htmlFor="job-filter">Filtr statusu</label>
        <select
          id="job-filter"
          value={filter}
          onChange={(event) => {
            setFilter(event.target.value);
            setPage(null);
          }}
        >
          <option value="">Wszystkie</option>
          {[
            ["PENDING", "Oczekujące"],
            ["RUNNING", "W toku"],
            ["RETRYING", "Ponawiane"],
            ["COMPLETED", "Zakończone"],
            ["FAILED", "Błędne"],
            ["INTERRUPTED", "Przerwane"],
          ].map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
        <button
          type="button"
          className="secondary-action"
          onClick={() => void load()}
          disabled={loading}
        >
          Pobierz
        </button>
      </div>
      {error && (
        <div className="error-message" role="alert">
          {error}{" "}
          <button type="button" onClick={() => void load()}>
            Ponów
          </button>
        </div>
      )}
      {!page && !loading && !error && (
        <p className="empty-state">
          Brak załadowanej historii. Wybierz „Pobierz”.
        </p>
      )}
      {loading && (
        <div className="loading-state" role="status">
          Ładowanie historii…
        </div>
      )}
      {page && page.results.length === 0 && (
        <p className="empty-state">Brak zadań. Uruchom test komunikacji.</p>
      )}
      {page && page.results.length > 0 && (
        <div className="table-wrap">
          <table>
            <caption className="sr-only">
              Historia zadań diagnostycznych
            </caption>
            <thead>
              <tr>
                <th>ID</th>
                <th>Typ</th>
                <th>Status</th>
                <th>Postęp</th>
                <th>Próby</th>
                <th>Utworzono</th>
              </tr>
            </thead>
            <tbody>
              {page.results.map((item) => (
                <tr key={id(item)}>
                  <td>
                    <button
                      className="table-link"
                      type="button"
                      onClick={() => void open(item)}
                    >
                      {id(item)}
                    </button>
                  </td>
                  <td>{item.job_type}</td>
                  <td>
                    <Badge status={item.status} />
                  </td>
                  <td>{item.progress != null ? `${item.progress}%` : "—"}</td>
                  <td>{item.attempt_count ?? "—"}</td>
                  <td>{date(item.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {page && (
        <div className="pagination">
          <span>{page.count} zadań</span>
          <button
            type="button"
            className="secondary-action"
            disabled={!page.previous || loading}
            onClick={() => void load(page.previous ?? 1)}
          >
            Poprzednia
          </button>
          <button
            type="button"
            className="secondary-action"
            disabled={!page.next || loading}
            onClick={() => void load(page.next ?? 1)}
          >
            Następna
          </button>
        </div>
      )}
      {selected && (
        <div className="drawer-backdrop" onClick={closeSelected}>
          <aside
            className="drawer"
            aria-label="Szczegóły zadania"
            onClick={(event) => event.stopPropagation()}
          >
            <div className="panel-heading">
              <h2>Szczegóły zadania</h2>
              <button
                className="close-button"
                type="button"
                aria-label="Zamknij szczegóły"
                onClick={closeSelected}
              >
                ×
              </button>
            </div>
            <Badge status={selected.status} />
            {selectedStale && (
              <p className="stale-message">
                Szczegóły są nieaktualne. Ponawiamy odświeżanie…
              </p>
            )}
            <dl className="details-list">
              <dt>Job ID</dt>
              <dd>
                <code>{id(selected)}</code>
              </dd>
              <dt>Generacja / próby</dt>
              <dd>
                {"generation" in selected ? selected.generation : "—"} /{" "}
                {selected.attempt_count ?? "—"}
              </dd>
              <dt>Aktualny krok</dt>
              <dd>
                {"current_step" in selected
                  ? (selected.current_step ?? "—")
                  : "—"}
              </dd>
              <dt>Utworzono / zmieniono</dt>
              <dd>
                {date(selected.created_at)} / {date(selected.updated_at)}
              </dd>
            </dl>
            {"error_message" in selected && selected.error_message && (
              <div className="failure-block">
                <strong>{selected.error_code}</strong>
                <p>{selected.error_message}</p>
              </div>
            )}
            {"generation" in selected &&
              (selected.status === "FAILED" ||
                selected.status === "INTERRUPTED") && (
                <button
                  className="primary-action"
                  type="button"
                  onClick={() => void retry()}
                  disabled={retrying}
                >
                  {retrying ? "Ponawianie…" : "Ponów zadanie"}
                </button>
              )}
            <h3>Historia prób</h3>
            {attempts.length === 0 ? (
              <p className="muted">Brak danych prób.</p>
            ) : (
              <ul className="execution-list">
                {attempts.map((attempt) => (
                  <li key={attempt.id}>
                    <strong>#{attempt.attempt_number}</strong> {attempt.status}{" "}
                    · {attempt.trigger}
                    <small>
                      {date(attempt.started_at)} · {attempt.worker_id}
                    </small>
                    {attempt.trace_id && (
                      <div>
                        <code>{attempt.trace_id}</code>
                        {links?.jaeger ? (
                          <a
                            href={`${links.jaeger.replace(/\/$/, "")}/trace/${attempt.trace_id}`}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="text-link"
                          >
                            Pokaż trace
                          </a>
                        ) : (
                          <span className="muted">Trace niedostępny</span>
                        )}
                      </div>
                    )}
                  </li>
                ))}
              </ul>
            )}
            {executionPage &&
              (executionPage.previous || executionPage.next) && (
                <div className="pagination execution-pagination">
                  <button
                    type="button"
                    className="secondary-action"
                    disabled={!executionPage.previous}
                    onClick={() =>
                      executionPage.previous &&
                      void loadExecutionPage(executionPage.previous)
                    }
                  >
                    Nowsze próby
                  </button>
                  <button
                    type="button"
                    className="secondary-action"
                    disabled={!executionPage.next}
                    onClick={() =>
                      executionPage.next &&
                      void loadExecutionPage(executionPage.next)
                    }
                  >
                    Starsze próby
                  </button>
                </div>
              )}
          </aside>
        </div>
      )}
      {links && (
        <div className="links-panel">
          <h3>Narzędzia</h3>
          {(
            [
              ["grafana", "Grafana"],
              ["jaeger", "Jaeger"],
              ["kafka_ui", "Kafbat"],
              ["swagger", "Swagger"],
            ] as const
          ).map(([key, label]) =>
            links[key] ? (
              <a
                key={key}
                href={links[key] ?? "#"}
                target="_blank"
                rel="noopener noreferrer"
                className="tool-link"
              >
                {label}
              </a>
            ) : (
              <span className="tool-link disabled" key={key}>
                {label} niedostępne
              </span>
            ),
          )}
        </div>
      )}
    </section>
  );
}

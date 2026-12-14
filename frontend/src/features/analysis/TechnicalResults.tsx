import {
  type KeyboardEvent,
  type ReactNode,
  useEffect,
  useId,
  useState,
} from "react";
import type { components } from "../../generated/api";
import { json } from "../../shared/api";
import {
  IndicatorDetails,
  quality,
  SourceDetails,
} from "./TechnicalResultDetails";
import { TechnicalSummary } from "./TechnicalSummary";
import {
  type Job,
  type Run,
  type Snapshot,
  duration,
  numberText,
  numeric,
  readLatestSnapshot,
  snapshotCandle,
  string,
  utc,
  valueText,
} from "./technicalReportData";

const STATUSES: Record<Run["status"], string> = {
  PENDING: "Oczekuje",
  RUNNING: "W toku",
  COMPLETED: "Zakończono",
  INSUFFICIENT_DATA: "Za mało danych",
  FAILED: "Błąd obliczeń",
};

const TABS = [
  ["summary", "Podsumowanie"],
  ["indicators", "Wskaźniki"],
  ["source", "Dane źródłowe"],
  ["execution", "Wykonanie"],
] as const;
type Tab = (typeof TABS)[number][0];

export function TechnicalResults({
  run,
  snapshot,
  job,
  snapshotUnavailable = false,
  execution,
}: {
  run: Run;
  snapshot: Snapshot | null;
  job?: Job;
  snapshotUnavailable?: boolean;
  execution?: ReactNode;
}) {
  const [tab, setTab] = useState<Tab>("summary");
  const id = useId();
  const { candle, route } = snapshotCandle(snapshot);
  const currency = string(route.currency) ?? run.instrument?.currency;
  const symbol = run.instrument?.ticker || string(route.provider_symbol);
  const providerFeed = [string(route.provider), string(route.feed)]
    .filter(Boolean)
    .join(" · ");
  const qualityInfo = quality(snapshot);
  const close = numeric(candle.close);
  const lastCandle =
    string(route.close_time) ?? string(candle.open_time) ?? snapshot?.end_time;

  function moveTab(event: KeyboardEvent<HTMLButtonElement>, index: number) {
    const destinations: Record<string, number> = {
      ArrowLeft: (index + TABS.length - 1) % TABS.length,
      ArrowRight: (index + 1) % TABS.length,
      Home: 0,
      End: TABS.length - 1,
    };
    const next = destinations[event.key];
    if (next === undefined) return;
    event.preventDefault();
    setTab(TABS[next][0]);
    event.currentTarget.parentElement
      ?.querySelectorAll<HTMLButtonElement>("button")
      [next]?.focus();
  }

  return (
    <section className="technical-report" aria-label="Wynik analizy">
      <header className="report-header">
        <div className="report-heading">
          <div className="report-identity">
            <h3>Wynik analizy</h3>
            {(symbol ||
              run.instrument?.name ||
              run.instrument?.exchange ||
              currency) && (
              <div className="report-instrument">
                {symbol && <strong>{symbol}</strong>}
                {run.instrument?.name && run.instrument.name !== symbol && (
                  <span>{run.instrument.name}</span>
                )}
                {(run.instrument?.exchange || currency) && (
                  <span className="report-venue">
                    {[run.instrument?.exchange, currency]
                      .filter(Boolean)
                      .join(" · ")}
                  </span>
                )}
              </div>
            )}
          </div>
          <div className="report-quote">
            {close !== undefined && (
              <div className="report-close">
                <span>Zamknięcie ze snapshotu</span>
                <strong>
                  {valueText(close)}
                  {currency && <small>{currency}</small>}
                </strong>
              </div>
            )}
            <span className={`status-chip status-${run.status.toLowerCase()}`}>
              {STATUSES[run.status]}
            </span>
          </div>
        </div>
        {snapshot && (
          <ul className="report-context">
            <li>
              {snapshot.interval} · {numberText(snapshot.total, 0)} świec
            </li>
            {lastCandle && (
              <li>
                Ostatnia świeca{" "}
                <time dateTime={lastCandle}>{utc(lastCandle)} UTC</time>
              </li>
            )}
            {providerFeed && <li>{providerFeed}</li>}
            <li className={qualityInfo.stale ? "report-stale" : undefined}>
              {qualityInfo.label}
            </li>
          </ul>
        )}
      </header>

      <div
        className="report-tabs"
        role="tablist"
        aria-label="Raport analizy technicznej"
      >
        {TABS.map(([key, title], index) => (
          <button
            key={key}
            type="button"
            role="tab"
            id={`${id}-${key}`}
            aria-controls={`${id}-panel-${key}`}
            aria-selected={tab === key}
            tabIndex={tab === key ? 0 : -1}
            onClick={() => setTab(key)}
            onKeyDown={(event) => moveTab(event, index)}
          >
            {title}
          </button>
        ))}
      </div>

      {TABS.map(([key]) => (
        <div
          key={key}
          role="tabpanel"
          hidden={key !== tab}
          tabIndex={key === tab ? 0 : -1}
          id={`${id}-panel-${key}`}
          aria-labelledby={`${id}-${key}`}
        >
          {key === tab && key === "summary" && (
            <>
              {run.status === "INSUFFICIENT_DATA" && (
                <p className="error-message" role="status">
                  Za mało danych dla co najmniej jednego wskaźnika.
                </p>
              )}
              {run.status === "FAILED" && (
                <p className="error-message" role="status">
                  Obliczenia zakończyły się błędem.
                </p>
              )}
              {!run.results.length && (
                <p className="empty-state">Brak zapisanych wyników.</p>
              )}
              <TechnicalSummary
                results={run.results}
                currency={currency}
                close={close}
                volume={numeric(candle.volume)}
              />
            </>
          )}
          {key === tab && key === "indicators" && (
            <IndicatorDetails
              run={run}
              snapshot={snapshot}
              currency={currency}
            />
          )}
          {key === tab && key === "source" && (
            <SourceDetails
              run={run}
              snapshot={snapshot}
              snapshotUnavailable={snapshotUnavailable}
            />
          )}
          {key === tab && key === "execution" && (
            <section
              className="report-execution"
              aria-label="Szczegóły wykonania"
            >
              <dl className="report-meta">
                <div>
                  <dt>Środowisko</dt>
                  <dd>Python · 0 wywołań LLM</dd>
                </div>
                <div>
                  <dt>Status obliczeń</dt>
                  <dd>{STATUSES[run.status]}</dd>
                </div>
                <div>
                  <dt>Czas zadania</dt>
                  <dd>{duration(job)}</dd>
                </div>
                {job?.generation !== undefined && (
                  <div>
                    <dt>Generacja</dt>
                    <dd>{job.generation}</dd>
                  </div>
                )}
                {job?.attempt_count !== undefined && (
                  <div>
                    <dt>Próby</dt>
                    <dd>{job.attempt_count}</dd>
                  </div>
                )}
                {(run.finished_at ?? job?.finished_at) && (
                  <div>
                    <dt>Wykonano (UTC)</dt>
                    <dd>{utc(run.finished_at ?? job?.finished_at)}</dd>
                  </div>
                )}
                <div>
                  <dt>Zadanie</dt>
                  <dd>
                    <code>{run.job_id}</code>
                  </dd>
                </div>
              </dl>
              <div className="report-links">
                <a
                  className="text-link"
                  href={`/api/v1/analysis/runs/${run.id}`}
                  target="_blank"
                  rel="noreferrer"
                >
                  Otwórz zapisany wynik
                </a>
                <a
                  className="text-link"
                  href={`/api/v1/analysis/runs/${run.id}/snapshot`}
                  target="_blank"
                  rel="noreferrer"
                >
                  Otwórz snapshot
                </a>
              </div>
              {execution ?? (
                <a href={`/agents?job=${run.job_id}`} className="text-link">
                  Przejdź do kroków i prób zadania
                </a>
              )}
            </section>
          )}
        </div>
      ))}
    </section>
  );
}

export function SavedTechnicalResults({
  result,
  job,
  execution,
}: {
  result: components["schemas"]["TechnicalAnalysisJobResult"];
  job: Job;
  execution: ReactNode;
}) {
  const { analysis_run_id: runId, snapshot_id: snapshotId, outcome } = result;
  const jobId = job.id;
  const [run, setRun] = useState<Run | null>(null);
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [error, setError] = useState<"run" | "snapshot" | null>(null);
  const [revision, setRevision] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;

    void (async () => {
      let data: Run;
      try {
        data = await json<Run>(
          await fetch(`/api/v1/analysis/runs/${runId}`, {
            credentials: "same-origin",
            signal: AbortSignal.any([signal, AbortSignal.timeout(15000)]),
          }),
        );
        if (
          data.id !== runId ||
          data.job_id !== jobId ||
          data.snapshot_id !== snapshotId ||
          data.status !== outcome ||
          !Array.isArray(data.results)
        )
          throw new Error("Unconfirmed technical analysis");
        if (signal.aborted) return;
        setRun(data);
      } catch {
        if (!signal.aborted) setError("run");
        return;
      }

      try {
        const evidence = await readLatestSnapshot(data, signal);
        if (!signal.aborted) {
          setSnapshot(evidence);
          setError(null);
        }
      } catch {
        if (!signal.aborted) setError("snapshot");
      }
    })();
    return () => controller.abort();
  }, [runId, snapshotId, outcome, jobId, revision]);

  return (
    <>
      {error && (
        <p className="error-message" role="alert">
          {error === "run"
            ? "Nie udało się odczytać zapisanego wyniku analizy technicznej."
            : "Nie udało się odczytać danych wejściowych analizy."}{" "}
          <button
            type="button"
            onClick={() => setRevision((value) => value + 1)}
          >
            Ponów odczyt
          </button>
        </p>
      )}
      {!run && !error && (
        <p role="status">Ładowanie wyniku analizy technicznej…</p>
      )}
      {run && (
        <TechnicalResults
          run={run}
          snapshot={snapshot}
          job={job}
          snapshotUnavailable={error !== null}
          execution={execution}
        />
      )}
    </>
  );
}

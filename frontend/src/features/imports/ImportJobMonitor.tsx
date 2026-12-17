import { useEffect, useRef, useState } from "react";
import type { components } from "../../generated/api";
import { ApiError, json, mutate } from "../../shared/api";
import {
  jobStepLabel,
  makeIdempotencyKey,
  TERMINAL,
} from "../../shared/formatting";
import { StatusBadge } from "../../shared/StatusBadge";
import { ImportHistory } from "./ImportHistory";
import { AIAnalysisDetails } from "../analysis/AIAnalysisDetails";
import { AIRunPanel } from "../analysis/AIRunPanel";
import { TechnicalRunPanel } from "../analysis/TechnicalRunPanel";
import { SavedTechnicalResults } from "../analysis/TechnicalResults";
import { MarketImportForm } from "../sources/MarketImportForm";
import { JobStepMonitor, traceHref } from "../monitoring/JobStepMonitor";
import { MonitoringOverview } from "../monitoring/MonitoringOverview";

type Job = components["schemas"]["Job"];
type Accepted = components["schemas"]["JobAccepted"];
type MarketImport = components["schemas"]["MarketImport"];
type Links = components["schemas"]["Links"];
type Snapshot = {
  job: Job;
  result: MarketImport | null;
  routeUnavailable?: boolean;
};

const UUID = /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i;

async function read<T>(url: string, signal: AbortSignal) {
  return json<T>(
    await fetch(url, {
      credentials: "same-origin",
      signal: AbortSignal.any([signal, AbortSignal.timeout(15000)]),
    }),
  );
}

function Timestamp({ value }: { value: string | null }) {
  return value ? <time dateTime={value}>{value}</time> : "—";
}

function flag(value: boolean | null) {
  return value === null ? "Nieznane" : value ? "Tak" : "Nie";
}

function ImportResult({ result }: { result: MarketImport }) {
  const route = result.selected_route;
  return (
    <div className="result-block">
      <h2>Wynik importu</h2>
      <dl className="details-list">
        <dt>Nowe świece</dt>
        <dd>{result.inserted_count}</dd>
        <dt>Zmienione świece</dt>
        <dd>{result.updated_count}</dd>
        <dt>Brakujące świece</dt>
        <dd>
          {route.session_coverage === "unknown"
            ? "Nieznana"
            : result.missing_count}
        </dd>
        <dt>Dostawca</dt>
        <dd>{route.provider}</dd>
        <dt>Symbol dostawcy</dt>
        <dd>{route.provider_symbol ?? "—"}</dd>
        <dt>Feed</dt>
        <dd>{route.feed}</dd>
        {route.provider_venue && (
          <>
            <dt>Rynek dostawcy</dt>
            <dd>{route.provider_venue}</dd>
          </>
        )}
        {route.currency && (
          <>
            <dt>Waluta</dt>
            <dd>{route.currency}</dd>
          </>
        )}
        {route.timezone && (
          <>
            <dt>Strefa sesji</dt>
            <dd>{route.timezone}</dd>
          </>
        )}
        {route.session_coverage && (
          <>
            <dt>Pokrycie sesji</dt>
            <dd>
              {route.session_coverage === "verified"
                ? "Zweryfikowane"
                : "Nieznane"}
            </dd>
          </>
        )}
        <dt>Korekta</dt>
        <dd>{route.adjustment}</dd>
        <dt>Interwał</dt>
        <dd>{result.interval}</dd>
        <dt>Zakres żądany (UTC)</dt>
        <dd>
          <Timestamp value={result.requested_from} /> /{" "}
          <Timestamp value={result.requested_to} />
        </dd>
        <dt>Zakres zapisany (UTC)</dt>
        <dd>
          <Timestamp value={result.actual_from} /> /{" "}
          <Timestamp value={result.actual_to} />
        </dd>
        <dt>Pobrano (UTC)</dt>
        <dd>
          <Timestamp value={route.fetched_at} />
        </dd>
        <dt>Dane opóźnione</dt>
        <dd>{flag(route.delayed)}</dd>
        <dt>Dane nieaktualne</dt>
        <dd>{flag(route.stale)}</dd>
        <dt>Flagi jakości</dt>
        <dd>{result.quality_flags.join(", ") || "Brak"}</dd>
        <dt>Problemy</dt>
        <dd>{result.issues.join(", ") || "Brak"}</dd>
      </dl>
    </div>
  );
}

function RouteAttempts({ route }: { route: MarketImport["selected_route"] }) {
  if (!route.fallback_decisions?.length) return null;
  return (
    <div className="result-block">
      <h2>Próby trasowania</h2>
      <ul>
        {route.fallback_decisions.map(({ provider, error_code }, index) => (
          <li key={`${provider}:${error_code}:${index}`}>
            {provider}: {error_code}
          </li>
        ))}
      </ul>
    </div>
  );
}

function JobProgress({ jobId }: { jobId: string }) {
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [readError, setReadError] = useState<string | null>(null);
  const [retryError, setRetryError] = useState(false);
  const [retrying, setRetrying] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const [cancelPrompt, setCancelPrompt] = useState(false);
  const [cancelPending, setCancelPending] = useState(false);
  const [cancelError, setCancelError] = useState(false);
  const [showSteps, setShowSteps] = useState(false);
  const cancelKey = useRef<string | null>(null);
  const cancelInFlight = useRef(false);
  const [jaeger, setJaeger] = useState<string | null>(null);
  const retryKey = useRef<string | null>(null);
  const retryInFlight = useRef(false);

  useEffect(() => {
    const controller = new AbortController();
    void read<Links>("/api/v1/system/links", controller.signal)
      .then((links) => setJaeger(links.jaeger))
      .catch(() => undefined);
    return () => controller.abort();
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    let timer: ReturnType<typeof setTimeout>;
    let pending = false;
    let terminal = false;
    let retryDelay = 1000;
    const schedule = (wait: number) => {
      if (!document.hidden && !signal.aborted) {
        clearTimeout(timer);
        timer = setTimeout(() => void poll(), wait);
      }
    };
    const poll = async () => {
      if (pending || terminal || document.hidden || signal.aborted) return;
      clearTimeout(timer);
      pending = true;
      try {
        const job = await read<Job>(`/api/v1/system/jobs/${jobId}`, signal);
        if (signal.aborted) return;
        if (job.id !== jobId) {
          setSnapshot(null);
          setReadError("Otrzymano status innego zadania.");
          return;
        }
        setSnapshot({ job, result: null });
        if (job.status === "COMPLETED" && job.job_type === "MARKET_IMPORT") {
          if (!job.import_id || !UUID.test(job.import_id)) {
            setReadError("Brak identyfikatora wyniku importu.");
            return;
          }
          const result = await read<MarketImport>(
            `/api/v1/imports/${job.import_id}`,
            signal,
          );
          if (signal.aborted) return;
          if (
            result.job_id !== jobId ||
            result.id !== job.import_id ||
            result.status !== "COMPLETED"
          ) {
            throw new Error("Import status changed during the read");
          }
          setSnapshot({ job, result });
        }
        setReadError(null);
        terminal = TERMINAL.includes(job.status);
        retryDelay = 1000;
        if (!terminal) schedule(1000);
        if (
          job.job_type === "MARKET_IMPORT" &&
          (job.status === "FAILED" || job.status === "INTERRUPTED") &&
          job.import_id &&
          UUID.test(job.import_id)
        ) {
          try {
            const result = await read<MarketImport>(
              `/api/v1/imports/${job.import_id}`,
              signal,
            );
            if (
              !signal.aborted &&
              result.job_id === jobId &&
              result.id === job.import_id &&
              result.status === job.status
            )
              setSnapshot({ job, result });
          } catch {
            if (!signal.aborted)
              setSnapshot({ job, result: null, routeUnavailable: true });
          }
        }
      } catch (error) {
        if (signal.aborted) return;
        const missing = error instanceof ApiError && error.status === 404;
        setReadError(
          missing
            ? "Nie można odnaleźć zadania lub wyniku importu."
            : "Nie można pobrać aktualnego statusu lub wyniku importu.",
        );
        if (
          !missing &&
          !(error instanceof ApiError && [401, 403].includes(error.status ?? 0))
        ) {
          schedule(retryDelay);
          retryDelay = Math.min(retryDelay * 2, 15000);
        }
      } finally {
        pending = false;
      }
    };
    const wake = () => {
      if (document.hidden) clearTimeout(timer);
      else void poll();
    };
    window.addEventListener("focus", wake);
    document.addEventListener("visibilitychange", wake);
    void poll();
    return () => {
      controller.abort();
      clearTimeout(timer);
      window.removeEventListener("focus", wake);
      document.removeEventListener("visibilitychange", wake);
    };
  }, [jobId, refresh]);

  const retry = async () => {
    if (retryInFlight.current) return;
    retryInFlight.current = true;
    setRetrying(true);
    setRetryError(false);
    const key = retryKey.current ?? (retryKey.current = makeIdempotencyKey());
    try {
      await mutate<Accepted>(`/api/v1/system/jobs/${jobId}/retry`, key, {});
      retryKey.current = null;
      setSnapshot(null);
      setRefresh((value) => value + 1);
    } catch {
      setRetryError(true);
    } finally {
      retryInFlight.current = false;
      setRetrying(false);
    }
  };

  const cancel = async () => {
    if (cancelInFlight.current) return;
    cancelInFlight.current = true;
    setCancelPending(true);
    setCancelError(false);
    const key = cancelKey.current ?? (cancelKey.current = makeIdempotencyKey());
    try {
      await mutate<Accepted>(`/api/v1/system/jobs/${jobId}/cancel`, key, {});
      cancelKey.current = null;
      setCancelPrompt(false);
      setRefresh((value) => value + 1);
    } catch {
      setCancelError(true);
    } finally {
      cancelInFlight.current = false;
      setCancelPending(false);
    }
  };

  const job = snapshot?.job;
  const analysisKind =
    job?.job_type === "AI_ANALYSIS" || job?.job_type === "FULL_ANALYSIS"
      ? job.job_type
      : null;
  const runId = job?.analysis_run_id;
  const canCancel = !!job && !!analysisKind && !TERMINAL.includes(job.status);
  const analysisError = !analysisKind
    ? null
    : job?.error_code === "LLM_BUDGET_EXCEEDED"
      ? "Wyczerpano budżet AI. Nie wykonano kolejnego wywołania."
      : job?.error_code === "DATA_INSUFFICIENT"
        ? "Niewystarczające dane do analizy. Nie utworzono raportu."
        : "Nie ukończono analizy AI. Nie utworzono pełnego raportu.";
  const result = snapshot?.result;
  const failed = job?.status === "FAILED" || job?.status === "INTERRUPTED";
  const isImport = !job || job.job_type === "MARKET_IMPORT";
  const outcome = job?.result;
  const technicalCompleted =
    job?.job_type === "TECHNICAL_ANALYSIS" && job.status === "COMPLETED";
  const technicalResult =
    technicalCompleted &&
    outcome &&
    "analysis_run_id" in outcome &&
    UUID.test(outcome.analysis_run_id) &&
    UUID.test(outcome.snapshot_id)
      ? outcome
      : null;
  const probe =
    job?.job_type === "SOURCE_TEST" && outcome && "provider" in outcome
      ? outcome
      : null;
  const diagnostic =
    job?.job_type === "SYSTEM_DIAGNOSTIC" && outcome && "checksum" in outcome
      ? outcome
      : null;
  const trace = job?.trace_id;
  const href = trace ? traceHref(jaeger, trace) : null;

  if (job && technicalResult) {
    return (
      <>
        {readError && (
          <p className="error-message" role="alert">
            {readError}
          </p>
        )}
        <SavedTechnicalResults
          key={`${technicalResult.analysis_run_id}:${job.generation}`}
          result={technicalResult}
          job={job}
          execution={
            <>
              {href ? (
                <a
                  className="text-link"
                  href={href}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  Pokaż ślad
                </a>
              ) : trace ? (
                <code>{trace}</code>
              ) : null}
              <JobStepMonitor
                jobId={jobId}
                jaeger={jaeger}
                active={false}
                version={`${job.generation}:${job.attempt_count}:${job.status}`}
              />
            </>
          }
        />
      </>
    );
  }

  return (
    <section
      className="diagnostic-panel"
      aria-label={isImport ? "Status zadania importu" : "Status zadania"}
    >
      <div className="panel-heading">
        <code>{jobId}</code>
        {job && <StatusBadge status={job.status} />}
      </div>
      {readError ? (
        <div className="error-message" role="alert">
          {readError} {job && "Wyświetlane dane mogą być nieaktualne."}{" "}
          <button
            type="button"
            onClick={() => setRefresh((value) => value + 1)}
          >
            Ponów odczyt
          </button>
        </div>
      ) : !job ? (
        <p role="status">Ładowanie statusu importu…</p>
      ) : isImport && job.status === "COMPLETED" && !result ? (
        <p role="status">Ładowanie wyniku importu…</p>
      ) : null}
      {job && (
        <>
          <dl className="details-list">
            <dt>Generacja / próby</dt>
            <dd>
              {job.generation} / {job.attempt_count}
            </dd>
            {job.job_type === "TECHNICAL_ANALYSIS" && (
              <>
                <dt>Środowisko</dt>
                <dd>Python · 0 wywołań LLM</dd>
              </>
            )}
            <dt>Aktualny krok</dt>
            <dd>{job.current_step ? jobStepLabel(job.current_step) : "—"}</dd>
            <dt>{isImport ? "Postęp importu" : "Postęp zadania"}</dt>
            <dd>
              <progress
                aria-label={isImport ? "Postęp importu" : "Postęp zadania"}
                value={job.progress}
                max={100}
              />{" "}
              {job.progress}%
            </dd>
            <dt>Ślad</dt>
            <dd>
              {href ? (
                <a
                  className="text-link"
                  href={href}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  Pokaż ślad
                </a>
              ) : trace ? (
                <code>{trace}</code>
              ) : (
                "—"
              )}
            </dd>
          </dl>
          <details
            className="result-block"
            onToggle={(event) => {
              setShowSteps(event.currentTarget.open);
            }}
          >
            <summary>Kroki i próby zadania</summary>
            {showSteps && (
              <JobStepMonitor
                jobId={jobId}
                jaeger={jaeger}
                active={!TERMINAL.includes(job.status)}
                version={`${job.generation}:${job.attempt_count}:${job.status}`}
              />
            )}
          </details>
          {failed && (
            <div className="failure-block">
              <strong>
                {job.error_code ?? (isImport ? "IMPORT_FAILED" : "JOB_FAILED")}
              </strong>
              <p>
                {analysisError ??
                  job.error_message ??
                  "Zadanie nie zostało zakończone."}
              </p>
              {(isImport || analysisKind) && (
                <button
                  type="button"
                  className="primary-action"
                  disabled={retrying || !!readError}
                  onClick={() => void retry()}
                >
                  {retrying
                    ? "Ponawianie…"
                    : isImport
                      ? "Ponów import"
                      : "Ponów analizę"}
                </button>
              )}
            </div>
          )}
          {retryError && (
            <p className="error-message" role="alert">
              {isImport
                ? "Nie można ponowić importu. Spróbuj ponownie."
                : "Nie można ponowić analizy. Spróbuj ponownie."}
            </p>
          )}
          {canCancel &&
            (cancelPrompt ? (
              <div className="failure-block">
                <p>
                  Potwierdź anulowanie. Rozpoczęte wywołanie modelu może nadal
                  naliczyć koszt.
                </p>
                <button
                  type="button"
                  className="primary-action"
                  disabled={cancelPending || !!readError}
                  onClick={() => void cancel()}
                >
                  {cancelPending ? "Anulowanie…" : "Potwierdź anulowanie"}
                </button>{" "}
                <button
                  type="button"
                  className="secondary-action"
                  disabled={cancelPending}
                  onClick={() => setCancelPrompt(false)}
                >
                  Kontynuuj analizę
                </button>
              </div>
            ) : (
              <button
                type="button"
                className="secondary-action"
                disabled={!!readError}
                onClick={() => setCancelPrompt(true)}
              >
                Anuluj analizę
              </button>
            ))}
          {cancelError && (
            <p className="error-message" role="alert">
              Nie udało się potwierdzić anulowania. Ponów bez zmiany zadania.
            </p>
          )}
          {analysisKind && job.status === "CANCELLED" && (
            <p role="status">
              Analiza anulowana. Zarejestrowane koszty pozostają w
              rozliczeniach.
            </p>
          )}
          {analysisKind &&
            TERMINAL.includes(job.status) &&
            runId &&
            UUID.test(runId) && (
              <AIAnalysisDetails
                key={`${runId}:${job.generation}:${job.status}`}
                runId={runId}
                jobId={job.id}
                kind={analysisKind}
                status={job.status}
              />
            )}
          {analysisKind &&
            job.status === "COMPLETED" &&
            (!runId || !UUID.test(runId)) && (
              <p role="alert">Brak identyfikatora zapisanego raportu.</p>
            )}
          {technicalCompleted && !technicalResult && (
            <p role="alert">
              Brak odnośnika do zapisanego wyniku analizy technicznej.
            </p>
          )}
        </>
      )}
      {probe && (
        <div className="result-block">
          <h2>Wynik testu źródła</h2>
          <dl className="details-list">
            <dt>Dostawca</dt>
            <dd>{probe.provider}</dd>
            <dt>Feed</dt>
            <dd>{probe.feed}</dd>
            <dt>Instrument / interwał / korekta</dt>
            <dd>
              {probe.provider_symbol ?? "—"} / {probe.interval ?? "—"} /{" "}
              {probe.adjustment ?? "—"}
            </dd>
            {probe.provider_venue && (
              <>
                <dt>Rynek dostawcy</dt>
                <dd>{probe.provider_venue}</dd>
              </>
            )}
            <dt>Sprawdzono (UTC)</dt>
            <dd>
              <Timestamp value={probe.checked_at ?? null} />
            </dd>
          </dl>
          <p>Wynik testu dotyczy tylko sprawdzonego zakresu danych.</p>
        </div>
      )}
      {diagnostic && (
        <div className="result-block">
          <h2>Wynik diagnostyki</h2>
          <code>{diagnostic.checksum}</code>
        </div>
      )}
      {snapshot?.routeUnavailable && (
        <p className="muted">Nie można pobrać szczegółów trasy importu.</p>
      )}
      {result && result.status !== "COMPLETED" && (
        <p className="muted">
          Żądana trasa: {result.selected_route.provider} ·{" "}
          {result.selected_route.provider_symbol ?? "—"} ·{" "}
          {result.selected_route.provider_venue ?? "—"} ·{" "}
          {result.selected_route.feed} · {result.selected_route.adjustment}
        </p>
      )}
      {result && <RouteAttempts route={result.selected_route} />}
      {result?.status === "COMPLETED" && <ImportResult result={result} />}
    </section>
  );
}

const MANUAL_TASKS = [
  ["import", "Import danych"],
  ["technical", "Analiza techniczna"],
  ["ai", "Analiza AI lub pełna"],
] as const;

export function ImportJobMonitor({
  jobId,
  newTask = null,
  instrumentId = null,
}: {
  jobId: string | null;
  newTask?: string | null;
  instrumentId?: string | null;
}) {
  const [acceptedAnalysis, setAcceptedAnalysis] = useState<string | null>(null);
  return (
    <>
      <div className="page-heading">
        <h1>{!jobId && newTask ? "Nowe zadanie" : "Monitoring zadań"}</h1>
        {!jobId && !newTask && (
          <a
            className="secondary-action monitor-new-task"
            href="/agents?new=import"
          >
            Nowe zadanie
          </a>
        )}
      </div>
      {!jobId && newTask ? (
        <>
          <a className="text-link" href="/agents">
            Wróć do monitoringu zadań
          </a>
          <nav className="monitor-task-types" aria-label="Typ nowego zadania">
            {MANUAL_TASKS.map(([key, title]) => (
              <a
                key={key}
                className="secondary-action monitor-new-task"
                aria-current={newTask === key ? "page" : undefined}
                href={`/agents?new=${key}`}
              >
                {title}
              </a>
            ))}
          </nav>
          {newTask === "import" && <MarketImportForm />}
          {newTask === "technical" && (
            <TechnicalRunPanel initialInstrumentId={instrumentId} />
          )}
          {newTask === "ai" && (
            <>
              <AIRunPanel
                initialInstrumentId={instrumentId}
                onAccepted={setAcceptedAnalysis}
              />
              {acceptedAnalysis && (
                <JobProgress key={acceptedAnalysis} jobId={acceptedAnalysis} />
              )}
            </>
          )}
          {!MANUAL_TASKS.some(([key]) => key === newTask) && (
            <p role="alert">Nieprawidłowy typ zadania.</p>
          )}
        </>
      ) : !jobId ? (
        <>
          <ImportHistory />
          <MonitoringOverview />
        </>
      ) : UUID.test(jobId) ? (
        <>
          <a className="text-link" href="/agents">
            Wróć do monitoringu zadań
          </a>
          <JobProgress key={jobId.toLowerCase()} jobId={jobId.toLowerCase()} />
        </>
      ) : (
        <p role="alert">Nieprawidłowy identyfikator zadania.</p>
      )}
    </>
  );
}

import { useEffect, useRef, useState } from "react";
import type { components } from "../../generated/marketApi";
import { ApiError, json, mutate } from "../../shared/api";
import { makeIdempotencyKey, TERMINAL } from "../../shared/formatting";
import { StatusBadge } from "../../shared/StatusBadge";
import { ImportHistory } from "./ImportHistory";
import { TechnicalRunPanel } from "../analysis/TechnicalRunPanel";

type Job = components["schemas"]["Job"];
type Accepted = components["schemas"]["JobAccepted"];
type MarketImport = components["schemas"]["MarketImport"];
type Links = components["schemas"]["Links"];
type Snapshot = { job: Job; result: MarketImport | null };

const UUID = /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i;

async function read<T>(url: string, signal: AbortSignal) {
  return json<T>(await fetch(url, { credentials: "same-origin", signal }));
}

function traceHref(base: string | null, traceId: string): string | null {
  if (!base || !/^[a-f0-9]{32}$/i.test(traceId)) return null;
  try {
    const url = new URL(base, window.location.origin);
    if (!["http:", "https:"].includes(url.protocol)) return null;
    url.pathname = `${url.pathname.replace(/\/$/, "")}/trace/${traceId}`;
    url.search = "";
    url.hash = "";
    return url.href;
  } catch {
    return null;
  }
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
        <dd>{result.missing_count}</dd>
        <dt>Dostawca</dt>
        <dd>{route.provider}</dd>
        <dt>Symbol dostawcy</dt>
        <dd>{route.provider_symbol ?? "—"}</dd>
        <dt>Feed</dt>
        <dd>{route.feed}</dd>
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

function JobProgress({ jobId }: { jobId: string }) {
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [readError, setReadError] = useState<string | null>(null);
  const [retryError, setRetryError] = useState(false);
  const [retrying, setRetrying] = useState(false);
  const [refresh, setRefresh] = useState(0);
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
    const poll = async (wait: number) => {
      const schedule = () => {
        timer = setTimeout(() => void poll(Math.min(wait * 2, 4000)), wait);
      };
      try {
        const job = await read<Job>(`/api/v1/system/jobs/${jobId}`, signal);
        if (signal.aborted) return;
        if (job.job_type !== "MARKET_IMPORT" || job.id !== jobId) {
          setSnapshot(null);
          setReadError("To zadanie nie jest importem danych.");
          return;
        }
        setSnapshot({ job, result: null });
        if (job.status === "COMPLETED") {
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
        if (!TERMINAL.includes(job.status)) schedule();
      } catch (error) {
        if (signal.aborted) return;
        const missing = error instanceof ApiError && error.status === 404;
        setReadError(
          missing
            ? "Nie można odnaleźć zadania lub wyniku importu."
            : "Nie można pobrać aktualnego statusu lub wyniku importu.",
        );
        if (!missing) schedule();
      }
    };
    void poll(250);
    return () => {
      controller.abort();
      clearTimeout(timer);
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

  const job = snapshot?.job;
  const result = snapshot?.result;
  const failed = job?.status === "FAILED" || job?.status === "INTERRUPTED";
  const trace = job?.trace_id;
  const href = trace ? traceHref(jaeger, trace) : null;

  return (
    <section className="diagnostic-panel" aria-label="Status zadania importu">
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
      ) : job.status === "COMPLETED" && !result ? (
        <p role="status">Ładowanie wyniku importu…</p>
      ) : null}
      {job && (
        <>
          <dl className="details-list">
            <dt>Generacja / próby</dt>
            <dd>
              {job.generation} / {job.attempt_count}
            </dd>
            <dt>Aktualny krok</dt>
            <dd>{job.current_step ?? "—"}</dd>
            <dt>Postęp importu</dt>
            <dd>
              <progress
                aria-label="Postęp importu"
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
          {failed && (
            <div className="failure-block">
              <strong>{job.error_code ?? "IMPORT_FAILED"}</strong>
              <p>{job.error_message ?? "Import nie został zakończony."}</p>
              <button
                type="button"
                className="primary-action"
                disabled={retrying || !!readError}
                onClick={() => void retry()}
              >
                {retrying ? "Ponawianie…" : "Ponów import"}
              </button>
            </div>
          )}
          {retryError && (
            <p className="error-message" role="alert">
              Nie można ponowić importu. Spróbuj ponownie.
            </p>
          )}
        </>
      )}
      {result && <ImportResult result={result} />}
    </section>
  );
}

export function ImportJobMonitor({ jobId }: { jobId: string | null }) {
  return (
    <>
      <div className="page-heading">
        <div>
          <p className="eyebrow">DANE RYNKOWE</p>
          <h1>Monitoring importu</h1>
        </div>
      </div>
      {!jobId ? (
        <>
          <TechnicalRunPanel />
          <ImportHistory />
        </>
      ) : UUID.test(jobId) ? (
        <>
          <a className="text-link" href="/agents">
            Wróć do historii importów
          </a>
          <JobProgress key={jobId.toLowerCase()} jobId={jobId.toLowerCase()} />
        </>
      ) : (
        <p role="alert">Nieprawidłowy identyfikator zadania.</p>
      )}
    </>
  );
}

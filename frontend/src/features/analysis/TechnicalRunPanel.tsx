import { type FormEvent, useEffect, useRef, useState } from "react";
import type { components } from "../../generated/api";
import { ApiError, json, mutate } from "../../shared/api";
import {
  jobStepLabel,
  makeIdempotencyKey,
  TERMINAL,
} from "../../shared/formatting";
import { AnalysisInputs } from "./AnalysisInputs";
import { TechnicalResults } from "./TechnicalResults";
import { readLatestSnapshot } from "./technicalReportData";
import { InstrumentPicker } from "../sources/InstrumentPicker";

type Configuration = components["schemas"]["AnalysisConfiguration"];
type Request = components["schemas"]["TechnicalRunRequest"];
type Accepted = components["schemas"]["JobAccepted"];
type Run = components["schemas"]["AnalysisRun"];
type Snapshot = components["schemas"]["AnalysisSnapshot"];
type Job = {
  id: string;
  job_type: string;
  status: components["schemas"]["JobStatus"];
  progress: number;
  started_at: string | null;
  finished_at: string | null;
  attempt_count: number;
  generation?: number;
  current_step: string | null;
  error_code: string | null;
  error_message: string | null;
  result: {
    analysis_run_id?: string;
    result_url?: string;
    snapshot_url?: string;
  } | null;
};
const UUID = /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i;
const ACTIVE = new Set(["PENDING", "RUNNING", "RETRYING"]);

const TECHNICAL_FAILURES = new Map([
  [
    "TECHNICAL_INPUT_LIMIT_EXCEEDED",
    "Przekroczono limit zamkniętych świec. Wybierz krótszy zakres danych.",
  ],
  [
    "RATE_LIMITED",
    "Dostawca ograniczył liczbę zapytań. Spróbuj ponownie później.",
  ],
  ["PROVIDER_UNAVAILABLE", "Dostawca danych nie jest teraz dostępny."],
  [
    "AUTHENTICATION_FAILED",
    "Dostawca odrzucił uwierzytelnienie. Sprawdź konfigurację źródła.",
  ],
  [
    "DATA_INCOMPATIBLE",
    "W wybranym zakresie są niezgodne serie świec. Wybierz zakres z jedną serią.",
  ],
]);

function safeError(error: unknown) {
  if (error instanceof ApiError) {
    if (error.status === 401 || error.status === 403)
      return "Brak uprawnień do zlecania analizy.";
    if (error.status === 404) return "Nie znaleziono instrumentu lub zadania.";
    if (error.status === 409)
      return "To zlecenie koliduje z wcześniejszym żądaniem. Zmień parametry i spróbuj ponownie.";
    if (error.status === 429) return "Limit żądań. Spróbuj ponownie później.";
    if (error.status === 400)
      return "Parametry zostały odrzucone. Sprawdź wartości i konfigurację.";
  }
  return "Nie można pobrać danych. Zachowano poprzedni wynik; spróbuj ponownie.";
}

export function TechnicalRunPanel({
  initialInstrumentId = null,
}: {
  initialInstrumentId?: string | null;
}) {
  const [configuration, setConfiguration] = useState<Configuration | null>(
    null,
  );
  const [configError, setConfigError] = useState(false);
  const [instrument, setInstrument] = useState<string | null>(
    initialInstrumentId,
  );
  const [interval, setInterval] = useState<Request["interval"]>("1D");
  const [historyDays, setHistoryDays] = useState(90);
  const [selected, setSelected] = useState<
    Record<string, Record<string, number>>
  >({});
  const [jobId, setJobId] = useState<string | null>(null);
  const [job, setJob] = useState<Job | null>(null);
  const [run, setRun] = useState<Run | null>(null);
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [refresh, setRefresh] = useState(0);
  const [submitting, setSubmitting] = useState(false);
  const intent = useRef<{ key: string; fingerprint: string } | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    void fetch("/api/v1/analysis/configuration", {
      credentials: "same-origin",
      signal: controller.signal,
    })
      .then(json<Configuration>)
      .then((value) => {
        if (controller.signal.aborted) return;
        setConfiguration(value);
        setSelected(
          Object.fromEntries(
            Object.entries(value.indicators).map(([name, spec]) => [
              name,
              { ...spec.defaults },
            ]),
          ),
        );
        setConfigError(false);
      })
      .catch(() => {
        if (!controller.signal.aborted) setConfigError(true);
      });
    return () => controller.abort();
  }, [refresh]);

  useEffect(() => {
    if (!jobId) return;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    const poll = async (delay: number) => {
      try {
        const response = await fetch(`/api/v1/system/jobs/${jobId}`, {
          credentials: "same-origin",
          signal: controller.signal,
        });
        const value = await json<Job>(response);
        if (controller.signal.aborted) return;
        setJob(value);
        setError(null);
        const runId = value.result?.analysis_run_id;
        if (runId && UUID.test(runId)) {
          const result = await json<Run>(
            await fetch(`/api/v1/analysis/runs/${runId}`, {
              credentials: "same-origin",
              signal: controller.signal,
            }),
          );
          if (!controller.signal.aborted) setRun(result);
          const evidence = await readLatestSnapshot(result, controller.signal);
          if (!controller.signal.aborted) setSnapshot(evidence);
        }
        if (ACTIVE.has(value.status))
          timer = setTimeout(() => void poll(Math.min(delay * 2, 4000)), delay);
      } catch {
        if (!controller.signal.aborted) {
          setError(
            "Nie udało się odświeżyć statusu. Wyświetlane dane mogą być nieaktualne.",
          );
          timer = setTimeout(() => void poll(Math.min(delay * 2, 4000)), delay);
        }
      }
    };
    void poll(500);
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [jobId, refresh]);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (
      !instrument ||
      !configuration ||
      submitting ||
      !Object.keys(selected).length
    )
      return;
    const request: Request = {
      instrument_id: instrument,
      interval,
      history_days: historyDays,
      indicators: selected,
    };
    const fingerprint = JSON.stringify(request);
    if (intent.current?.fingerprint !== fingerprint)
      intent.current = { key: makeIdempotencyKey(), fingerprint };
    setSubmitting(true);
    setError(null);
    void mutate<Accepted>(
      "/api/v1/analysis/technical-runs",
      intent.current.key,
      request,
    )
      .then((accepted) => {
        if (!UUID.test(accepted.job_id))
          throw new Error("Nieprawidłowy identyfikator zadania");
        setJobId(accepted.job_id);
        setJob(null);
        setRun(null);
        setSnapshot(null);
        intent.current = null;
      })
      .catch((reason: unknown) => setError(safeError(reason)))
      .finally(() => setSubmitting(false));
  }

  const busy = submitting || Boolean(job && ACTIVE.has(job.status));
  return (
    <section
      className="diagnostic-panel"
      aria-labelledby="technical-run-heading"
    >
      <div className="panel-heading">
        <div>
          <p className="eyebrow">ANALIZA DETERMINISTYCZNA</p>
          <h2 id="technical-run-heading">Nowa analiza techniczna</h2>
        </div>
        {job && (
          <span
            className={`status-chip status-${job.status.toLowerCase()}`}
            role="status"
          >
            {job.status}
          </span>
        )}
      </div>
      <p className="muted">
        Analiza najpierw sprawdza zamknięte świece w wybranym zakresie i w razie
        potrzeby pobiera dane przed obliczeniem wskaźników.
      </p>
      {configError && (
        <div className="error-message" role="alert">
          Nie można pobrać konfiguracji wskaźników.{" "}
          <button type="button" onClick={() => setRefresh((x) => x + 1)}>
            Ponów odczyt
          </button>
        </div>
      )}
      {!configuration && !configError && (
        <p role="status">Ładowanie konfiguracji…</p>
      )}
      {instrument ? (
        <div className="selected-instrument" role="status">
          <strong>Wybrany instrument</strong>
          <code>{instrument}</code>
          <button
            type="button"
            className="link-button"
            onClick={() => setInstrument(null)}
          >
            Zmień instrument
          </button>
        </div>
      ) : (
        <InstrumentPicker
          available={Boolean(configuration) && !busy}
          onRegister={(id) => {
            setInstrument(id);
            setJobId(null);
            setJob(null);
            setRun(null);
          }}
        />
      )}
      <form onSubmit={submit} aria-busy={busy}>
        <AnalysisInputs
          configuration={configuration}
          disabled={busy}
          interval={interval}
          setInterval={setInterval}
          historyDays={historyDays}
          setHistoryDays={setHistoryDays}
          selected={selected}
          setSelected={setSelected}
        />
        <button
          className="primary-action"
          type="submit"
          disabled={
            !configuration ||
            !instrument ||
            !Object.keys(selected).length ||
            busy ||
            Boolean(jobId && job && !TERMINAL.includes(job.status))
          }
        >
          {submitting ? "Zlecanie…" : "Uruchom analizę"}
        </button>
      </form>
      {jobId && !run && (
        <div className="links-panel" aria-live="polite">
          {!job && <p role="status">Ładowanie statusu zadania…</p>}
          {job && (
            <>
              <p>
                Status: {job.status}
                {job.current_step ? ` · ${jobStepLabel(job.current_step)}` : ""}
                {ACTIVE.has(job.status) ? " · analiza w toku" : ""}
              </p>
              {job.status === "FAILED" || job.status === "INTERRUPTED" ? (
                <div className="failure-block">
                  <strong>{job.error_code ?? "ANALYSIS_FAILED"}</strong>
                  <p>
                    {TECHNICAL_FAILURES.get(job.error_code ?? "") ??
                      job.error_message ??
                      "Analiza nie została zakończona."}
                  </p>
                  <button
                    type="button"
                    className="secondary-action"
                    onClick={() => {
                      setJobId(null);
                      setJob(null);
                      setError(null);
                    }}
                  >
                    Skonfiguruj ponownie
                  </button>
                </div>
              ) : null}
            </>
          )}
        </div>
      )}
      {jobId && error && (
        <p className="error-message" role="alert">
          {error}{" "}
          <button type="button" onClick={() => setRefresh((x) => x + 1)}>
            Ponów odczyt
          </button>
        </p>
      )}
      {run && (
        <TechnicalResults
          key={run.id}
          run={run}
          snapshot={snapshot}
          job={job ?? undefined}
          snapshotUnavailable={!!error}
        />
      )}
    </section>
  );
}

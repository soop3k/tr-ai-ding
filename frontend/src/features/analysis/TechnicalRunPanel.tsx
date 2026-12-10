import { type FormEvent, useEffect, useRef, useState } from "react";
import type { components } from "../../generated/api";
import { ApiError, json, mutate } from "../../shared/api";
import { makeIdempotencyKey, TERMINAL } from "../../shared/formatting";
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
const INTERVALS = ["5m", "15m", "1h", "1D"] as const;
const ACTIVE = new Set(["PENDING", "RUNNING", "RETRYING"]);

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

function indicatorLabel(key: string) {
  return key.replace(/^(sma|ema)_(\d+)$/, "$1$2").toUpperCase();
}

function resultIndicatorLabel(key: string, period: number | undefined) {
  const preset = /^(sma|ema)_\d+$/.exec(key);
  return preset
    ? `${preset[1]}${period ?? ""}`.toUpperCase()
    : indicatorLabel(key);
}

function Scalar({ value }: { value: unknown }) {
  if (value === null || value === undefined) return <>—</>;
  if (
    typeof value === "string" ||
    typeof value === "number" ||
    typeof value === "boolean"
  )
    return <>{String(value)}</>;
  if (Array.isArray(value))
    return (
      <>
        {value.map((item, index) => (
          <span key={index}>
            {index > 0 ? ", " : ""}
            <Scalar value={item} />
          </span>
        ))}
      </>
    );
  return <code>{JSON.stringify(value)}</code>;
}

const RESULT_COMPONENT_LABELS = new Map([
  ["macd", "MACD"],
  ["signal", "Linia sygnału"],
  ["histogram", "Histogram"],
  ["support", "Wsparcie"],
  ["support_timestamp", "Czas ekstremum wsparcia"],
  ["resistance", "Opór"],
  ["resistance_timestamp", "Czas ekstremum oporu"],
]);

function ResultComponents({ value }: { value: unknown }) {
  if (value === null || typeof value !== "object" || Array.isArray(value))
    return <>—</>;

  const entries: [string, unknown][] = Object.entries(value);
  if (!entries.length) return <>—</>;

  return (
    <ul>
      {entries.map(([key, component]) => (
        <li key={key}>
          <strong>{RESULT_COMPONENT_LABELS.get(key) ?? key}</strong>:{" "}
          <span>
            <Scalar value={component} />
          </span>
        </li>
      ))}
    </ul>
  );
}

export function TechnicalRunPanel() {
  const [configuration, setConfiguration] = useState<Configuration | null>(
    null,
  );
  const [configError, setConfigError] = useState(false);
  const [instrument, setInstrument] = useState<string | null>(null);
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
          const evidence = await json<Snapshot>(
            await fetch(
              `/api/v1/analysis/runs/${runId}/snapshot?offset=0&limit=1`,
              { credentials: "same-origin", signal: controller.signal },
            ),
          );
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
  const maxInputCandles = configuration?.max_input_candles;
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
        Ręczne obliczenia wskaźników z zamkniętych świec. Wynik nie jest
        rekomendacją ani sygnałem kupna/sprzedaży.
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
      <InstrumentPicker
        available={Boolean(configuration) && !busy}
        onRegister={(id) => {
          setInstrument(id);
          setJobId(null);
          setJob(null);
          setRun(null);
        }}
      />
      <form onSubmit={submit} aria-busy={busy}>
        <fieldset
          className="technical-controls"
          disabled={!configuration || busy}
        >
          <legend className="label">Zakres danych</legend>
          <label>
            Interwał
            <select
              value={interval}
              onChange={(event) =>
                setInterval(event.target.value as Request["interval"])
              }
            >
              {INTERVALS.map((value) => (
                <option key={value}>{value}</option>
              ))}
            </select>
          </label>
          <label>
            Liczba dni
            <input
              type="number"
              min={1}
              max={366}
              value={historyDays}
              onChange={(event) =>
                setHistoryDays(
                  Math.max(1, Math.min(366, Number(event.target.value))),
                )
              }
            />
          </label>
          <p className="muted">
            Wykorzystywane są dostępne zamknięte świece. Braki w danych nie są
            uzupełniane; konfiguracja: {configuration?.config_version ?? "—"}.
          </p>
          {maxInputCandles !== undefined && (
            <p className="muted">
              Limit analizy: {maxInputCandles.toLocaleString("pl-PL")}{" "}
              zamkniętych świec. Przy większej liczbie świec wybierz krótszy
              zakres danych.
            </p>
          )}
        </fieldset>
        <fieldset
          className="indicator-controls"
          disabled={!configuration || busy}
        >
          <legend className="label">Wskaźniki i parametry</legend>
          {configuration &&
            Object.entries(configuration.indicators).map(([name, spec]) => {
              const checked = Object.hasOwn(selected, name);
              return (
                <div className="indicator-row" key={name}>
                  <label>
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={(event) =>
                        setSelected((value) => {
                          if (!event.target.checked) {
                            const next = { ...value };
                            delete next[name];
                            return next;
                          }
                          return { ...value, [name]: { ...spec.defaults } };
                        })
                      }
                    />{" "}
                    {indicatorLabel(name)}{" "}
                    <span className="muted">
                      ({spec.unit}; algorytm {spec.algorithm_version})
                    </span>
                  </label>
                  {checked && (
                    <div className="parameter-row">
                      {Object.entries(spec.parameters).map(
                        ([parameter, bound]) => (
                          <label key={parameter}>
                            {parameter}
                            <input
                              type="number"
                              min={bound.minimum}
                              max={bound.maximum}
                              step={1}
                              value={
                                selected[name]?.[parameter] ??
                                spec.defaults[parameter] ??
                                bound.minimum
                              }
                              onChange={(event) =>
                                setSelected((value) => ({
                                  ...value,
                                  [name]: {
                                    ...value[name],
                                    [parameter]: Number(event.target.value),
                                  },
                                }))
                              }
                            />
                          </label>
                        ),
                      )}
                    </div>
                  )}
                </div>
              );
            })}
        </fieldset>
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
      {jobId && (
        <div className="links-panel" aria-live="polite">
          <p>
            <strong>Zadanie:</strong> <code>{jobId}</code>
          </p>
          {!job && <p role="status">Ładowanie statusu zadania…</p>}
          {job && (
            <>
              <p>
                Status: {job.status}
                {job.current_step ? ` · krok: ${job.current_step}` : ""}
                {ACTIVE.has(job.status) ? " · analiza w toku" : ""}
              </p>
              {job.status === "FAILED" || job.status === "INTERRUPTED" ? (
                <div className="failure-block">
                  <strong>{job.error_code ?? "ANALYSIS_FAILED"}</strong>
                  <p>
                    {job.error_code === "TECHNICAL_INPUT_LIMIT_EXCEEDED"
                      ? "Przekroczono limit zamkniętych świec. Wybierz krótszy zakres danych."
                      : (job.error_message ??
                        "Analiza nie została zakończona.")}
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
          {error && (
            <p className="error-message" role="alert">
              {error}{" "}
              <button type="button" onClick={() => setRefresh((x) => x + 1)}>
                Ponów odczyt
              </button>
            </p>
          )}
        </div>
      )}
      {run && (
        <div className="result-block">
          <h3>Wynik analizy</h3>
          <dl className="details-list">
            <dt>Status obliczeń</dt>
            <dd>{run.status}</dd>
            <dt>Utworzono</dt>
            <dd>
              {run.created_at ? (
                <time dateTime={run.created_at}>{run.created_at}</time>
              ) : (
                "—"
              )}
            </dd>
            <dt>Zakończono</dt>
            <dd>
              {run.finished_at ? (
                <time dateTime={run.finished_at}>{run.finished_at}</time>
              ) : (
                "—"
              )}
            </dd>
            <dt>Konfiguracja efektywna</dt>
            <dd>
              <Scalar value={run.effective_config} />
            </dd>
            <dt>Snapshot</dt>
            <dd>
              <a
                className="text-link"
                href={`/api/v1/analysis/runs/${run.id}/snapshot`}
                target="_blank"
                rel="noreferrer"
              >
                Otwórz dane wejściowe #{run.snapshot_id}
              </a>
              {snapshot && (
                <>
                  {" "}
                  · hash <code>{snapshot.content_hash}</code> · świece:{" "}
                  {snapshot.total}
                  {snapshot.candles.length === 0
                    ? " · brak danych wejściowych"
                    : ""}
                </>
              )}
            </dd>
            <dt>Jakość/aktualność źródła</dt>
            <dd>
              {snapshot ? (
                <Scalar value={snapshot.provenance} />
              ) : (
                "Ładowanie informacji o źródle…"
              )}
            </dd>
          </dl>
          {run.status === "INSUFFICIENT_DATA" && (
            <p className="error-message" role="status">
              Za mało danych dla co najmniej jednego wskaźnika. Nie obliczono
              brakujących wartości.
            </p>
          )}
          {run.results.length === 0 ? (
            <p className="muted">Brak wyników do wyświetlenia.</p>
          ) : (
            run.results.map((item) => (
              <article className="technical-result" key={item.indicator}>
                <h4>
                  {resultIndicatorLabel(item.indicator, item.parameters.period)}{" "}
                  <span className="muted">
                    ·{" "}
                    {item.status === "available"
                      ? item.unit
                      : "niewystarczające dane"}
                  </span>
                </h4>
                <p>
                  Algorytm {item.algorithm_version} · parametry:{" "}
                  <Scalar value={item.parameters} />
                </p>
                {item.status === "available" ? (
                  <div className="table-wrap">
                    <table>
                      <caption className="sr-only">
                        Wartości{" "}
                        {resultIndicatorLabel(
                          item.indicator,
                          item.parameters.period,
                        ).toLowerCase()}
                      </caption>
                      <thead>
                        <tr>
                          <th>Znacznik czasu</th>
                          <th>Wartość</th>
                          <th>Szczegóły</th>
                        </tr>
                      </thead>
                      <tbody>
                        {item.values.map((entry, index) => (
                          <tr key={index}>
                            <td>
                              <Scalar value={entry.timestamp} />
                            </td>
                            <td>
                              <Scalar value={entry.value} />
                            </td>
                            <td>
                              <ResultComponents value={entry.components} />
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <p role="status">
                    Brak wymaganej liczby poprawnych obserwacji.
                  </p>
                )}
                <p className="muted">
                  Dowody:{" "}
                  {item.evidence_refs.map((reference, index) => (
                    <span key={index}>
                      <Scalar value={reference} />{" "}
                    </span>
                  ))}
                </p>
              </article>
            ))
          )}
        </div>
      )}
    </section>
  );
}

import { type FormEvent, useEffect, useRef, useState } from "react";
import type { components } from "../../generated/api";
import { ApiError, json, mutate } from "../../shared/api";
import { date, makeIdempotencyKey } from "../../shared/formatting";
import { InstrumentPicker } from "../sources/InstrumentPicker";
import { AnalysisInputs, type Indicators } from "./AnalysisInputs";
import { BudgetDetails } from "./BudgetDetails";
import {
  RunChoices,
  defaultRoles,
  hasRunnableRoute,
  prepareRunChoices,
  type RunOverrideDraft,
} from "./RunChoices";

type Configuration = components["schemas"]["AnalysisConfiguration"];
type AIRunRequest = components["schemas"]["AIRunRequest"];
type FullRunRequest = components["schemas"]["FullRunRequest"];
type Budget = components["schemas"]["LLMBudget"];
type Summary = components["schemas"]["JobSummary"];
type JobPage = components["schemas"]["JobPage"];
type Job = components["schemas"]["Job"];
type Accepted = components["schemas"]["JobAccepted"];
type Snapshot = components["schemas"]["AnalysisSnapshot"];
type Mode = "ai" | "full";
type Role = components["schemas"]["AIRole"];
type TechnicalInput = { runId: string; instrumentId: string };
type Load<T> = { kind: "loaded"; data: T } | { kind: "error" };
const UUID = /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i;

async function read<T>(url: string, signal: AbortSignal) {
  return json<T>(
    await fetch(url, {
      credentials: "same-origin",
      signal: AbortSignal.any([signal, AbortSignal.timeout(15000)]),
    }),
  );
}

function submitError(reason: unknown) {
  if (reason instanceof ApiError) {
    if (reason.status === 401 || reason.status === 403)
      return "Brak uprawnień do zlecania analizy AI.";
    if (reason.status === 404)
      return "Nie znaleziono instrumentu lub zapisanego wyniku.";
    if (reason.status === 400)
      return "Odrzucono parametry lub dane wejściowe analizy.";
    if (reason.status === 409)
      return "Nie można przyjąć zlecenia. Sprawdź konfigurację i budżet AI.";
    if (reason.status === 429)
      return "Przekroczono limit budżetu lub żądań. Sprawdź dostępne środki.";
    if (reason.status === 503) return "Trasa modelu jest obecnie niedostępna.";
  }
  return "Nie udało się potwierdzić zlecenia. Ponów bez zmiany parametrów.";
}

export function AIRunPanel({
  onAccepted,
  initialInstrumentId = null,
}: {
  onAccepted?: (jobId: string) => void;
  initialInstrumentId?: string | null;
}) {
  const [configuration, setConfiguration] =
    useState<Load<Configuration> | null>(null);
  const [budget, setBudget] = useState<Load<Budget> | null>(null);
  const [revision, setRevision] = useState(0);
  const [mode, setMode] = useState<Mode>("ai");
  const [showHistory, setShowHistory] = useState(false);
  const [history, setHistory] = useState<Load<JobPage> | null>(null);
  const [historyPage, setHistoryPage] = useState(1);
  const [technicalJob, setTechnicalJob] = useState("");
  const [technical, setTechnical] = useState<Load<TechnicalInput> | null>(null);
  const [instrument, setInstrument] = useState<string | null>(
    initialInstrumentId,
  );
  const [interval, setInterval] = useState<FullRunRequest["interval"]>("1D");
  const [historyDays, setHistoryDays] = useState(90);
  const [selected, setSelected] = useState<Indicators>({});
  const [agents, setAgents] = useState<Role[]>(defaultRoles);
  const [overrides, setOverrides] = useState<
    Partial<Record<Role, RunOverrideDraft>>
  >({});
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [acceptedId, setAcceptedId] = useState<string | null>(null);
  const intent = useRef<{ key: string; fingerprint: string } | null>(null);
  const inFlight = useRef(false);

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    void read<Configuration>("/api/v1/analysis/configuration", signal)
      .then((data) => {
        if (signal.aborted) return;
        setConfiguration({ kind: "loaded", data });
        setSelected((previous) =>
          Object.keys(previous).length
            ? previous
            : Object.fromEntries(
                Object.entries(data.indicators).map(([name, spec]) => [
                  name,
                  { ...spec.defaults },
                ]),
              ),
        );
      })
      .catch(() => {
        if (!signal.aborted) setConfiguration({ kind: "error" });
      });
    void read<Budget>("/api/v1/llm/budget", signal)
      .then((data) => {
        if (!signal.aborted) setBudget({ kind: "loaded", data });
      })
      .catch(() => {
        if (!signal.aborted) setBudget({ kind: "error" });
      });
    return () => controller.abort();
  }, [revision]);

  useEffect(() => {
    if (!showHistory) return;
    const controller = new AbortController();
    const { signal } = controller;
    void read<JobPage>(
      `/api/v1/system/jobs?type=TECHNICAL_ANALYSIS&status=COMPLETED&page=${historyPage}&page_size=20`,
      signal,
    )
      .then((data) => {
        if (!signal.aborted) setHistory({ kind: "loaded", data });
      })
      .catch(() => {
        if (!signal.aborted) setHistory({ kind: "error" });
      });
    return () => controller.abort();
  }, [showHistory, historyPage, revision]);

  useEffect(() => {
    if (!UUID.test(technicalJob)) return;
    const controller = new AbortController();
    const { signal } = controller;
    void (async () => {
      try {
        const job = await read<Job>(
          `/api/v1/system/jobs/${technicalJob}`,
          signal,
        );
        const result = job.result;
        if (
          job.id !== technicalJob ||
          job.job_type !== "TECHNICAL_ANALYSIS" ||
          job.status !== "COMPLETED" ||
          !result ||
          !("analysis_run_id" in result) ||
          result.outcome !== "COMPLETED" ||
          !UUID.test(result.analysis_run_id) ||
          !UUID.test(result.snapshot_id)
        )
          throw new Error("Unconfirmed technical result");
        const snapshot = await read<Snapshot>(
          `/api/v1/analysis/runs/${result.analysis_run_id}/snapshot?offset=0&limit=1`,
          signal,
        );
        if (
          "kind" in snapshot ||
          snapshot.id !== result.snapshot_id ||
          !UUID.test(snapshot.instrument_id)
        )
          throw new Error("Unconfirmed technical evidence");
        if (!signal.aborted)
          setTechnical({
            kind: "loaded",
            data: {
              runId: result.analysis_run_id,
              instrumentId: snapshot.instrument_id,
            },
          });
      } catch {
        if (!signal.aborted) setTechnical({ kind: "error" });
      }
    })();
    return () => controller.abort();
  }, [technicalJob]);

  const configured =
    configuration?.kind === "loaded" ? configuration.data : null;
  const readiness = configured?.ai?.status;
  const usageBudget = budget?.kind === "loaded" ? budget.data : null;
  const historyData = history?.kind === "loaded" ? history.data : null;
  const usableBudget = usageBudget
    ? [usageBudget.daily, usageBudget.monthly].every(
        ({ remaining_usd }) =>
          typeof remaining_usd === "string" && Number(remaining_usd) > 0,
      )
    : false;
  const routeAvailable = hasRunnableRoute(configured?.ai);
  const disabled =
    !routeAvailable ||
    readiness === "BUDGET_BLOCKED" ||
    !usableBudget ||
    submitting;
  const source = technical?.kind === "loaded" ? technical.data : null;
  const maxDays = configured?.ai?.full_history_days_max[interval] ?? 0;
  const choices = prepareRunChoices(agents, overrides, configured?.ai);
  const ready =
    !disabled &&
    !choices.error &&
    (mode === "ai"
      ? !!source
      : !!instrument && Object.keys(selected).length > 0 && maxDays > 0);

  function openTechnical(value: string) {
    setTechnicalJob(value);
    setTechnical(null);
  }

  function goToPage(page: number) {
    setHistory(null);
    openTechnical("");
    setHistoryPage(page);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!ready || inFlight.current) return;
    let request: AIRunRequest | FullRunRequest;
    if (mode === "ai" && source) {
      request = {
        instrument_id: source.instrumentId,
        technical_run_id: source.runId,
      };
    } else if (mode === "full" && instrument) {
      request = {
        instrument_id: instrument,
        interval,
        history_days: Math.min(historyDays, maxDays),
        indicators: selected,
      };
    } else return;
    request = { ...request, ...choices.value };
    const fingerprint = JSON.stringify([mode, request]);
    if (intent.current?.fingerprint !== fingerprint)
      intent.current = { key: makeIdempotencyKey(), fingerprint };
    inFlight.current = true;
    setSubmitting(true);
    setError(null);
    try {
      const accepted = await mutate<Accepted>(
        mode === "ai" ? "/api/v1/analysis/ai-runs" : "/api/v1/analysis/runs",
        intent.current.key,
        request,
      );
      if (!UUID.test(accepted.job_id)) throw new Error("Invalid job reference");
      intent.current = null;
      setAcceptedId(accepted.job_id);
      onAccepted?.(accepted.job_id);
      setRevision((value) => value + 1);
    } catch (reason) {
      setError(submitError(reason));
    } finally {
      inFlight.current = false;
      setSubmitting(false);
    }
  }

  return (
    <section className="diagnostic-panel" aria-labelledby="ai-run-heading">
      <div className="panel-heading">
        <div>
          <p className="eyebrow">ANALIZA INSTRUMENTU</p>
          <h2 id="ai-run-heading">Nowa analiza AI lub pełna</h2>
        </div>
        <button
          type="button"
          className="secondary-action"
          onClick={() => setRevision((value) => value + 1)}
        >
          Odśwież konfigurację AI
        </button>
      </div>
      <p className="muted">
        Wynik opisuje zapisane dowody; nie jest rekomendacją inwestycyjną.
      </p>
      {configuration === null && (
        <p role="status">Ładowanie konfiguracji AI…</p>
      )}
      {configuration?.kind === "error" && (
        <p role="alert">
          Nie można pobrać konfiguracji AI. Analiza techniczna nie korzysta z
          modeli.
        </p>
      )}
      {configured && !routeAvailable && (
        <p role="status">Brak skonfigurowanej trasy modelu.</p>
      )}
      {(readiness === "BUDGET_BLOCKED" ||
        (routeAvailable && usageBudget && !usableBudget)) && (
        <p role="status">
          Budżet AI nie pozwala na kolejne wywołanie. Analiza techniczna
          pozostaje dostępna.
        </p>
      )}
      {routeAvailable && readiness === "NOT_CONFIGURED" && (
        <p role="status">
          Nie wszystkie role mają domyślną trasę. Wybierz dostępny zakres lub
          ustaw trasę dla roli.
        </p>
      )}
      {readiness === "READY" && !!configured?.ai?.models.length && (
        <p className="muted">
          Dostępne modele:{" "}
          {configured.ai.models.map(({ model }) => model).join(", ")}.
        </p>
      )}
      {budget === null && <p role="status">Ładowanie budżetu AI…</p>}
      {budget?.kind === "error" && (
        <p role="status">
          Stan budżetu AI jest nieznany. Odśwież przed zleceniem analizy.
        </p>
      )}
      {usageBudget && <BudgetDetails budget={usageBudget} />}
      <fieldset disabled={submitting}>
        <legend>Typ analizy AI</legend>
        <label>
          <input
            type="radio"
            name="ai-mode"
            checked={mode === "ai"}
            onChange={() => {
              setMode("ai");
              setInstrument(null);
              setError(null);
            }}
          />{" "}
          Tylko AI
        </label>{" "}
        <label>
          <input
            type="radio"
            name="ai-mode"
            checked={mode === "full"}
            onChange={() => {
              setMode("full");
              setError(null);
            }}
          />{" "}
          Pełna analiza
        </label>
      </fieldset>
      {mode === "full" &&
        (instrument ? (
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
          <InstrumentPicker available={!disabled} onRegister={setInstrument} />
        ))}
      <form aria-busy={submitting} onSubmit={(event) => void submit(event)}>
        {mode === "ai" ? (
          <fieldset disabled={disabled}>
            <legend>Zapisane dane wejściowe</legend>
            {!showHistory ? (
              <button
                type="button"
                className="secondary-action"
                onClick={() => setShowHistory(true)}
              >
                Wybierz zapisany wynik techniczny
              </button>
            ) : (
              <>
                {!history && (
                  <p role="status">Ładowanie wyników technicznych…</p>
                )}
                {history?.kind === "error" && (
                  <p role="alert">Nie można pobrać zapisanych wyników.</p>
                )}
                {historyData?.results.length === 0 && (
                  <p role="status">Brak zakończonych analiz technicznych.</p>
                )}
                {!!historyData?.results.length && (
                  <label>
                    Zakończona analiza techniczna{" "}
                    <select
                      value={technicalJob}
                      onChange={(event) => openTechnical(event.target.value)}
                    >
                      <option value="">Wybierz wynik</option>
                      {historyData.results
                        .filter(
                          (item: Summary) =>
                            item.job_type === "TECHNICAL_ANALYSIS" &&
                            UUID.test(item.id),
                        )
                        .map((item) => (
                          <option key={item.id} value={item.id}>
                            {item.instrument?.ticker
                              ? `${item.instrument.ticker} · `
                              : ""}
                            {date(item.created_at)} · {item.id}
                          </option>
                        ))}
                    </select>
                  </label>
                )}
                {(historyData?.previous || historyData?.next) && (
                  <div className="pagination">
                    <button
                      type="button"
                      className="secondary-action"
                      disabled={!historyData.previous}
                      onClick={() => goToPage(historyPage - 1)}
                    >
                      Poprzednie wyniki
                    </button>
                    <button
                      type="button"
                      className="secondary-action"
                      disabled={!historyData.next}
                      onClick={() => goToPage(historyPage + 1)}
                    >
                      Następne wyniki
                    </button>
                  </div>
                )}
                {!!technicalJob && !technical && (
                  <p role="status">Weryfikacja zapisanego wyniku…</p>
                )}
                {technical?.kind === "error" && (
                  <p role="alert">
                    Ten wynik nie dostarcza wystarczających zapisanych danych.
                    Wybierz inny wynik.
                  </p>
                )}
              </>
            )}
          </fieldset>
        ) : (
          <AnalysisInputs
            configuration={configured}
            disabled={disabled}
            interval={interval}
            setInterval={setInterval}
            historyDays={Math.min(historyDays, maxDays || 1)}
            setHistoryDays={setHistoryDays}
            selected={selected}
            setSelected={setSelected}
            maxDays={maxDays || 1}
            scopeNote="Pełna analiza uzupełni brakujące zgodne dane przed obliczeniami."
          />
        )}
        {configured?.ai && (
          <RunChoices
            config={configured.ai}
            disabled={disabled}
            selected={agents}
            drafts={overrides}
            setSelected={setAgents}
            setDraft={(role, draft) =>
              setOverrides((old) => ({ ...old, [role]: draft }))
            }
            error={choices.error}
          />
        )}
        {mode === "full" && configured && !maxDays && (
          <p role="status">
            Wybrany interwał nie jest dostępny dla pełnej analizy.
          </p>
        )}
        <button type="submit" className="primary-action" disabled={!ready}>
          {submitting
            ? "Zlecanie…"
            : mode === "ai"
              ? "Uruchom analizę AI"
              : "Uruchom pełną analizę"}
        </button>
      </form>
      {error && (
        <p className="error-message" role="alert">
          {error}
        </p>
      )}
      {acceptedId && (
        <p role="status">
          Przyjęto zlecenie.{" "}
          <a className="text-link" href={`/agents?job=${acceptedId}`}>
            Otwórz zadanie analizy
          </a>
        </p>
      )}
    </section>
  );
}

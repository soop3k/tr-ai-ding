import { useEffect, useRef, useState } from "react";
import type { components } from "../../generated/marketApi";
import { ApiError, json, mutate } from "../../shared/api";
import { makeIdempotencyKey } from "../../shared/formatting";

type Source = components["schemas"]["Source"];
type SourceList = components["schemas"]["SourceList"];

const SOURCES = "/api/v1/sources";
const UUID = /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i;
const SOURCE_STATUS: Record<Source["status"], string> = {
  CONFIGURED: "Niepotwierdzona",
  NOT_CONFIGURED: "Brak kluczy",
  UNKNOWN: "Niepotwierdzona",
  UP: "Dostępne",
  DEGRADED: "Ograniczone",
  DOWN: "Niedostępne",
};
const SOURCE_ERRORS: Record<string, string> = {
  AUTHENTICATION_FAILED: "Alpaca odrzuciła uwierzytelnienie.",
  RATE_LIMITED: "Limit żądań Alpaca. Spróbuj ponownie później.",
  PROVIDER_UNAVAILABLE:
    "Alpaca jest niedostępna lub przekroczono czas oczekiwania.",
};

function requestError(error: unknown, fallback: string) {
  if (error instanceof ApiError) {
    if (error.status === 401 || error.status === 403)
      return "Brak uprawnień. Zaloguj się ponownie i spróbuj jeszcze raz.";
    if (error.status === 429) return "Limit żądań. Spróbuj ponownie później.";
  }
  return fallback;
}

export function MarketSources() {
  const [sources, setSources] = useState<Source[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [refresh, setRefresh] = useState(0);
  const [readError, setReadError] = useState<string | null>(null);
  const [test, setTest] = useState<{
    jobId?: string;
    error?: string;
    pending: boolean;
  }>({ pending: false });
  const testKey = useRef<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    void fetch(SOURCES, {
      credentials: "same-origin",
      signal: controller.signal,
    })
      .then(json<SourceList>)
      .then(({ sources }) => {
        if (!controller.signal.aborted) setSources(sources);
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted)
          setReadError(
            requestError(error, "Nie udało się odczytać statusu źródeł."),
          );
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [refresh]);

  const alpaca = sources?.find(({ id }) => id === "ALPACA");

  function reload() {
    setLoading(true);
    setReadError(null);
    setRefresh((value) => value + 1);
  }

  const testJob = test.pending ? test.jobId : undefined;
  useEffect(() => {
    if (!testJob) return;
    const controller = new AbortController();
    const deadline = Date.now() + 120000;
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      let error: string | undefined;
      try {
        const job = await json<components["schemas"]["Job"]>(
          await fetch(`/api/v1/system/jobs/${testJob}`, {
            credentials: "same-origin",
            signal: AbortSignal.any([
              controller.signal,
              AbortSignal.timeout(10000),
            ]),
          }),
        );
        if (controller.signal.aborted) return;
        if (
          job.status === "COMPLETED" ||
          job.status === "FAILED" ||
          job.status === "INTERRUPTED"
        ) {
          setTest({
            pending: false,
            jobId: testJob,
            error:
              job.status === "COMPLETED"
                ? undefined
                : (SOURCE_ERRORS[job.error_code ?? ""] ??
                  "Test połączenia nie powiódł się."),
          });
          setLoading(true);
          setReadError(null);
          setRefresh((value) => value + 1);
          return;
        }
      } catch (failure) {
        if (controller.signal.aborted) return;
        if (
          failure instanceof ApiError &&
          [401, 403, 404].includes(failure.status ?? 0)
        ) {
          error = requestError(failure, "Nie odnaleziono zlecenia testowego.");
        }
      }
      if (error || Date.now() >= deadline) {
        setTest({
          pending: false,
          jobId: testJob,
          error: error ?? "Nie potwierdzono wyniku testu w wyznaczonym czasie.",
        });
        return;
      }
      timer = setTimeout(() => void poll(), 1000);
    }
    void poll();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [testJob]);

  async function testSource() {
    if (!alpaca?.configured || loading || readError || test.pending) return;
    const key = testKey.current ?? makeIdempotencyKey();
    testKey.current = key;
    setTest({ pending: true });
    try {
      const result = await mutate<components["schemas"]["JobAccepted"]>(
        `${SOURCES}/ALPACA/test`,
        key,
        {},
      );
      if (!UUID.test(result.job_id)) throw new Error("Unconfirmed job");
      testKey.current = null;
      setTest({ pending: true, jobId: result.job_id });
    } catch (error) {
      setTest({
        pending: false,
        error: requestError(
          error,
          "Nie udało się zlecić testu źródła. Spróbuj ponownie.",
        ),
      });
    }
  }

  return (
    <>
      <div className="page-heading">
        <div>
          <p className="eyebrow">DANE RYNKOWE</p>
          <h1>Źródła danych</h1>
          <p className="muted">
            Konfiguracja źródeł jest dostępna tylko na serwerze.
          </p>
        </div>
        <div className="heading-actions">
          <button
            type="button"
            className="secondary-action"
            onClick={reload}
            disabled={loading || test.pending}
          >
            Odśwież źródła
          </button>
        </div>
      </div>
      <section
        className="diagnostic-panel"
        aria-labelledby="market-source-heading"
        aria-busy={loading}
      >
        <h2 id="market-source-heading">Dostawca danych</h2>
        {loading && (
          <p className="loading-state" role="status">
            Odczyt źródeł…
          </p>
        )}
        {readError && (
          <p className="error-message" role="alert">
            {readError}
            {sources !== null && " Widoczny jest ostatni potwierdzony stan."}
          </p>
        )}
        {alpaca && (
          <>
            <dl className="details-list">
              <dt>Źródło</dt>
              <dd>{alpaca.name}</dd>
              <dt>Zakres MVP-1A</dt>
              <dd>Akcje i ETF z USA</dd>
              <dt>Konfiguracja</dt>
              <dd>
                {alpaca.configured ? (
                  "Skonfigurowano"
                ) : (
                  <>
                    Brak konfiguracji <span>Brak kluczy</span>
                  </>
                )}
              </dd>
              <dt>Dostępność połączenia</dt>
              <dd>
                {
                  SOURCE_STATUS[
                    alpaca.configured ? alpaca.status : "NOT_CONFIGURED"
                  ]
                }
                {(alpaca.stale || readError) && " (nieaktualne)"}
              </dd>
              <dt>Sprawdzono</dt>
              <dd>
                {alpaca.checked_at
                  ? new Date(alpaca.checked_at).toLocaleString("pl-PL")
                  : "—"}
              </dd>
              {alpaca.feed && (
                <>
                  <dt>Kanał</dt>
                  <dd>{alpaca.feed.toUpperCase()}</dd>
                </>
              )}
              {alpaca.error_code && (
                <>
                  <dt>Stan testu</dt>
                  <dd>
                    {SOURCE_ERRORS[alpaca.error_code] ??
                      "Test nie potwierdził dostępności."}
                  </dd>
                </>
              )}
            </dl>
            <button
              type="button"
              className="secondary-action"
              onClick={() => void testSource()}
              disabled={
                !alpaca.configured || loading || !!readError || test.pending
              }
            >
              Testuj połączenie
            </button>
            {test.pending && (
              <p className="muted" role="status">
                Sprawdzanie źródła…
              </p>
            )}
            {test.error && (
              <p className="error-message" role="alert">
                {test.error}
              </p>
            )}
            {test.jobId && (
              <a className="text-link" href={`/agents?job=${test.jobId}`}>
                Sprawdź postęp testu
              </a>
            )}
          </>
        )}
        {!alpaca && !loading && !readError && (
          <p className="empty-state">Brak źródła Alpaca w odpowiedzi API.</p>
        )}
      </section>
    </>
  );
}

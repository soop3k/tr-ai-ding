import { useEffect, useRef, useState } from "react";
import type { components } from "../../generated/marketApi";
import { ApiError, json, mutate } from "../../shared/api";
import { makeIdempotencyKey } from "../../shared/formatting";
import { MarketImportForm } from "./MarketImportForm";

type Source = components["schemas"]["Source"];
type SourceList = components["schemas"]["SourceList"];

const SOURCES = "/api/v1/sources";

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
    result?: Source;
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

  async function testSource() {
    if (!alpaca?.configured || loading || readError || test.pending) return;
    const key = testKey.current ?? makeIdempotencyKey();
    testKey.current = key;
    setTest((value) => ({ result: value.result, pending: true }));
    try {
      const result = await mutate<Source>(`${SOURCES}/ALPACA/test`, key, {});
      setTest({ pending: false, result });
      testKey.current = null;
      reload();
    } catch (error) {
      setTest((value) => ({
        ...value,
        pending: false,
        error: requestError(
          error,
          "Nie udało się wykonać testu źródła. Spróbuj ponownie.",
        ),
      }));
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
                {alpaca.configured ? "Skonfigurowano" : "Brak konfiguracji"}
              </dd>
              <dt>Dostępność połączenia</dt>
              <dd>Niepotwierdzona</dd>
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
            {test.result && (
              <p
                className={test.error ? "stale-message" : "muted"}
                role="status"
              >
                {test.error && "Ostatni wynik: "}
                {test.result.test_status === "READY"
                  ? "API potwierdziło konfigurację, ale nie sprawdziło połączenia z dostawcą."
                  : "Test nie potwierdził konfiguracji źródła."}
              </p>
            )}
          </>
        )}
        {!alpaca && !loading && !readError && (
          <p className="empty-state">Brak źródła Alpaca w odpowiedzi API.</p>
        )}
      </section>
      <MarketImportForm
        available={!!alpaca?.configured && !loading && !readError}
      />
    </>
  );
}

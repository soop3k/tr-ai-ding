import { useEffect, useRef, useState } from "react";
import type { components } from "../../generated/api";
import { ApiError, json, mutate } from "../../shared/api";
import { date, makeIdempotencyKey, TERMINAL } from "../../shared/formatting";
import { StatusBadge } from "../../shared/StatusBadge";
import { SOURCES_URL, type Source, useSources } from "./useSources";

type Job = components["schemas"]["Job"];
type Accepted = components["schemas"]["JobAccepted"];
const UUID = /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i;

const sourceMessages: Record<string, string> = {
  AUTHENTICATION_FAILED: "Dostawca odrzucił uwierzytelnienie.",
  RATE_LIMITED: "Limit żądań dostawcy. Spróbuj ponownie później.",
  PROVIDER_UNAVAILABLE:
    "Dostawca niedostępny lub przekroczono czas oczekiwania.",
  UNSUPPORTED_CAPABILITY: "Dostawca nie obsługuje tego zakresu danych.",
  PROVIDER_NOT_CONFIGURED: "Dostawca nie jest skonfigurowany.",
};

const freshnessLabels: Record<NonNullable<Source["freshness"]>, string> = {
  REALTIME: "Zgłoszony czas rzeczywisty",
  DELAYED: "Opóźnione",
  HISTORICAL: "Historyczne",
  UNKNOWN: "Nieznana",
};

const capabilityLabels: Record<
  NonNullable<Source["capability_status"]>,
  string
> = {
  NOT_CONFIGURED: "Nieskonfigurowane",
  LIMITED: "Ograniczone",
  CONFIGURED_UNVERIFIED: "Jeszcze niezweryfikowane",
  PROBED: "Sprawdzono tylko wskazany zakres",
};

function SourceCard({
  source,
  unavailable,
  refresh,
}: {
  source: Source;
  unavailable: boolean;
  refresh: () => void;
}) {
  const [test, setTest] = useState<{
    jobId?: string;
    pending: boolean;
    job?: Job;
    error?: string;
  }>({ pending: false });
  const key = useRef<string | null>(null);
  const testJob = test.pending ? test.jobId : undefined;

  useEffect(() => {
    if (!testJob) return;
    const controller = new AbortController();
    const deadline = Date.now() + 120000;
    let timer: ReturnType<typeof setTimeout>;
    async function poll(wait: number) {
      let error: string | undefined;
      try {
        const job = await json<Job>(
          await fetch(`/api/v1/system/jobs/${testJob}`, {
            credentials: "same-origin",
            signal: AbortSignal.any([
              controller.signal,
              AbortSignal.timeout(10000),
            ]),
          }),
        );
        if (controller.signal.aborted) return;
        if (job.id !== testJob || job.job_type !== "SOURCE_TEST") {
          setTest({
            pending: false,
            jobId: testJob,
            error: "Otrzymano status innego zadania.",
          });
          return;
        }
        if (TERMINAL.includes(job.status)) {
          setTest({ pending: false, jobId: testJob, job });
          refresh();
          return;
        }
        setTest({ pending: true, jobId: testJob, job });
      } catch (failure) {
        if (controller.signal.aborted) return;
        if (
          failure instanceof ApiError &&
          [401, 403, 404].includes(failure.status ?? 0)
        )
          error = "Nie można odczytać zlecenia testowego.";
      }
      if (error || Date.now() >= deadline) {
        setTest({
          pending: false,
          jobId: testJob,
          error: error ?? "Nie potwierdzono wyniku testu w wyznaczonym czasie.",
        });
        return;
      }
      timer = setTimeout(() => void poll(Math.min(wait * 2, 4000)), wait);
    }
    void poll(1000);
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [testJob, refresh]);

  async function submit() {
    if (!source.configured || unavailable || test.pending) return;
    const intent = key.current ?? (key.current = makeIdempotencyKey());
    setTest({ pending: true });
    try {
      const accepted = await mutate<Accepted>(
        `${SOURCES_URL}/${source.id}/test`,
        intent,
        {},
      );
      if (!UUID.test(accepted.job_id)) throw new Error("Unconfirmed job");
      key.current = null;
      setTest({ pending: true, jobId: accepted.job_id });
    } catch (error) {
      setTest({
        pending: false,
        error:
          error instanceof ApiError && error.status === 429
            ? sourceMessages.RATE_LIMITED
            : "Nie udało się zlecić testu źródła. Spróbuj ponownie.",
      });
    }
  }

  const configured = source.configured && source.status !== "NOT_CONFIGURED";
  return (
    <article className="source-card">
      <div className="panel-heading">
        <strong>{source.name}</strong>
        <StatusBadge status={configured ? source.status : "Brak kluczy"} />
      </div>
      <dl className="details-list">
        <dt>Rola</dt>
        <dd>{source.primary ? "Główny" : "Opcjonalny"}</dd>
        <dt>Konfiguracja</dt>
        <dd>{configured ? "Skonfigurowano" : "Brak konfiguracji"}</dd>
        <dt>Rynek / kanał</dt>
        <dd>
          {source.market ?? "—"} / {source.feed?.toUpperCase() ?? "—"}
        </dd>
        {source.capability_status && (
          <>
            <dt>Dostępność zakresu</dt>
            <dd>{capabilityLabels[source.capability_status]}</dd>
          </>
        )}
        {source.provider_symbol && (
          <>
            <dt>Sprawdzony symbol</dt>
            <dd>
              {source.provider_symbol}
              {source.provider_venue && ` / ${source.provider_venue}`}
            </dd>
          </>
        )}
        {(source.coverage_start || source.coverage_end) && (
          <>
            <dt>Sprawdzony zakres</dt>
            <dd>
              {date(source.coverage_start)} → {date(source.coverage_end)}
            </dd>
          </>
        )}
        {(source.quota_remaining != null || source.quota_reset_at) && (
          <>
            <dt>Pozostały limit</dt>
            <dd>
              {source.quota_remaining ?? "—"} / reset:{" "}
              {date(source.quota_reset_at)}
            </dd>
          </>
        )}
        <dt>Instrumenty</dt>
        <dd>
          {source.instrument_types?.join(", ") || "Brak potwierdzonego zakresu"}
        </dd>
        <dt>Interwały</dt>
        <dd>{source.intervals?.join(", ") || "Brak potwierdzonego zakresu"}</dd>
        <dt>Korekty</dt>
        <dd>{source.adjustments?.join(", ") || "—"}</dd>
        <dt>Sprawdzono</dt>
        <dd>{date(source.checked_at)}</dd>
        {source.freshness && (
          <>
            <dt>Aktualność danych</dt>
            <dd>{freshnessLabels[source.freshness]}</dd>
          </>
        )}
        <dt>Czas odpowiedzi</dt>
        <dd>{source.latency_ms == null ? "—" : `${source.latency_ms} ms`}</dd>
      </dl>
      {!configured && <p>Nie wykonano żądania do dostawcy.</p>}
      {source.stale && <p>Wynik testu źródła jest nieaktualny.</p>}
      {source.error_code && (
        <p>
          {sourceMessages[source.error_code] ??
            "Test nie potwierdził dostępności."}
        </p>
      )}
      <button
        className="secondary-action"
        type="button"
        onClick={() => void submit()}
        disabled={!configured || unavailable || test.pending}
      >
        Testuj połączenie
      </button>
      {test.pending && <p role="status">Sprawdzanie źródła…</p>}
      {test.job?.status === "COMPLETED" && (
        <p role="status">Test źródła zakończony.</p>
      )}
      {(test.job?.status === "FAILED" ||
        test.job?.status === "INTERRUPTED") && (
        <p role="alert">
          {sourceMessages[test.job.error_code ?? ""] ??
            "Test źródła nie powiódł się."}
        </p>
      )}
      {test.error && (
        <p className="error-message" role="alert">
          {test.error}
        </p>
      )}
      {test.jobId && (
        <a className="text-link" href={`/agents?job=${test.jobId}`}>
          Otwórz zadanie testowe
        </a>
      )}
    </article>
  );
}

export function SourceData() {
  const { sources, loading, error, refresh } = useSources();
  return (
    <div className="feature-stack">
      <div className="page-heading">
        <div>
          <p className="eyebrow">UI-19 / DANE RYNKOWE</p>
          <h1>Źródła danych</h1>
          <p className="muted">
            Konfiguracja tylko na serwerze. Test nie gwarantuje pokrycia
            wszystkich instrumentów i interwałów.
          </p>
        </div>
        <button
          className="secondary-action"
          type="button"
          onClick={refresh}
          disabled={loading}
        >
          Odśwież źródła
        </button>
      </div>
      <section
        className="diagnostic-panel"
        aria-labelledby="sources-title"
        aria-busy={loading}
      >
        <h2 id="sources-title">Status dostawców</h2>
        {loading && (
          <p className="loading-state" role="status">
            Ładowanie statusu źródeł…
          </p>
        )}
        {error && (
          <p className="error-message" role="alert">
            Nie można pobrać statusu źródeł.
            {sources && " Pokazano ostatni potwierdzony stan (nieaktualny)."}
          </p>
        )}
        {!loading && !error && !sources?.length && (
          <p className="empty-state">Brak źródeł w odpowiedzi API.</p>
        )}
        {!!sources?.length && (
          <div className="source-grid">
            {sources.map((source) => (
              <SourceCard
                key={source.id}
                source={source}
                unavailable={loading || error}
                refresh={refresh}
              />
            ))}
          </div>
        )}
      </section>
      <a className="text-link" href="/agents">
        Otwórz monitoring importu
      </a>
    </div>
  );
}

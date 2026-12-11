import { useEffect, useId, useState } from "react";
import type { components } from "../../generated/api";
import { json } from "../../shared/api";
import { usd } from "./BudgetDetails";

type Run = components["schemas"]["AIAnalysisRun"];
type Snapshot = components["schemas"]["AIAnalysisSnapshot"];
type Usage = components["schemas"]["LLMUsagePage"];
type Deal = { kind: "loaded"; run: Run } | { kind: "error" };
type Outcome<T> = { kind: "loaded"; data: T } | { kind: "error" };

const ROLE_NAMES = {
  technical: "Analiza techniczna",
  fundamental: "Analiza fundamentalna",
  synthesis: "Synteza",
};
const TREND_NAMES = {
  UP: "Wzrostowy",
  DOWN: "Spadkowy",
  SIDEWAYS: "Boczny",
  UNKNOWN: "Nieznany",
};
const FACT_NAMES: Readonly<Record<string, string>> = {
  price: "Ostatnia cena",
  bid: "Cena kupna",
  ask: "Cena sprzedaży",
  market_cap: "Kapitalizacja",
  sector: "Sektor",
  industry: "Branża",
};
const AVAILABILITY: Readonly<Record<string, string>> = {
  AVAILABLE: "Dostępne",
  NOT_APPLICABLE: "Nie dotyczy",
  UNSUPPORTED: "Nieobsługiwane",
  NOT_CONFIGURED: "Nieskonfigurowane",
  UNAVAILABLE: "Niedostępne",
  MISSING: "Brak danych",
};
const COVERAGE = {
  COMPLETE: "Kompletne",
  PARTIAL: "Braki",
  UNKNOWN: "Nieznane",
};
const USAGE_OUTCOME = {
  RESERVED: "Rezerwacja",
  UNKNOWN: "Nieznany koszt",
  CHARGED: "Rozliczone",
  NON_CHARGE: "Brak obciążenia",
};
const FRESHNESS: Readonly<Record<string, string>> = {
  FRESH: "Aktualne",
  STALE: "Nieaktualne",
  UNKNOWN: "Nieznane",
};

async function read<T>(url: string, signal: AbortSignal) {
  return json<T>(
    await fetch(url, {
      credentials: "same-origin",
      signal: AbortSignal.any([signal, AbortSignal.timeout(15000)]),
    }),
  );
}

export function AIAnalysisDetails({
  runId,
  jobId,
  kind,
  status,
}: {
  runId: string;
  jobId: string;
  kind: Run["kind"];
  status: Run["status"];
}) {
  const panelId = useId();
  const [detail, setDetail] = useState<Deal | null>(null);
  const [snapshot, setSnapshot] = useState<Outcome<Snapshot> | null>(null);
  const [usage, setUsage] = useState<Outcome<Usage> | null>(null);
  const [offset, setOffset] = useState(0);
  const [revision, setRevision] = useState(0);
  const base = `/api/v1/analysis/runs/${runId}`;

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    void read<Run>(base, signal)
      .then((run) => {
        if (
          run.id !== runId ||
          run.job_id !== jobId ||
          run.kind !== kind ||
          run.status !== status
        )
          throw new Error("Unconfirmed analysis run");
        if (!signal.aborted) setDetail({ kind: "loaded", run });
        return read<Snapshot>(`${base}/snapshot?offset=0&limit=1`, signal)
          .then((data) => {
            if (
              data.id !== run.snapshot_id ||
              data.kind !== kind ||
              data.job_id !== jobId ||
              data.instrument_id !== run.instrument_id
            )
              throw new Error("Unconfirmed analysis evidence");
            if (!signal.aborted) setSnapshot({ kind: "loaded", data });
          })
          .catch(() => {
            if (!signal.aborted) setSnapshot({ kind: "error" });
          });
      })
      .catch(() => {
        if (!signal.aborted) setDetail({ kind: "error" });
      });
    return () => controller.abort();
  }, [base, jobId, kind, revision, runId, status]);

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    void read<Usage>(`${base}/usage?offset=${offset}&limit=20`, signal)
      .then((data) => {
        if (
          data.results.some(
            (item) => item.run_id !== runId || item.job_id !== jobId,
          )
        )
          throw new Error("Unconfirmed model usage");
        if (!signal.aborted) setUsage({ kind: "loaded", data });
      })
      .catch(() => {
        if (!signal.aborted) setUsage({ kind: "error" });
      });
    return () => controller.abort();
  }, [base, jobId, offset, revision, runId]);

  function changePage(next: number) {
    setUsage(null);
    setOffset(next);
  }
  const run = detail?.kind === "loaded" ? detail.run : null;
  const evidence = snapshot?.kind === "loaded" ? snapshot.data : null;
  const indicators = run?.technical_indicators ?? [];
  const usagePage = usage?.kind === "loaded" ? usage.data : null;
  const evidenceIds = new Map(
    [
      ...(evidence?.facts.map((item) => item.ref) ?? []),
      ...indicators.map((item) => item.ref),
    ].map((ref, index) => [ref, `${panelId}-evidence-${index}`]),
  );
  const report = status === "COMPLETED" ? run?.report : null;

  return (
    <div className="result-block">
      <div className="panel-heading">
        <h2>Szczegóły analizy AI</h2>
        {(detail?.kind === "error" ||
          snapshot?.kind === "error" ||
          usage?.kind === "error") && (
          <button
            type="button"
            className="secondary-action"
            onClick={() => setRevision((value) => value + 1)}
          >
            Ponów odczyt analizy
          </button>
        )}
      </div>
      {!detail && <p role="status">Ładowanie zapisanego wyniku analizy…</p>}
      {detail?.kind === "error" && (
        <p role="alert">Nie można potwierdzić zapisanego wyniku analizy.</p>
      )}
      {run && (
        <>
          <p>
            Trasa konfiguracji: <code>{run.config.routing_version}</code>
          </p>
          {run.config.routes && (
            <p className="muted">
              Trasy ról:{" "}
              {Object.values(run.config.routes)
                .map((route) => route.primary)
                .join(", ")}
              .
            </p>
          )}
          {run.outcome === "INSUFFICIENT_DATA" ? (
            <p role="status">
              Za mało danych dla analizy AI. Nie utworzono raportu.
            </p>
          ) : status === "COMPLETED" && !report ? (
            <p role="alert">Brak zatwierdzonego raportu do wyświetlenia.</p>
          ) : null}
        </>
      )}
      {report && (
        <div>
          <h3>Wynik analizy AI</h3>
          <p>
            {report.scope === "EXPLICIT_SUBSET"
              ? "Ograniczony zakres — nie jest to pełny raport."
              : "Wynik wszystkich wymaganych ról."}
          </p>
          {report.agent_results.map((agent) => (
            <article key={agent.role} className="technical-result">
              <h4>{ROLE_NAMES[agent.role]}</h4>
              <p>{agent.summary}</p>
              <p>Trend: {TREND_NAMES[agent.trend]}</p>
              {(
                [
                  ["Obserwacje", agent.observations],
                  ["Mocne strony", agent.strengths],
                  ["Słabe strony", agent.weaknesses],
                  ["Ryzyka", agent.risks],
                ] as const
              ).map(([label, findings]) =>
                findings.length ? (
                  <div key={label}>
                    <h5>{label}</h5>
                    <ul>
                      {findings.map(({ text, evidence_refs }, index) => (
                        <li key={index}>
                          {text}{" "}
                          {evidence_refs.map((ref) => {
                            const id = evidenceIds.get(ref);
                            return id ? (
                              <a
                                className="text-link"
                                key={ref}
                                href={`#${id}`}
                              >
                                {ref}
                              </a>
                            ) : (
                              <code key={ref}>{ref}</code>
                            );
                          })}
                        </li>
                      ))}
                    </ul>
                  </div>
                ) : null,
              )}
              {!!agent.missing_data.length && (
                <p>Brak danych: {agent.missing_data.join(", ")}.</p>
              )}
            </article>
          ))}
          {!!report.limitations.length && (
            <div>
              <h4>Ograniczenia danych</h4>
              <ul>
                {report.limitations.map((limitation) => (
                  <li key={limitation}>{limitation}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
      {run && !snapshot && <p role="status">Ładowanie zapisanych dowodów…</p>}
      {snapshot?.kind === "error" && (
        <p role="alert">
          Nie można potwierdzić zapisanych dowodów i pochodzenia danych.
        </p>
      )}
      {evidence && (
        <details open>
          <summary>Zapisane dowody i pochodzenie danych</summary>
          <dl className="details-list">
            <dt>Identyfikator snapshotu</dt>
            <dd>
              <code>{evidence.id}</code>
            </dd>
            <dt>Skrót danych</dt>
            <dd>
              <code>{evidence.content_hash}</code>
            </dd>
            <dt>Zakres (UTC)</dt>
            <dd>
              <time dateTime={evidence.requested_from}>
                {evidence.requested_from}
              </time>{" "}
              –{" "}
              <time dateTime={evidence.requested_to}>
                {evidence.requested_to}
              </time>
            </dd>
            <dt>Interwał i świece</dt>
            <dd>
              {evidence.interval} · {evidence.total}
            </dd>
            <dt>Pokrycie danych</dt>
            <dd>{COVERAGE[evidence.coverage]}</dd>
            {evidence.technical_source && (
              <>
                <dt>Wynik techniczny użyty jako dowód</dt>
                <dd>
                  <code>{evidence.technical_source.run_id}</code>
                </dd>
                <dt>Skrót źródłowego snapshotu</dt>
                <dd>
                  <code>{evidence.technical_source.content_hash}</code>
                </dd>
              </>
            )}
          </dl>
          <a
            className="text-link"
            href={`${base}/snapshot`}
            target="_blank"
            rel="noreferrer"
          >
            Otwórz dane wejściowe analizy AI
          </a>
          <ul>
            {indicators.map((indicator) => (
              <li key={indicator.ref} id={evidenceIds.get(indicator.ref)}>
                Wskaźnik {indicator.key.toUpperCase()} ·{" "}
                {indicator.available ? "Dostępne" : "Niewystarczające dane"} ·
                algorytm {indicator.version}
              </li>
            ))}
            {evidence.facts.map((fact) => (
              <li key={fact.ref} id={evidenceIds.get(fact.ref)}>
                <strong>{FACT_NAMES[fact.field] ?? fact.field}</strong>:{" "}
                {fact.availability === "AVAILABLE" && fact.value !== null
                  ? [fact.value, fact.currency ?? fact.unit]
                      .filter(Boolean)
                      .join(" ")
                  : (AVAILABILITY[fact.availability] ?? "Brak danych")}
                {fact.source ? ` · ${fact.source}` : " · źródło nieznane"}
                {fact.feed ? ` · ${fact.feed}` : ""}
                {fact.provider_venue ? ` · ${fact.provider_venue}` : ""}
                {" · "}
                {FRESHNESS[fact.freshness ?? "UNKNOWN"] ?? "Nieznane"}
                {" · "}
                {fact.as_of ? (
                  <time dateTime={fact.as_of}>{fact.as_of}</time>
                ) : (
                  "czas obserwacji nieznany"
                )}
              </li>
            ))}
          </ul>
        </details>
      )}
      <h3>Użycie modeli i koszt</h3>
      {!usage && <p role="status">Ładowanie rozliczeń…</p>}
      {usage?.kind === "error" && (
        <p role="status">Rozliczenia niedostępne. Koszt nieznany.</p>
      )}
      {usagePage?.results.length === 0 && (
        <p>Brak zarejestrowanych wywołań dla tej analizy.</p>
      )}
      {!!usagePage?.results.length && (
        <div className="table-wrap">
          <table>
            <caption className="sr-only">Wywołania modeli tej analizy</caption>
            <thead>
              <tr>
                <th scope="col">Krok / próba</th>
                <th scope="col">Model</th>
                <th scope="col">Status</th>
                <th scope="col">Tokeny (wejście / wyjście)</th>
                <th scope="col">Koszt</th>
                <th scope="col">Zarezerwowano</th>
              </tr>
            </thead>
            <tbody>
              {usagePage.results.map((item) => (
                <tr key={item.id}>
                  <th scope="row">
                    {item.step_key} / {item.attempt}
                  </th>
                  <td>{item.actual_model ?? item.model}</td>
                  <td>{USAGE_OUTCOME[item.outcome]}</td>
                  <td>
                    {item.prompt_tokens ?? "—"} /{" "}
                    {item.completion_tokens ?? "—"}
                  </td>
                  <td>{usd(item.cost_usd)}</td>
                  <td>{usd(item.reserved_usd)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {(offset > 0 || usagePage?.next_offset != null) && (
        <div className="pagination">
          <button
            type="button"
            className="secondary-action"
            disabled={offset === 0 || !usagePage}
            onClick={() => changePage(Math.max(0, offset - 20))}
          >
            Poprzednie rozliczenia
          </button>
          <button
            type="button"
            className="secondary-action"
            disabled={usagePage?.next_offset == null}
            onClick={() => {
              if (usagePage?.next_offset != null)
                changePage(usagePage.next_offset);
            }}
          >
            Następne rozliczenia
          </button>
        </div>
      )}
    </div>
  );
}

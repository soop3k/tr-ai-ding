import { Fragment, useEffect, useRef, useState } from "react";
import type { components } from "../../generated/api";
import { ApiError, json } from "../../shared/api";
import { date } from "../../shared/formatting";

type Quote = components["schemas"]["MarketQuote"];
type Fundamentals = components["schemas"]["MarketFundamentals"];
type Read<T> = { value: T; error?: never } | { error: string; value?: never };

async function read<T>(path: string, signal: AbortSignal): Promise<Read<T>> {
  try {
    return {
      value: await json<T>(
        await fetch(path, { credentials: "same-origin", signal }),
      ),
    };
  } catch (error) {
    if (error instanceof ApiError) {
      if (error.status === 422)
        return { error: "Dostawca nie obsługuje tego odczytu." };
      if (error.status === 429)
        return { error: "Limit żądań. Spróbuj ponownie później." };
      if (error.status === 503)
        return { error: "Źródło niedostępne lub nieskonfigurowane." };
      if (error.status === 401 || error.status === 403)
        return { error: "Brak uprawnień." };
    }
    return { error: "Nie można pobrać danych. Spróbuj ponownie." };
  }
}

function Provenance({ snapshot }: { snapshot: Quote | Fundamentals }) {
  const {
    source,
    as_of,
    currency,
    provider_symbol,
    provider_venue,
    feed,
    freshness,
  } = snapshot;
  const freshnessLabel =
    freshness === "FRESH"
      ? "Aktualne"
      : freshness === "STALE"
        ? "Nieaktualne"
        : "Nieznana";
  return (
    <dl className="details-list">
      <dt>Źródło</dt>
      <dd>{source}</dd>
      <dt>Symbol dostawcy / rynek</dt>
      <dd>
        {provider_symbol} / {provider_venue}
      </dd>
      <dt>Kanał</dt>
      <dd>{feed.toUpperCase()}</dd>
      <dt>Waluta</dt>
      <dd>{currency}</dd>
      <dt>Stan na</dt>
      <dd>{date(as_of)}</dd>
      <dt>Aktualność</dt>
      <dd>{freshnessLabel}</dd>
    </dl>
  );
}

function field(
  value: unknown,
  availability: string | undefined,
  unit?: string,
) {
  if (availability === "UNSUPPORTED") return "Pole nieobsługiwane";
  if (
    availability !== "AVAILABLE" ||
    (typeof value !== "string" && typeof value !== "number")
  )
    return "Brak danych";
  return unit ? `${value} ${unit}` : value;
}

const quoteFields = [
  ["price", "Cena"],
  ["bid", "Kupno"],
  ["ask", "Sprzedaż"],
] as const;

const fundamentalsFields = [
  ["market_cap", "Kapitalizacja"],
  ["sector", "Sektor"],
  ["industry", "Branża"],
] as const;

export function MarketDetails({ instrumentId }: { instrumentId: string }) {
  const [quote, setQuote] = useState<Read<Quote> | null>(null);
  const [fundamentals, setFundamentals] = useState<Read<Fundamentals> | null>(
    null,
  );
  const [loading, setLoading] = useState(false);
  const request = useRef<AbortController | null>(null);
  useEffect(() => () => request.current?.abort(), []);

  async function load() {
    if (loading) return;
    const controller = new AbortController();
    request.current = controller;
    const signal = AbortSignal.any([
      controller.signal,
      AbortSignal.timeout(15000),
    ]);
    setQuote(null);
    setFundamentals(null);
    setLoading(true);
    const path = `/api/v1/instruments/${instrumentId}`;
    const [nextQuote, nextFundamentals] = await Promise.all([
      read<Quote>(`${path}/quote`, signal),
      read<Fundamentals>(`${path}/fundamentals`, signal),
    ]);
    if (controller.signal.aborted) return;
    setQuote(nextQuote);
    setFundamentals(nextFundamentals);
    setLoading(false);
  }

  const quoteSnapshot = quote?.value;

  return (
    <section
      className="market-details"
      aria-labelledby="market-details-title"
      aria-busy={loading}
    >
      <div className="panel-heading">
        <h3 id="market-details-title">Notowanie i fundamenty</h3>
        <button
          type="button"
          className="secondary-action"
          onClick={() => void load()}
          disabled={loading}
        >
          Pobierz dane rynkowe
        </button>
      </div>
      {loading && <p role="status">Ładowanie danych rynkowych…</p>}
      {quote && (
        <div className="detail-card">
          <h4>Notowanie</h4>
          {quote.error && <p role="alert">{quote.error}</p>}
          {quoteSnapshot && (
            <>
              <Provenance snapshot={quoteSnapshot} />
              <dl className="details-list">
                {quoteFields.map(([key, label]) => (
                  <Fragment key={key}>
                    <dt>{label}</dt>
                    <dd>
                      {field(
                        quoteSnapshot[key],
                        quoteSnapshot.field_availability[key],
                        quoteSnapshot.currency,
                      )}
                    </dd>
                  </Fragment>
                ))}
                <dt>Podstawa ceny</dt>
                <dd>
                  {quoteSnapshot.price_basis === "BID_ASK_MIDPOINT"
                    ? "Środek spreadu"
                    : "Notowanie dostawcy"}
                </dd>
                <dt>Opóźnienie</dt>
                <dd>
                  {quoteSnapshot.delayed === null
                    ? "Nieznane"
                    : quoteSnapshot.delayed
                      ? "Opóźnione"
                      : "Bez zgłoszonego opóźnienia"}
                </dd>
              </dl>
            </>
          )}
        </div>
      )}
      {fundamentals && (
        <div className="detail-card">
          <h4>Dane fundamentalne</h4>
          {fundamentals.error && <p role="alert">{fundamentals.error}</p>}
          {fundamentals.value && <Provenance snapshot={fundamentals.value} />}
          <dl className="details-list">
            {fundamentalsFields.map(([key, label]) => {
              const value = fundamentals.value;
              const availability = value?.field_availability[key];
              const provenance = value?.field_provenance?.[key];
              return (
                <Fragment key={key}>
                  <dt>{label}</dt>
                  <dd>
                    {field(value?.values[key], availability, value?.units[key])}
                    {availability === "AVAILABLE" && provenance && (
                      <small className="field-provenance">
                        {provenance.source}
                        {provenance.endpoint && ` · ${provenance.endpoint}`}
                        {" · "}
                        {provenance.as_of
                          ? date(provenance.as_of)
                          : "czas nieznany"}
                      </small>
                    )}
                  </dd>
                </Fragment>
              );
            })}
          </dl>
        </div>
      )}
    </section>
  );
}

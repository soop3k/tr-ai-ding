import { type FormEvent, useRef, useState } from "react";
import type { components } from "../../generated/api";
import { ApiError, mutate } from "../../shared/api";
import { date, makeIdempotencyKey } from "../../shared/formatting";
import { InstrumentPicker } from "./InstrumentPicker";
import { MarketDetails } from "../source-data/MarketDetails";
import { useSources } from "../source-data/useSources";
import { StatusBadge } from "../../shared/StatusBadge";

type ImportRequest = components["schemas"]["MarketImportRequest"];
type Accepted = components["schemas"]["JobAccepted"];

const UUID = /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i;
const DAY_MS = 86_400_000;
const MAX_RANGE_DAYS = 366;
function importError(error: unknown) {
  if (error instanceof ApiError) {
    switch (error.status) {
      case 400:
        return "Żądanie importu jest nieprawidłowe.";
      case 401:
      case 403:
        return "Brak uprawnień do zlecania importu.";
      case 404:
        return "Nie znaleziono zarejestrowanego instrumentu.";
      case 422:
        return "Wybrany rynek nie jest zweryfikowany dla tego instrumentu i dostawcy.";
      case 429:
        return "Limit żądań. Spróbuj ponownie później.";
    }
  }
  return "Nie udało się potwierdzić zlecenia. Spróbuj ponownie.";
}

export function MarketImportForm() {
  const [instrument, setInstrument] = useState<
    components["schemas"]["RegisteredInstrument"] | null
  >(null);
  const { sources, loading, error: sourceError, refresh } = useSources();
  const [interval, setInterval] = useState<ImportRequest["interval"]>("1D");
  const [fromDate, setFromDate] = useState("");
  const [toDate, setToDate] = useState("");
  const [jobId, setJobId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const intent = useRef<{ key: string; fingerprint: string } | null>(null);

  const source = sources?.find(({ id, primary }) =>
    instrument ? id === instrument.provider_mapping.provider : primary,
  );
  const feed = source?.feed;
  const twelveData = feed === "twelve_data";
  const intervals = source?.intervals ?? [];
  const selectedInterval = intervals.includes(interval)
    ? interval
    : intervals[0];
  const verifiedWindow =
    source?.feed === "twelve_data" &&
    instrument &&
    source.status === "UP" &&
    !source.stale &&
    source.provider_symbol &&
    source.provider_venue &&
    source.provider_symbol === instrument.provider_mapping.provider_symbol &&
    source.provider_venue === instrument.provider_mapping.venue &&
    source.coverage_start &&
    source.coverage_end &&
    Date.parse(source.coverage_start) < Date.parse(source.coverage_end)
      ? { from_date: source.coverage_start, to_date: source.coverage_end }
      : null;
  const hasDates = !!(fromDate || toDate);
  const from = fromDate ? Date.parse(fromDate) : NaN;
  const to = toDate ? Date.parse(toDate) + DAY_MS : NaN;
  const validDates = to > from && to - from <= MAX_RANGE_DAYS * DAY_MS;
  const selectedWindow = validDates
    ? {
        from_date: new Date(from).toISOString(),
        to_date: new Date(to).toISOString(),
      }
    : null;
  const range = hasDates ? selectedWindow : verifiedWindow;
  const sourceAvailable =
    !!source?.configured &&
    !loading &&
    !sourceError &&
    !!feed &&
    !!selectedInterval &&
    (!instrument ||
      !source.instrument_types ||
      source.instrument_types.includes(instrument.type));
  const available =
    sourceAvailable && (!hasDates || validDates) && (!twelveData || !!range);

  function resetResult() {
    setError(null);
    setJobId(null);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (
      !available ||
      submitting ||
      jobId ||
      !instrument ||
      !feed ||
      !selectedInterval
    )
      return;

    const request: ImportRequest = {
      instrument_id: instrument.id,
      provider_venue: instrument.provider_mapping.venue,
      interval: selectedInterval,
      feed,
      adjustment: "raw",
      ...(range ?? {}),
    };
    const fingerprint = JSON.stringify(request);
    if (intent.current?.fingerprint !== fingerprint)
      intent.current = { key: makeIdempotencyKey(), fingerprint };

    setSubmitting(true);
    setError(null);
    try {
      const job = await mutate<Accepted>(
        "/api/v1/imports",
        intent.current.key,
        request,
      );
      if (!UUID.test(job.job_id)) throw new Error("Unconfirmed job");
      setJobId(job.job_id);
      intent.current = null;
    } catch (error) {
      setError(importError(error));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section
      className="diagnostic-panel"
      aria-labelledby="market-import-heading"
    >
      <h2 id="market-import-heading">Import historyczny</h2>
      <p className="muted">
        Import wymaga zarejestrowanego instrumentu. Ceny bez korekt. Kanał SIP
        wymaga uprawnień u dostawcy.
      </p>
      {loading && <p role="status">Ładowanie statusu źródeł…</p>}
      {sourceError && (
        <p role="alert">
          Nie można potwierdzić statusu źródeł.{" "}
          <button type="button" className="secondary-action" onClick={refresh}>
            Ponów odczyt źródeł
          </button>
        </p>
      )}
      {source && (
        <p className="muted">
          {source.name}{" "}
          <StatusBadge
            status={source.configured ? source.status : "Brak kluczy"}
          />
          {(source.stale || sourceError) && " (nieaktualne)"}
          {" · "}
          <a className="text-link" href="/settings/sources">
            Zobacz status i testy źródeł
          </a>
        </p>
      )}
      {source?.configured && !twelveData && (
        <p className="muted">Domyślny zakres Alpaca: ostatnie 30 dni.</p>
      )}
      {twelveData && verifiedWindow && (
        <p className="muted">
          Zweryfikowany zakres Twelve Data:{" "}
          <time dateTime={verifiedWindow.from_date}>
            {date(verifiedWindow.from_date)}
          </time>{" "}
          –{" "}
          <time dateTime={verifiedWindow.to_date}>
            {date(verifiedWindow.to_date)}
          </time>
          .
        </p>
      )}
      {twelveData && !verifiedWindow && !hasDates && (
        <p className="muted">
          Wybierz zakres dat dla tego instrumentu. Dostępność danych sprawdzi
          zadanie importu.
        </p>
      )}
      {!loading && !sourceAvailable && (
        <p className="muted">
          Import wymaga skonfigurowanego źródła obsługującego ten instrument.
        </p>
      )}
      <InstrumentPicker
        available={!submitting}
        forImport
        searchProviders={sources?.filter((item) => item.configured)}
        onRegister={(_, value) => {
          setInstrument(value);
          resetResult();
        }}
      />
      {instrument && (
        <>
          <p>
            Instrument: {instrument.ticker} · {instrument.exchange} ·{" "}
            {instrument.currency} · {instrument.type} · ID{" "}
            <code>{instrument.id}</code>
          </p>
          <p className="muted">
            Mapowanie źródła: {instrument.provider_mapping.provider} ·{" "}
            {instrument.provider_mapping.provider_symbol} ·{" "}
            {instrument.provider_mapping.venue}
          </p>
          <MarketDetails key={instrument.id} instrumentId={instrument.id} />
        </>
      )}
      <form onSubmit={(event) => void submit(event)} aria-busy={submitting}>
        <fieldset className="filter-row" disabled={submitting}>
          <legend className="label">Parametry importu</legend>
          <label htmlFor="market-interval">Interwał</label>
          <select
            id="market-interval"
            value={selectedInterval ?? ""}
            onChange={(event) => {
              const selected = intervals.find(
                (value) => value === event.target.value,
              );
              if (selected) setInterval(selected);
              resetResult();
            }}
          >
            {intervals.map((value) => (
              <option key={value}>{value}</option>
            ))}
          </select>
          <span>Kanał danych: {feed?.toUpperCase() ?? "—"}</span>
          <label htmlFor="market-from">Od (UTC)</label>
          <input
            id="market-from"
            type="date"
            value={fromDate}
            max={toDate || undefined}
            onChange={(event) => {
              setFromDate(event.target.value);
              resetResult();
            }}
          />
          <label htmlFor="market-to">Do (UTC, włącznie)</label>
          <input
            id="market-to"
            type="date"
            value={toDate}
            min={fromDate || undefined}
            onChange={(event) => {
              setToDate(event.target.value);
              resetResult();
            }}
          />
        </fieldset>
        {hasDates && !validDates && (
          <p role="status">Podaj obie daty i zakres od 1 do 366 dni.</p>
        )}
        <button
          type="submit"
          className="primary-action market-import-submit"
          disabled={!available || !instrument || submitting || !!jobId}
        >
          Zleć import
        </button>
      </form>
      {submitting && (
        <p className="muted" role="status">
          Przekazywanie zlecenia…
        </p>
      )}
      {error && (
        <p className="error-message" role="alert">
          {error}
        </p>
      )}
      {jobId && (
        <div className="links-panel">
          <span role="status">Przyjęto zlecenie do przetworzenia.</span>
          <a
            className="text-link"
            href={`/agents?job=${encodeURIComponent(jobId)}`}
          >
            Sprawdź postęp importu
          </a>
        </div>
      )}
    </section>
  );
}

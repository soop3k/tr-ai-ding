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
const isoSeconds = (value: Date) => value.toISOString().replace(".000Z", "Z");
// Daily providers may publish the latest completed session with a delay. Keep
// the visible preset at one day while giving the provider a short lookback to
// find that last available daily candle.
const presetLookbackDays = (value: string) =>
  value === "1d"
    ? 7
    : value === "1w"
      ? 7
      : value === "1m"
        ? 31
        : value === "1y"
          ? 365
          : value === "5y"
            ? 1826
            : 3650;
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
  const [intervalSelection, setIntervalSelection] = useState<
    ImportRequest["interval"] | "ALL"
  >("1D");
  const [rangeSelections, setRangeSelections] = useState(["source"]);
  const [fromDate, setFromDate] = useState("");
  const [toDate, setToDate] = useState("");
  const [jobIds, setJobIds] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const intent = useRef<{ key: string; fingerprint: string } | null>(null);

  const source = sources?.find(({ id, primary }) =>
    instrument ? id === instrument.provider_mapping.provider : primary,
  );
  const feed = source?.feed;
  const twelveData = feed === "twelve_data";
  const intervals = source?.intervals ?? [];
  const selectedIntervals =
    intervalSelection === "ALL"
      ? intervals
      : intervals.includes(intervalSelection)
        ? [intervalSelection]
        : intervals.slice(0, 1);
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
  const customRangeSelected = rangeSelections.includes("custom");
  const hasDates = customRangeSelected && !!(fromDate || toDate);
  const from = fromDate ? Date.parse(fromDate) : NaN;
  const to = toDate ? Date.parse(toDate) + DAY_MS : NaN;
  const validDates = to > from && to - from <= 3650 * DAY_MS;
  const selectedWindow = validDates
    ? {
        from_date: new Date(from).toISOString(),
        to_date: new Date(to).toISOString(),
      }
    : null;
  const presetRanges = rangeSelections.map((selection) => {
    if (selection === "source") return verifiedWindow;
    if (selection === "custom") return selectedWindow;
    const days = presetLookbackDays(selection);
    const end = new Date();
    return {
      from_date: new Date(end.getTime() - days * DAY_MS).toISOString(),
      to_date: end.toISOString(),
    };
  });
  const rangesAvailable =
    presetRanges.length > 0 &&
    (!twelveData || presetRanges.every((value) => !!value));
  const sourceAvailable =
    !!source?.configured &&
    !loading &&
    !sourceError &&
    !!feed &&
    selectedIntervals.length > 0 &&
    (!instrument ||
      !source.instrument_types ||
      source.instrument_types.includes(instrument.type));
  const available =
    sourceAvailable && (!customRangeSelected || validDates) && rangesAvailable;

  function resetResult() {
    setError(null);
    setJobIds([]);
  }

  function toggleRange(value: string) {
    setRangeSelections((current) => {
      if (value === "source") return ["source"];
      const withoutSource = current.filter(
        (selection) => selection !== "source",
      );
      if (withoutSource.includes(value)) {
        const next = withoutSource.filter((selection) => selection !== value);
        return next.length > 0 ? next : ["source"];
      }
      return [...withoutSource, value];
    });
    if (value === "source") {
      setFromDate("");
      setToDate("");
      resetResult();
      return;
    }
    if (value === "custom") {
      resetResult();
      return;
    }
    resetResult();
  }

  function requestWindows(
    range: { from_date: string; to_date: string } | null,
  ) {
    if (!hasDates) return [range];
    if (!range) return [undefined];
    const start = new Date(range.from_date).getTime();
    const end = new Date(range.to_date).getTime();
    if (end - start <= 366 * DAY_MS) return [range];
    const windows: { from_date: string; to_date: string }[] = [];
    let cursor = start;
    while (cursor < end) {
      const next = Math.min(cursor + 366 * DAY_MS, end);
      windows.push({
        from_date: isoSeconds(new Date(cursor)),
        to_date: isoSeconds(new Date(next)),
      });
      cursor = next;
    }
    return windows;
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (
      !available ||
      submitting ||
      jobIds.length > 0 ||
      !instrument ||
      !feed ||
      !selectedIntervals.length
    )
      return;

    setSubmitting(true);
    setError(null);
    try {
      const windows = presetRanges.flatMap((value) => requestWindows(value));
      const multiRequest = selectedIntervals.length * windows.length > 1;
      const jobs = await Promise.all(
        selectedIntervals.flatMap((selected) =>
          windows.map(async (window) => {
            const request: ImportRequest = {
              instrument_id: instrument.id,
              provider_venue: instrument.provider_mapping.venue,
              interval: selected,
              feed,
              adjustment: "raw",
              ...(window ?? {}),
            };
            const fingerprint = JSON.stringify(request);
            if (!multiRequest && intent.current?.fingerprint !== fingerprint)
              intent.current = { key: makeIdempotencyKey(), fingerprint };
            const key = multiRequest
              ? makeIdempotencyKey()
              : (intent.current?.key ?? makeIdempotencyKey());
            const job = await mutate<Accepted>("/api/v1/imports", key, request);
            if (!UUID.test(job.job_id)) throw new Error("Unconfirmed job");
            return job.job_id;
          }),
        ),
      );
      setJobIds(jobs);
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
            value={intervalSelection}
            onChange={(event) => {
              setIntervalSelection(
                event.target.value as ImportRequest["interval"] | "ALL",
              );
              resetResult();
            }}
          >
            <option value="ALL">Wszystkie interwały</option>
            {intervals.map((value) => (
              <option key={value}>{value}</option>
            ))}
          </select>
          <span>Wybrane: {selectedIntervals.join(", ") || "—"}</span>
          <span>Kanał danych: {feed?.toUpperCase() ?? "—"}</span>
          <span className="label">Okresy</span>
          <span className="market-range-options" aria-label="Okresy importu">
            {[
              ["source", "Domyślny zakres źródła"],
              ["1d", "1 dzień"],
              ["1w", "1 tydzień"],
              ["1m", "1 miesiąc"],
              ["1y", "1 rok"],
              ["5y", "5 lat"],
              ["10y", "10 lat"],
              ["custom", "Własny zakres"],
            ].map(([value, label]) => (
              <label key={value}>
                <input
                  type="checkbox"
                  checked={rangeSelections.includes(value)}
                  onChange={() => toggleRange(value)}
                />
                {label}
              </label>
            ))}
          </span>
          <span className="muted">
            Zakresy dłuższe niż rok są dzielone na kilka zleceń importu.
          </span>
          <label htmlFor="market-from">Od (UTC)</label>
          <input
            id="market-from"
            type="date"
            value={fromDate}
            max={toDate || undefined}
            onChange={(event) => {
              setRangeSelections((current) =>
                current.includes("custom")
                  ? current
                  : [
                      ...current.filter((selection) => selection !== "source"),
                      "custom",
                    ],
              );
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
              setRangeSelections((current) =>
                current.includes("custom")
                  ? current
                  : [
                      ...current.filter((selection) => selection !== "source"),
                      "custom",
                    ],
              );
              setToDate(event.target.value);
              resetResult();
            }}
          />
        </fieldset>
        {hasDates && !validDates && (
          <p role="status">Podaj obie daty i zakres od 1 dnia do 10 lat.</p>
        )}
        <button
          type="submit"
          className="primary-action market-import-submit"
          disabled={
            !available || !instrument || submitting || jobIds.length > 0
          }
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
      {jobIds.length > 0 && (
        <div className="links-panel">
          <span role="status">Przyjęto {jobIds.length} zleceń importu.</span>
          {jobIds.map((id, index) => (
            <a
              className="text-link"
              key={id}
              href={`/agents?job=${encodeURIComponent(id)}`}
            >
              {jobIds.length === 1
                ? "Sprawdź postęp importu"
                : `Sprawdź postęp · ${index + 1}`}
            </a>
          ))}
        </div>
      )}
    </section>
  );
}

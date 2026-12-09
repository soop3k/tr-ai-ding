import { type FormEvent, useRef, useState } from "react";
import type { components } from "../../generated/marketApi";
import { ApiError, mutate } from "../../shared/api";
import { makeIdempotencyKey } from "../../shared/formatting";
import { InstrumentPicker } from "./InstrumentPicker";

type ImportRequest = components["schemas"]["MarketImportRequest"];
type Accepted = components["schemas"]["JobAccepted"];

const UUID = /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i;
const INTERVALS = [
  "1D",
  "1h",
  "15m",
  "5m",
] as const satisfies readonly ImportRequest["interval"][];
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
      case 429:
        return "Limit żądań. Spróbuj ponownie później.";
    }
  }
  return "Nie udało się potwierdzić zlecenia. Spróbuj ponownie.";
}

export function MarketImportForm({
  available,
  feed = "iex",
}: {
  available: boolean;
  feed?: NonNullable<ImportRequest["feed"]>;
}) {
  const [instrument, setInstrument] = useState<string | null>(null);
  const [interval, setInterval] = useState<ImportRequest["interval"]>("1D");
  const [jobId, setJobId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const intent = useRef<{ key: string; fingerprint: string } | null>(null);

  function resetResult() {
    setError(null);
    setJobId(null);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!available || submitting || jobId || !instrument) return;

    const request: ImportRequest = {
      instrument_id: instrument,
      interval,
      feed,
      adjustment: "raw",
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
        Import wymaga zarejestrowanego instrumentu. Zakres: ostatnie 30 dni,
        ceny bez korekt. Kanał SIP wymaga uprawnień u dostawcy.
      </p>
      {!available && (
        <p className="muted">
          Import wymaga potwierdzonej konfiguracji źródła.
        </p>
      )}
      <InstrumentPicker
        available={available && !submitting}
        onRegister={(id) => {
          setInstrument(id);
          resetResult();
        }}
      />
      <form onSubmit={(event) => void submit(event)} aria-busy={submitting}>
        <fieldset className="filter-row" disabled={!available || submitting}>
          <legend className="label">Parametry importu</legend>
          <label htmlFor="market-interval">Interwał</label>
          <select
            id="market-interval"
            value={interval}
            onChange={(event) => {
              const selected = INTERVALS.find(
                (value) => value === event.target.value,
              );
              if (selected) setInterval(selected);
              resetResult();
            }}
          >
            {INTERVALS.map((value) => (
              <option key={value}>{value}</option>
            ))}
          </select>
          <span>Kanał danych: {feed.toUpperCase()}</span>
        </fieldset>
        <button
          type="submit"
          className="primary-action"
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

import { type FormEvent, useState } from "react";
import type { components } from "../../generated/marketApi";
import { ApiError, json, mutate } from "../../shared/api";
import { makeIdempotencyKey } from "../../shared/formatting";

type Match = components["schemas"]["InstrumentSearchMatch"];
type Registered = components["schemas"]["RegisteredInstrument"];
const SYMBOL = /^[a-z0-9][a-z0-9._-]{0,31}$/i;
const UUID = /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i;

function pickerError(error: unknown, fallback: string) {
  if (error instanceof ApiError) {
    if (error.status === 401 || error.status === 403)
      return "Brak uprawnień do operacji na instrumentach.";
    if (error.status === 429) return "Limit żądań. Spróbuj ponownie później.";
    if (error.status === 503)
      return "Usługa weryfikacji instrumentów jest niedostępna.";
  }
  return fallback;
}

export function InstrumentPicker({
  available,
  onRegister,
}: {
  available: boolean;
  onRegister: (id: string | null) => void;
}) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<Match[] | null>(null);
  const [selection, setSelection] = useState<number | null>(null);
  const [registered, setRegistered] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  function invalidate() {
    onRegister(null);
    setRegistered(null);
    setError(null);
  }

  async function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!available || pending) return;
    invalidate();
    setResults(null);
    setSelection(null);
    const symbol = query.trim();
    if (!SYMBOL.test(symbol)) {
      setError("Podaj poprawny symbol instrumentu.");
      return;
    }
    setPending(true);
    try {
      const result = await json<{ results: Match[] }>(
        await fetch(
          `/api/v1/instruments/search?${new URLSearchParams({ q: symbol })}`,
          {
            credentials: "same-origin",
            signal: AbortSignal.timeout(15000),
          },
        ),
      );
      setResults(result.results);
    } catch (error) {
      setError(pickerError(error, "Nie udało się wyszukać instrumentów."));
    } finally {
      setPending(false);
    }
  }

  async function register() {
    const match = selection === null ? null : results?.[selection];
    if (!available || pending || !match?.type || registered) return;
    setError(null);
    setPending(true);
    try {
      const result = await mutate<Registered>(
        "/api/v1/instruments",
        makeIdempotencyKey(),
        {
          provider: match.provider,
          provider_symbol: match.symbol,
          exchange: match.exchange,
          type: match.type,
        },
      );
      if (!UUID.test(result.id)) throw new Error("Unconfirmed instrument");
      setRegistered(match.symbol);
      onRegister(result.id);
    } catch (error) {
      setError(
        pickerError(
          error,
          "Nie udało się zweryfikować i zarejestrować instrumentu.",
        ),
      );
    } finally {
      setPending(false);
    }
  }

  const disabled = !available || pending;
  return (
    <div aria-busy={pending}>
      <form className="filter-row" onSubmit={(event) => void search(event)}>
        <label htmlFor="market-symbol">Symbol instrumentu</label>
        <input
          id="market-symbol"
          value={query}
          required
          maxLength={32}
          disabled={disabled}
          onChange={(event) => {
            setQuery(event.target.value);
            setResults(null);
            setSelection(null);
            invalidate();
          }}
        />
        <button type="submit" className="secondary-action" disabled={disabled}>
          Szukaj instrumentu
        </button>
      </form>
      {results?.length === 0 && (
        <p role="status">Brak zweryfikowanych instrumentów.</p>
      )}
      {!!results?.length && (
        <fieldset disabled={disabled}>
          <legend>Wyniki wyszukiwania</legend>
          {results.map((item, index) => (
            <div key={`${item.symbol}:${item.exchange}:${item.type}`}>
              <label>
                <input
                  type="radio"
                  name="market-instrument"
                  disabled={!item.type}
                  checked={selection === index}
                  onChange={() => {
                    setSelection(index);
                    invalidate();
                  }}
                />
                {item.symbol} · {item.exchange} ·{" "}
                {item.type === "US_EQUITY"
                  ? "Instrument z USA (bez podtypu)"
                  : (item.type ?? "Niezweryfikowany typ")}{" "}
                — {item.name}
              </label>
            </div>
          ))}
          <button
            type="button"
            className="secondary-action"
            disabled={selection === null || !!registered}
            onClick={() => void register()}
          >
            Zarejestruj instrument
          </button>
        </fieldset>
      )}
      {pending && <p role="status">Weryfikacja instrumentu…</p>}
      {error && (
        <p className="error-message" role="alert">
          {error}
        </p>
      )}
      {registered && <p role="status">Zarejestrowano {registered}.</p>}
    </div>
  );
}

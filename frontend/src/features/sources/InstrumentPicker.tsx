import { type FormEvent, useEffect, useId, useRef, useState } from "react";
import type { components } from "../../generated/api";
import { ApiError, json, mutate } from "../../shared/api";
import { makeIdempotencyKey } from "../../shared/formatting";

type Match = components["schemas"]["InstrumentSearchMatch"];
type Registered = components["schemas"]["RegisteredInstrument"];
type Registration = components["schemas"]["RegisterInstrumentRequest"];
type Provider = components["schemas"]["Source"]["id"];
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
  initialQuery = "",
  forImport = false,
  searchProviders = [],
}: {
  available: boolean;
  onRegister: (id: string | null, instrument: Registered | null) => void;
  initialQuery?: string;
  forImport?: boolean;
  searchProviders?: readonly { id: Provider; name: string }[];
}) {
  const pickerId = useId();
  const [query, setQuery] = useState(initialQuery);
  const [provider, setProvider] = useState<Provider | "">("");
  const [results, setResults] = useState<Match[] | null>(null);
  const [selection, setSelection] = useState<number | null>(null);
  const [registered, setRegistered] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const searchRequest = useRef<AbortController | null>(null);
  const registrationKey = useRef<string | null>(null);
  useEffect(() => () => searchRequest.current?.abort(), []);

  function invalidate() {
    onRegister(null, null);
    setRegistered(null);
    setError(null);
    registrationKey.current = null;
  }

  async function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!available || pending) return;
    invalidate();
    setResults(null);
    setSelection(null);
    const q = query.trim();
    if (!/^[a-z0-9][a-z0-9 .&'_-]{0,31}$/i.test(q)) {
      setError("Wpisz poprawny symbol lub nazwę instrumentu (maks. 32 znaki).");
      return;
    }
    const controller = new AbortController();
    searchRequest.current = controller;
    setPending(true);
    try {
      const params = new URLSearchParams({ q, limit: "20" });
      if (!forImport) params.set("provider", "ALPACA");
      else if (provider) params.set("provider", provider);
      const result = await json<{ results: Match[] }>(
        await fetch(`/api/v1/instruments/search?${params}`, {
          credentials: "same-origin",
          signal: AbortSignal.any([
            controller.signal,
            AbortSignal.timeout(15000),
          ]),
        }),
      );
      if (!controller.signal.aborted) setResults(result.results);
    } catch (error) {
      if (!controller.signal.aborted)
        setError(pickerError(error, "Nie udało się wyszukać instrumentów."));
    } finally {
      if (!controller.signal.aborted) setPending(false);
    }
  }

  async function register() {
    const match = selection === null ? null : results?.[selection];
    if (!available || pending || !match?.type || registered) return;
    setError(null);
    setPending(true);
    try {
      const key =
        registrationKey.current ??
        (registrationKey.current = makeIdempotencyKey());
      const request: Registration = {
        provider: match.provider,
        provider_symbol: match.symbol,
        exchange: match.exchange,
        type: match.type,
        currency: match.currency,
      };
      const result = await mutate<Registered>(
        "/api/v1/instruments",
        key,
        request,
      );
      if (
        !UUID.test(result.id) ||
        result.provider_mapping.provider !== match.provider ||
        result.provider_mapping.provider_symbol !== match.symbol ||
        result.provider_mapping.venue !== match.exchange ||
        !result.exchange ||
        result.type !== match.type ||
        result.currency !== match.currency
      )
        throw new Error("Unconfirmed instrument");
      setRegistered(match.symbol);
      registrationKey.current = null;
      onRegister(result.id, result);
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
        {forImport && searchProviders.length > 0 && (
          <label>
            Źródło wyszukiwania{" "}
            <select
              value={provider}
              disabled={disabled}
              onChange={(event) => {
                setProvider(
                  searchProviders.find(({ id }) => id === event.target.value)
                    ?.id ?? "",
                );
                setResults(null);
                setSelection(null);
                invalidate();
              }}
            >
              <option value="">Automatyczne</option>
              {searchProviders.map(({ id, name }) => (
                <option value={id} key={id}>
                  {name}
                </option>
              ))}
            </select>
          </label>
        )}
        <label htmlFor={pickerId}>
          {forImport
            ? "Symbol lub nazwa instrumentu do importu"
            : "Symbol instrumentu"}
        </label>
        <input
          id={pickerId}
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
          {forImport ? "Szukaj instrumentu do importu" : "Szukaj instrumentu"}
        </button>
      </form>
      {results?.length === 0 && (
        <p role="status">Brak zweryfikowanych instrumentów.</p>
      )}
      {!!results?.length && (
        <fieldset disabled={disabled}>
          <legend>Wyniki wyszukiwania</legend>
          {results.map((item, index) => (
            <div
              key={`${item.provider}:${item.symbol}:${item.exchange}:${item.currency}:${item.type}`}
            >
              <label>
                <input
                  type="radio"
                  name={pickerId}
                  disabled={!item.type}
                  checked={selection === index}
                  onChange={() => {
                    setSelection(index);
                    invalidate();
                  }}
                />
                {item.symbol} · {item.exchange} · {item.currency} ·{" "}
                {item.provider} ·{" "}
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
            {forImport ? "Dodaj instrument do importu" : "Dodaj instrument"}
          </button>
        </fieldset>
      )}
      {pending && <p role="status">Weryfikacja instrumentu…</p>}
      {error && (
        <p className="error-message" role="alert">
          {error}
        </p>
      )}
      {registered && <p role="status">Dodano {registered}.</p>}
    </div>
  );
}

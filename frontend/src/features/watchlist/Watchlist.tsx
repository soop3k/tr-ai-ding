import { useEffect, useState } from "react";
import { InstrumentPicker } from "../sources/InstrumentPicker";
import { csrf } from "../../shared/api";

type Instrument = {
  id: string;
  ticker: string;
  name: string;
  exchange: string;
  currency: string;
  type: string;
};

type Entry = {
  id: string;
  instrument: Instrument;
  monitor_mode: "FULL" | "TECHNICAL" | "OFF";
  price: string | null;
  change_percent: string | null;
  price_interval: string | null;
  price_at: string | null;
  stale: boolean | null;
  last_analysis: { status: string; created_at: string } | null;
  rsi?: number | null;
  rvol?: number | null;
};

type Page<T> = { results: T[]; has_more: boolean; next_offset: number | null };

async function read<T>(response: Response): Promise<T> {
  if (!response.ok) throw new Error("Request failed");
  return (await response.json()) as T;
}

export function Watchlist() {
  const [entries, setEntries] = useState<Entry[]>([]);
  const [matches, setMatches] = useState<Instrument[]>([]);
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);
  const [offset, setOffset] = useState(0);
  const [hasMore, setHasMore] = useState(false);
  const [providerSearch, setProviderSearch] = useState(false);

  const load = async (pageOffset = offset) => {
    setLoading(true);
    try {
      const page = await read<Page<Entry>>(
        await fetch(`/api/v1/watchlist?limit=25&offset=${pageOffset}`, {
          credentials: "same-origin",
        }),
      );
      setEntries(page.results);
      setOffset(pageOffset);
      setHasMore(page.has_more);
      setError(null);
    } catch {
      setError("Nie udało się odczytać obserwowanych instrumentów.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  useEffect(() => {
    const value = query.trim();
    if (!value) {
      setMatches([]);
      return;
    }
    const timer = window.setTimeout(() => {
      void fetch(`/api/v1/instruments?q=${encodeURIComponent(value)}&limit=10`)
        .then((response) => read<{ results: Instrument[] }>(response))
        .then((result) => setMatches(result.results))
        .catch(() => setMatches([]));
    }, 250);
    return () => window.clearTimeout(timer);
  }, [query]);

  const add = async (instrument: Instrument) => {
    setAdding(true);
    try {
      const token = await csrf();
      await read<Entry>(
        await fetch("/api/v1/watchlist", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": token.csrf_token,
          },
          credentials: "same-origin",
          body: JSON.stringify({ instrument_id: instrument.id }),
        }),
      );
      setQuery("");
      setMatches([]);
      setProviderSearch(false);
      await load();
    } catch {
      setError("Nie udało się dodać instrumentu.");
    } finally {
      setAdding(false);
    }
  };

  const addRegistered = async (id: string, instrument: Instrument) => {
    await add({ ...instrument, id });
  };

  const remove = async (entry: Entry) => {
    if (!window.confirm(`Usunąć ${entry.instrument.ticker} z obserwowanych?`))
      return;
    try {
      const token = await csrf();
      const response = await fetch(`/api/v1/watchlist/${entry.id}`, {
        method: "DELETE",
        headers: { "X-CSRFToken": token.csrf_token },
        credentials: "same-origin",
      });
      if (!response.ok) throw new Error("Request failed");
      setEntries((current) => current.filter((item) => item.id !== entry.id));
    } catch {
      setError("Nie udało się usunąć wpisu.");
    }
  };

  const updateMode = async (
    entry: Entry,
    monitor_mode: Entry["monitor_mode"],
  ) => {
    try {
      const token = await csrf();
      const updated = await read<Entry>(
        await fetch(`/api/v1/watchlist/${entry.id}`, {
          method: "PATCH",
          headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": token.csrf_token,
          },
          credentials: "same-origin",
          body: JSON.stringify({ monitor_mode }),
        }),
      );
      setEntries((current) =>
        current.map((item) => (item.id === entry.id ? updated : item)),
      );
    } catch {
      setError("Nie udało się zapisać trybu monitorowania.");
    }
  };

  return (
    <section className="workspace-page" aria-labelledby="watchlist-title">
      <div className="page-heading">
        <div>
          <p className="eyebrow">UI-04 · OBSERWOWANE</p>
          <h1 id="watchlist-title">Obserwowane instrumenty</h1>
          <p className="muted">
            Ręczna lista. Dodanie nie uruchamia importu ani analizy.
          </p>
        </div>
        <button
          type="button"
          className="secondary-action"
          onClick={() => void load()}
        >
          Odśwież
        </button>
      </div>
      <div className="workspace-toolbar">
        <label>
          Dodaj instrument
          <input
            aria-label="Szukaj lokalnie"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Ticker lub nazwa"
          />
        </label>
        <span className="toolbar-hint">
          Wyszukiwanie lokalne · bez automatycznego importu
        </span>
        {matches.length > 0 && (
          <div
            className="search-results"
            role="listbox"
            aria-label="Wyniki katalogu"
          >
            {matches.map((instrument) => (
              <button
                type="button"
                role="option"
                key={instrument.id}
                disabled={adding}
                onClick={() => void add(instrument)}
              >
                <strong>{instrument.ticker}</strong> {instrument.name} ·{" "}
                {instrument.exchange} · {instrument.currency}
              </button>
            ))}
          </div>
        )}
        {query.trim() && matches.length === 0 && !providerSearch && (
          <div className="search-handoff">
            <span className="muted">Brak lokalnego wyniku.</span>
            <button
              type="button"
              className="secondary-action"
              onClick={() => setProviderSearch(true)}
            >
              Szukaj u dostawcy
            </button>
          </div>
        )}
      </div>
      {providerSearch && (
        <div className="provider-search panel">
          <div className="panel-heading">
            <h2>Jawne wyszukiwanie u dostawcy</h2>
            <button
              type="button"
              className="link-button"
              onClick={() => setProviderSearch(false)}
            >
              Zamknij
            </button>
          </div>
          <InstrumentPicker
            available
            initialQuery={query.trim()}
            onRegister={(id, instrument) => {
              if (id && instrument) void addRegistered(id, instrument);
            }}
          />
          <p className="muted">
            Wyszukiwanie u dostawcy jest uruchamiane wyłącznie po kliknięciu.
          </p>
        </div>
      )}
      {error && (
        <p className="form-error" role="alert">
          {error}
        </p>
      )}
      {loading ? (
        <p role="status">Ładowanie obserwowanych…</p>
      ) : entries.length === 0 ? (
        <div className="empty-state">
          <h2>Brak obserwowanych instrumentów</h2>
          <p>Wyszukaj zarejestrowany instrument, aby dodać go do listy.</p>
        </div>
      ) : (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Instrument</th>
                <th>Cena</th>
                <th>Zmiana</th>
                <th>RSI</th>
                <th>RVOL</th>
                <th>Aktualność</th>
                <th>Analiza</th>
                <th>Monitoring</th>
                <th>Akcje</th>
              </tr>
            </thead>
            <tbody>
              {entries.map((entry) => (
                <tr key={entry.id}>
                  <td>
                    <a
                      href={`/analysis/${entry.instrument.id}?ticker=${encodeURIComponent(entry.instrument.ticker)}`}
                    >
                      {entry.instrument.ticker}
                    </a>
                    <small>
                      {entry.instrument.name} · {entry.instrument.exchange}
                    </small>
                  </td>
                  <td>
                    {entry.price ?? "N/D"}
                    {entry.price_interval && (
                      <small>{entry.price_interval}</small>
                    )}
                  </td>
                  <td>
                    {entry.change_percent == null
                      ? "N/D"
                      : `${Number(entry.change_percent).toFixed(2)}%`}
                  </td>
                  <td>
                    {entry.rsi == null ? "N/D" : Number(entry.rsi).toFixed(1)}
                  </td>
                  <td>
                    {entry.rvol == null ? "N/D" : Number(entry.rvol).toFixed(2)}
                  </td>
                  <td>
                    {entry.stale == null
                      ? "N/D"
                      : entry.stale
                        ? "Nieaktualne"
                        : "Zapisane"}
                  </td>
                  <td>{entry.last_analysis?.status ?? "Brak"}</td>
                  <td>
                    <select
                      aria-label={`Monitoring ${entry.instrument.ticker}`}
                      value={entry.monitor_mode}
                      onChange={(event) =>
                        void updateMode(
                          entry,
                          event.target.value as Entry["monitor_mode"],
                        )
                      }
                    >
                      <option value="FULL">Full</option>
                      <option value="TECHNICAL">Technical</option>
                      <option value="OFF">Off</option>
                    </select>
                  </td>
                  <td>
                    <button
                      type="button"
                      className="link-button"
                      onClick={() => void remove(entry)}
                    >
                      Usuń
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {!loading && (entries.length > 0 || offset > 0) && (
        <div className="pagination" aria-label="Paginacja obserwowanych">
          <button
            type="button"
            className="secondary-action"
            disabled={offset === 0 || loading}
            onClick={() => void load(Math.max(0, offset - 25))}
          >
            Poprzednia
          </button>
          <span className="muted">
            Wpisy {offset + 1}–{offset + entries.length}
          </span>
          <button
            type="button"
            className="secondary-action"
            disabled={!hasMore || loading}
            onClick={() => void load(offset + 25)}
          >
            Następna
          </button>
        </div>
      )}
    </section>
  );
}

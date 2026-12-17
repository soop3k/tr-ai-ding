import { useEffect, useState } from "react";
import { csrf } from "../../shared/api";

type Layer =
  | "ema20"
  | "ema50"
  | "sma20"
  | "sma50"
  | "rsi"
  | "macd"
  | "atr"
  | "volume"
  | "rvol"
  | "support_resistance";
type SettingsValue = {
  preset: "INTRADAY" | "SWING";
  main_interval: string;
  confirmation_interval: string;
  main_history_days: number;
  confirmation_history_days: number;
  monitor_mode: "FULL" | "TECHNICAL" | "OFF";
  last_instrument_id: string | null;
  layers: { main: Layer[]; confirmation: Layer[] };
};
type SettingsResponse = { version: number; values: SettingsValue };
type Budget = {
  daily: { remaining_usd: string | null };
  monthly: { remaining_usd: string | null };
};
type Tab = "analysis" | "ai" | "interface";

const INTERVALS = ["5m", "15m", "1h", "1D"];
const LAYERS: { id: Layer; label: string }[] = [
  { id: "ema20", label: "EMA20" },
  { id: "ema50", label: "EMA50" },
  { id: "sma20", label: "SMA20" },
  { id: "sma50", label: "SMA50" },
  { id: "rsi", label: "RSI14" },
  { id: "macd", label: "MACD" },
  { id: "atr", label: "ATR14" },
  { id: "volume", label: "Wolumen" },
  { id: "rvol", label: "RVOL20" },
  { id: "support_resistance", label: "Wsparcie i opór" },
];

function presetValues(preset: SettingsValue["preset"]): Partial<SettingsValue> {
  return preset === "SWING"
    ? {
        main_interval: "1h",
        main_history_days: 60,
        confirmation_interval: "1D",
        confirmation_history_days: 365,
      }
    : {
        main_interval: "5m",
        main_history_days: 30,
        confirmation_interval: "1h",
        confirmation_history_days: 60,
      };
}

export function Settings({
  mode = "settings",
}: {
  mode?: "settings" | "configuration";
}) {
  const [saved, setSaved] = useState<SettingsResponse | null>(null);
  const [draft, setDraft] = useState<SettingsValue | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [budget, setBudget] = useState<Budget | null>(null);
  const [tab, setTab] = useState<Tab>("analysis");
  useEffect(() => {
    void Promise.all([fetch("/api/v1/settings"), fetch("/api/v1/llm/budget")])
      .then(async ([settingsResponse, budgetResponse]) => {
        if (!settingsResponse.ok) throw new Error("settings");
        const value = (await settingsResponse.json()) as SettingsResponse;
        setSaved(value);
        setDraft(value.values);
        if (budgetResponse.ok)
          setBudget((await budgetResponse.json()) as Budget);
      })
      .catch(() => setMessage("Nie udało się odczytać ustawień."));
  }, []);
  if (!draft || !saved)
    return (
      <section className="workspace-page">
        <p role="status">Ładowanie ustawień…</p>
        {message && (
          <p className="form-error" role="alert">
            {message}
          </p>
        )}
      </section>
    );
  const dirty = JSON.stringify(saved.values) !== JSON.stringify(draft);
  const update = <K extends keyof SettingsValue>(
    key: K,
    value: SettingsValue[K],
  ) => setDraft((current) => current && { ...current, [key]: value });
  const updatePreset = (preset: SettingsValue["preset"]) =>
    setDraft(
      (current) => current && { ...current, preset, ...presetValues(preset) },
    );
  const toggleLayer = (series: "main" | "confirmation", layer: Layer) =>
    setDraft((current) => {
      if (!current) return current;
      const active = current.layers[series].includes(layer);
      return {
        ...current,
        layers: {
          ...current.layers,
          [series]: active
            ? current.layers[series].filter((item) => item !== layer)
            : [...current.layers[series], layer],
        },
      };
    });
  const save = async () => {
    try {
      const token = await csrf();
      const response = await fetch("/api/v1/settings", {
        method: "PATCH",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": token.csrf_token,
        },
        credentials: "same-origin",
        body: JSON.stringify({ version: saved.version, values: draft }),
      });
      if (!response.ok) throw new Error("save");
      const value = (await response.json()) as SettingsResponse;
      setSaved(value);
      setDraft(value.values);
      setMessage("Ustawienia zapisane.");
    } catch {
      setMessage("Ustawienia odrzucone. Sprawdź wartości i spróbuj ponownie.");
    }
  };
  const configuration = mode === "configuration";
  return (
    <section className="workspace-page" aria-labelledby="settings-title">
      <div className="page-heading">
        <div>
          <p className="eyebrow">
            {configuration
              ? "UI-08 · KONFIGURACJA ANALIZY"
              : "UI-17 · USTAWIENIA"}
          </p>
          <h1 id="settings-title">
            {configuration ? "Konfiguracja analizy" : "Ustawienia"}
          </h1>
          <p className="muted">
            {configuration
              ? "Dobierz serie, warstwy i tryb uruchomienia dla nowej analizy."
              : "Preferencje są trwałe i nie zmieniają zapisanych analiz."}
          </p>
        </div>
      </div>
      <nav className="tabs" aria-label="Zakładki ustawień">
        {(
          [
            ["analysis", "Analiza"],
            ["ai", "AI"],
            ["interface", "Interfejs"],
          ] as const
        ).map(([id, label]) => (
          <button
            key={id}
            type="button"
            className={tab === id ? "on" : ""}
            onClick={() => setTab(id)}
          >
            {label}
          </button>
        ))}
      </nav>
      {tab === "analysis" && (
        <div className="settings-grid">
          <article className="panel">
            <h2>Domyślna konfiguracja</h2>
            <div className="settings-form">
              <label>
                Preset
                <select
                  value={draft.preset}
                  onChange={(event) =>
                    updatePreset(event.target.value as SettingsValue["preset"])
                  }
                >
                  <option value="INTRADAY">Intraday</option>
                  <option value="SWING">Swing</option>
                </select>
              </label>
              <label>
                Tryb domyślny
                <select
                  value={draft.monitor_mode}
                  onChange={(event) =>
                    update(
                      "monitor_mode",
                      event.target.value as SettingsValue["monitor_mode"],
                    )
                  }
                >
                  <option value="TECHNICAL">Technical</option>
                  <option value="FULL">Full</option>
                  <option value="OFF">Off</option>
                </select>
              </label>
            </div>
          </article>
          <article className="panel">
            <h2>Serie analizy</h2>
            <div className="settings-form">
              <label>
                Główny interwał
                <select
                  value={draft.main_interval}
                  onChange={(event) =>
                    update("main_interval", event.target.value)
                  }
                >
                  {INTERVALS.map((item) => (
                    <option key={item}>{item}</option>
                  ))}
                </select>
              </label>
              <label>
                Historia główna (dni)
                <input
                  type="number"
                  min="1"
                  max="1827"
                  value={draft.main_history_days}
                  onChange={(event) =>
                    update("main_history_days", Number(event.target.value))
                  }
                />
              </label>
              <label>
                Potwierdzający interwał
                <select
                  value={draft.confirmation_interval}
                  onChange={(event) =>
                    update("confirmation_interval", event.target.value)
                  }
                >
                  {INTERVALS.map((item) => (
                    <option key={item}>{item}</option>
                  ))}
                </select>
              </label>
              <label>
                Historia potwierdzająca (dni)
                <input
                  type="number"
                  min="1"
                  max="1827"
                  value={draft.confirmation_history_days}
                  onChange={(event) =>
                    update(
                      "confirmation_history_days",
                      Number(event.target.value),
                    )
                  }
                />
              </label>
            </div>
          </article>
        </div>
      )}
      {tab === "ai" && (
        <article className="panel">
          <h2>Budżet i trasy AI</h2>
          <p className="muted">
            Limity i klucze są tylko do odczytu. Analiza techniczna nie wymaga
            AI.
          </p>
          {budget ? (
            <div className="settings-grid">
              <div>
                <span className="muted">Dziennie pozostało</span>
                <strong>{budget.daily.remaining_usd ?? "N/D"}</strong>
              </div>
              <div>
                <span className="muted">Miesięcznie pozostało</span>
                <strong>{budget.monthly.remaining_usd ?? "N/D"}</strong>
              </div>
            </div>
          ) : (
            <p className="muted">
              Budżet AI niedostępny lub nie skonfigurowany.
            </p>
          )}
          <a className="text-link" href="/settings/sources">
            Źródła i trasy modeli
          </a>
        </article>
      )}
      {tab === "interface" && (
        <div className="settings-grid">
          <article className="panel">
            <h2>Warstwy główne</h2>
            {LAYERS.map(({ id, label }) => (
              <label className="setting-check" key={id}>
                <input
                  type="checkbox"
                  checked={draft.layers.main.includes(id)}
                  onChange={() => toggleLayer("main", id)}
                />
                {label}
              </label>
            ))}
          </article>
          <article className="panel">
            <h2>Warstwy potwierdzające</h2>
            {LAYERS.map(({ id, label }) => (
              <label className="setting-check" key={id}>
                <input
                  type="checkbox"
                  checked={draft.layers.confirmation.includes(id)}
                  onChange={() => toggleLayer("confirmation", id)}
                />
                {label}
              </label>
            ))}
          </article>
        </div>
      )}
      <div className="heading-actions">
        <button
          type="button"
          className="secondary-action"
          disabled={!dirty}
          onClick={() => {
            setDraft(saved.values);
            setMessage("Zmiany odrzucone.");
          }}
        >
          Odrzuć
        </button>
        <button
          type="button"
          className="primary-action"
          disabled={!dirty}
          onClick={() => void save()}
        >
          {configuration ? "Uruchom analizę" : "Zapisz"}
        </button>
      </div>
      {dirty && (
        <p className="muted" role="status">
          Masz niezapisane zmiany.
        </p>
      )}
      {message && <p role="status">{message}</p>}
    </section>
  );
}

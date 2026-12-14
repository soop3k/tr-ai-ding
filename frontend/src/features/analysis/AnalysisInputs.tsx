import type { Dispatch, SetStateAction } from "react";
import type { components } from "../../generated/api";

type Configuration = components["schemas"]["AnalysisConfiguration"];
type Interval = components["schemas"]["TechnicalRunRequest"]["interval"];
export type Indicators = Record<string, Record<string, number>>;
const INTERVALS = ["5m", "15m", "1h", "1D"] as const;

const INDICATOR_NAMES = new Map([
  ["volume_mean", "Średni wolumen"],
  ["relative_volume", "Wolumen względny"],
  ["support_resistance", "Wsparcie i opór"],
]);

const INDICATOR_DESCRIPTIONS = new Map([
  ["sma", "Średnia cen zamknięcia z wybranego okresu."],
  ["ema", "Średnia dająca większą wagę nowszym cenom zamknięcia."],
  ["rsi", "Siła wzrostów względem spadków na skali od 0 do 100."],
  ["macd", "Różnica dwóch średnich EMA, linia sygnału i histogram."],
  ["atr", "Typowy zakres wahań ceny z uwzględnieniem luk."],
  ["volume_mean", "Średnia wolumenu z wybranego okresu."],
  ["relative_volume", "Wolumen świecy podzielony przez średni wolumen."],
  [
    "support_resistance",
    "Poziomy ceny wyznaczone z lokalnych dołków i szczytów.",
  ],
]);

const PARAMETER_LABELS = new Map([
  ["period", "Okres (świece)"],
  ["fast_period", "Okres szybki"],
  ["slow_period", "Okres wolny"],
  ["signal_period", "Okres sygnału"],
  ["lookback", "Liczba świec wstecz"],
]);

export function indicatorLabel(key: string) {
  return (
    INDICATOR_NAMES.get(key) ??
    key.replace(/^(sma|ema)_(\d+)$/, "$1$2").toUpperCase()
  );
}

export function indicatorParameterLabel(key: string) {
  return PARAMETER_LABELS.get(key) ?? key.replaceAll("_", " ");
}

export function AnalysisInputs({
  configuration,
  disabled,
  interval,
  setInterval,
  historyDays,
  setHistoryDays,
  selected,
  setSelected,
  maxDays = 366,
  scopeNote = "Analiza wykorzystuje dostępne zamknięte świece, w tym dane pobrane na potrzeby zadania.",
}: {
  configuration: Configuration | null;
  disabled: boolean;
  interval: Interval;
  setInterval: (interval: Interval) => void;
  historyDays: number;
  setHistoryDays: (days: number) => void;
  selected: Indicators;
  setSelected: Dispatch<SetStateAction<Indicators>>;
  maxDays?: number;
  scopeNote?: string;
}) {
  const maxInputCandles = configuration?.max_input_candles;
  return (
    <>
      <fieldset
        className="technical-controls"
        disabled={!configuration || disabled}
      >
        <legend className="label">Zakres danych</legend>
        <label>
          Interwał
          <select
            value={interval}
            onChange={(event) => setInterval(event.target.value as Interval)}
          >
            {INTERVALS.map((value) => (
              <option key={value}>{value}</option>
            ))}
          </select>
        </label>
        <label>
          Liczba dni
          <input
            type="number"
            min={1}
            max={maxDays}
            value={historyDays}
            onChange={(event) =>
              setHistoryDays(
                Math.max(1, Math.min(maxDays, Number(event.target.value))),
              )
            }
          />
        </label>
        <p className="muted">
          {scopeNote} Konfiguracja: {configuration?.config_version ?? "—"}.
        </p>
        {maxInputCandles !== undefined && (
          <p className="muted">
            Limit analizy: {maxInputCandles.toLocaleString("pl-PL")} zamkniętych
            świec. Przy większej liczbie świec wybierz krótszy zakres danych.
          </p>
        )}
      </fieldset>
      <fieldset
        className="indicator-controls"
        disabled={!configuration || disabled}
      >
        <legend className="label">Wskaźniki i parametry</legend>
        <div className="indicator-grid">
          {Object.entries(configuration?.indicators ?? {}).map(
            ([name, spec]) => {
              const checked = Object.hasOwn(selected, name);
              const description = INDICATOR_DESCRIPTIONS.get(
                name.replace(/_\d+$/, ""),
              );
              return (
                <div
                  className="indicator-card"
                  data-selected={checked}
                  key={name}
                >
                  <label className="indicator-choice">
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={(event) =>
                        setSelected((value) => {
                          if (!event.target.checked) {
                            const next = { ...value };
                            delete next[name];
                            return next;
                          }
                          return { ...value, [name]: { ...spec.defaults } };
                        })
                      }
                    />
                    <span className="indicator-name">
                      <strong>{indicatorLabel(name)}</strong>
                      {description && <span>{description}</span>}
                    </span>
                  </label>
                  {checked && (
                    <div className="parameter-row">
                      {Object.entries(spec.parameters).map(
                        ([parameter, bound]) => (
                          <label key={parameter}>
                            {indicatorParameterLabel(parameter)}
                            <input
                              type="number"
                              min={bound.minimum}
                              max={bound.maximum}
                              step={1}
                              value={
                                selected[name]?.[parameter] ??
                                spec.defaults[parameter] ??
                                bound.minimum
                              }
                              onChange={(event) =>
                                setSelected((value) => ({
                                  ...value,
                                  [name]: {
                                    ...value[name],
                                    [parameter]: Number(event.target.value),
                                  },
                                }))
                              }
                            />
                          </label>
                        ),
                      )}
                    </div>
                  )}
                </div>
              );
            },
          )}
        </div>
      </fieldset>
    </>
  );
}

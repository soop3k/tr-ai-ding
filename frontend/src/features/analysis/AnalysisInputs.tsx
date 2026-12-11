import type { Dispatch, SetStateAction } from "react";
import type { components } from "../../generated/api";

type Configuration = components["schemas"]["AnalysisConfiguration"];
type Interval = components["schemas"]["TechnicalRunRequest"]["interval"];
export type Indicators = Record<string, Record<string, number>>;
const INTERVALS = ["5m", "15m", "1h", "1D"] as const;

export function indicatorLabel(key: string) {
  return key.replace(/^(sma|ema)_(\d+)$/, "$1$2").toUpperCase();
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
  scopeNote = "Wykorzystywane są dostępne zamknięte świece. Braki w danych nie są uzupełniane;",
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
        {configuration &&
          Object.entries(configuration.indicators).map(([name, spec]) => {
            const checked = Object.hasOwn(selected, name);
            return (
              <div className="indicator-row" key={name}>
                <label>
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
                  />{" "}
                  {indicatorLabel(name)}{" "}
                  <span className="muted">
                    ({spec.unit}; algorytm {spec.algorithm_version})
                  </span>
                </label>
                {checked && (
                  <div className="parameter-row">
                    {Object.entries(spec.parameters).map(
                      ([parameter, bound]) => (
                        <label key={parameter}>
                          {parameter}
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
          })}
      </fieldset>
    </>
  );
}

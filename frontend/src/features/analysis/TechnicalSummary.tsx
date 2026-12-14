import type { CSSProperties, ReactNode } from "react";
import {
  type Indicator,
  indicatorName,
  latest,
  numberText,
  numeric,
  parameters,
  percentage,
  percentOf,
  record,
  utc,
  valueText,
} from "./technicalReportData";

function Section({
  title,
  children,
  wide = false,
}: {
  title: string;
  children: ReactNode;
  wide?: boolean;
}) {
  return (
    <section
      className={wide ? "report-section report-wide" : "report-section"}
      aria-label={title}
    >
      <h4>{title}</h4>
      {children}
    </section>
  );
}

function Metric({
  label,
  value,
  unit,
  whole,
}: {
  label: string;
  value: number;
  unit?: string;
  whole?: boolean;
}) {
  return (
    <div className="report-metric">
      <span>{label}</span>
      <strong>
        {whole ? numberText(value, 0) : valueText(value)}
        {unit && <small>{unit}</small>}
      </strong>
    </div>
  );
}

type AxisPoint = { label: string; value: number; tone: string };

function PriceAxis({ points, label }: { points: AxisPoint[]; label: string }) {
  if (points.length < 2) return null;
  const min = Math.min(...points.map(({ value }) => value));
  const max = Math.max(...points.map(({ value }) => value));
  return (
    <figure className="report-axis" aria-label={label}>
      <div className="report-axis-track" aria-hidden="true">
        {points.map(({ label: name, value, tone }, index) => (
          <span
            className={`report-axis-point ${tone}`}
            key={name}
            style={
              {
                "--position": `${min === max ? 50 : 5 + (90 * (value - min)) / (max - min)}%`,
                "--row": `${35 + (index % 3) * 15}%`,
              } as CSSProperties
            }
          />
        ))}
      </div>
      <figcaption className="sr-only">
        {points
          .map(({ label: name, value }) => `${name} ${valueText(value)}`)
          .join(" · ")}
      </figcaption>
    </figure>
  );
}

const TREND_TONES = ["tone-blue", "tone-purple", "tone-green", "tone-amber"];

function Trend({
  averages,
  close,
  currency,
}: {
  averages: AxisPoint[];
  close?: number;
  currency?: string;
}) {
  return (
    <Section title="Trend">
      <div className="report-trend">
        <div className="report-trend-head" aria-hidden="true">
          <span>Średnia</span>
          <span>Wartość</span>
          <span>Od średniej</span>
        </div>
        {averages.map(({ label, value, tone }) => {
          const distance =
            close === undefined ? undefined : percentOf(close - value, value);
          return (
            <div className={`report-trend-row ${tone}`} key={label}>
              <span>{label}</span>
              <strong>
                {valueText(value)}
                {currency && <small>{currency}</small>}
              </strong>
              {distance !== undefined && (
                <span title="Odległość ceny zamknięcia od średniej">
                  {percentage(distance, true)}
                </span>
              )}
            </div>
          );
        })}
      </div>
      {close !== undefined && (
        <PriceAxis
          label="Cena na tle średnich kroczących"
          points={[
            ...averages,
            { label: "Zamknięcie", value: close, tone: "tone-close" },
          ]}
        />
      )}
    </Section>
  );
}

function Momentum({
  rsi,
  value,
  macd,
  currency,
}: {
  rsi?: Indicator;
  value?: number;
  macd?: Indicator;
  currency?: string;
}) {
  const point = macd ? latest(macd) : {};
  const components = record(point.components);
  const series = [
    ["MACD", numeric(components.macd) ?? numeric(point.value)],
    ["Linia sygnału", numeric(components.signal)],
    ["Histogram", numeric(components.histogram)],
  ] as const;
  const hasMacd = series.some(([, amount]) => amount !== undefined);
  if (value === undefined && !hasMacd) return null;
  return (
    <Section title="Momentum">
      {rsi && value !== undefined && (
        <div className="report-momentum">
          <Metric label={indicatorName(rsi)} value={value} />
          <div
            className="report-rsi"
            role="meter"
            aria-label={indicatorName(rsi)}
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={value}
          >
            <span style={{ left: `${value}%` }} />
          </div>
          <div className="report-rsi-labels">
            <span>0</span>
            <span>30</span>
            <span>70</span>
            <span>100</span>
          </div>
        </div>
      )}
      {macd && hasMacd && (
        <div className="report-macd">
          <div className="report-metrics">
            {series.map(([label, amount]) =>
              amount === undefined ? null : (
                <Metric
                  key={label}
                  label={label}
                  value={amount}
                  unit={currency}
                />
              ),
            )}
          </div>
          <p className="report-note">{parameters(macd)}</p>
        </div>
      )}
    </Section>
  );
}

function Volatility({
  item,
  value,
  close,
  currency,
}: {
  item: Indicator;
  value: number;
  close?: number;
  currency?: string;
}) {
  const relative = percentOf(value, close);
  return (
    <Section title="Zmienność">
      <div className="report-metrics">
        <Metric label={indicatorName(item)} value={value} unit={currency} />
        {relative !== undefined && (
          <Metric label="ATR / zamknięcie" value={relative} unit="%" />
        )}
      </div>
    </Section>
  );
}

function Volume({
  mean,
  average,
  relative,
  ratio,
  lastVolume,
}: {
  mean?: Indicator;
  average?: number;
  relative?: Indicator;
  ratio?: number;
  lastVolume?: number;
}) {
  const scale = ratio === undefined ? undefined : Math.max(2, ratio);
  return (
    <Section title="Wolumen">
      <div className="report-metrics">
        {lastVolume !== undefined && (
          <Metric label="Ostatnia świeca" value={lastVolume} whole />
        )}
        {mean && average !== undefined && (
          <Metric label={indicatorName(mean)} value={average} whole />
        )}
        {relative && ratio !== undefined && (
          <Metric label={indicatorName(relative)} value={ratio} unit="×" />
        )}
      </div>
      {ratio !== undefined && scale !== undefined && ratio >= 0 && (
        <figure
          className="report-rvol"
          aria-label={`RVOL ${valueText(ratio)} razy średni wolumen`}
        >
          <div className="report-rvol-track" aria-hidden="true">
            <span
              className="report-rvol-value"
              style={{ width: `${(ratio / scale) * 100}%` }}
            />
            <span
              className="report-rvol-baseline"
              style={{ left: `${100 / scale}%` }}
            />
          </div>
          <figcaption>
            <span>0</span>
            <span>1× · średni wolumen</span>
            <span>{numberText(scale)}×</span>
          </figcaption>
        </figure>
      )}
    </Section>
  );
}

function Levels({
  item,
  close,
  currency,
}: {
  item: Indicator;
  close?: number;
  currency?: string;
}) {
  const values = record(latest(item).components);
  const support = numeric(values.support);
  const resistance = numeric(values.resistance);
  if (support === undefined && resistance === undefined) return null;
  const levels = [
    { label: "Wsparcie", key: "support", value: support, tone: "tone-green" },
    { label: "Zamknięcie", key: "close", value: close, tone: "tone-close" },
    { label: "Opór", key: "resistance", value: resistance, tone: "tone-amber" },
  ].flatMap(({ value, ...level }) =>
    value === undefined ? [] : [{ ...level, value }],
  );
  return (
    <Section title="Wsparcie i opór" wide>
      <div className="report-levels">
        {levels.map(({ label, key, value, tone }) => {
          const distance =
            close !== undefined && key !== "close"
              ? percentOf(Math.abs(value - close), close)
              : undefined;
          const timestamp = values[`${key}_timestamp`];
          return (
            <div key={key} className={tone}>
              <Metric label={label} value={value} unit={currency} />
              {(distance !== undefined || typeof timestamp === "string") && (
                <p className="report-note">
                  {distance !== undefined && (
                    <span>{percentage(distance)} od zamknięcia</span>
                  )}
                  {typeof timestamp === "string" && (
                    <time dateTime={timestamp}>{utc(timestamp)} UTC</time>
                  )}
                </p>
              )}
            </div>
          );
        })}
      </div>
      <PriceAxis label="Cena względem wsparcia i oporu" points={levels} />
      {item.parameters.lookback && (
        <p className="report-note">Zakres {item.parameters.lookback} świec</p>
      )}
    </Section>
  );
}

export function TechnicalSummary({
  results,
  close,
  volume,
  currency,
}: {
  results: Indicator[];
  close?: number;
  volume?: number;
  currency?: string;
}) {
  const trend = results
    .filter(({ indicator }) => /^(sma|ema)(?:_\d+)?$/.test(indicator))
    .sort((a, b) =>
      a.indicator.startsWith("sma") === b.indicator.startsWith("sma")
        ? (a.parameters.period ?? 0) - (b.parameters.period ?? 0)
        : a.indicator.startsWith("sma")
          ? -1
          : 1,
    );
  const averages = trend.flatMap((item, index) => {
    const value = numeric(latest(item).value);
    return value === undefined
      ? []
      : [
          {
            label: indicatorName(item, trend),
            value,
            tone: TREND_TONES[index % TREND_TONES.length],
          },
        ];
  });
  const find = (key: string) => results.find((item) => item.indicator === key);
  const rsi = find("rsi");
  const rsiValue = rsi && numeric(latest(rsi).value);
  const macd = find("macd");
  const atr = find("atr");
  const atrValue = atr && numeric(latest(atr).value);
  const mean = find("volume_mean");
  const average = mean && numeric(latest(mean).value);
  const relative = find("relative_volume");
  const ratio = relative && numeric(latest(relative).value);
  const levels = find("support_resistance");
  return (
    <div className="report-grid">
      {!!averages.length && (
        <Trend averages={averages} close={close} currency={currency} />
      )}
      <Momentum
        rsi={rsi}
        value={
          rsiValue !== undefined && rsiValue >= 0 && rsiValue <= 100
            ? rsiValue
            : undefined
        }
        macd={macd}
        currency={currency}
      />
      {(atrValue !== undefined ||
        average !== undefined ||
        ratio !== undefined ||
        volume !== undefined) && (
        <div className="report-stack">
          {atr && atrValue !== undefined && (
            <Volatility
              item={atr}
              value={atrValue}
              close={close}
              currency={currency}
            />
          )}
          {(average !== undefined ||
            ratio !== undefined ||
            volume !== undefined) && (
            <Volume
              mean={mean}
              average={average}
              relative={relative}
              ratio={ratio}
              lastVolume={volume}
            />
          )}
        </div>
      )}
      {levels && <Levels item={levels} close={close} currency={currency} />}
    </div>
  );
}

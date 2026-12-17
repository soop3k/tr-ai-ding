import { useCallback, useEffect, useRef, useState } from "react";

type Candle = {
  id: number;
  open_time: string;
  open: string;
  high: string;
  low: string;
  close: string;
  volume: string | null;
};
type Provenance = {
  provider: string;
  feed: string;
  adjustment: string;
  currency: string;
  stale: boolean;
};
type CandlePage = {
  candles: Candle[];
  next_cursor: string | null;
  has_more: boolean;
  provenance: Provenance | null;
};
type SnapshotCandle = {
  open_time: string;
  high: string;
  low: string;
  close: string;
  volume: string | null;
};
type Snapshot = {
  id: string;
  interval: string;
  content_hash: string;
  candles: SnapshotCandle[];
  total: number;
};

function chartTime(value: string) {
  return new Intl.DateTimeFormat("pl-PL", {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    timeZone: "UTC",
  }).format(new Date(value));
}

function intervalMilliseconds(interval: string) {
  const match = interval.match(/^(\d+)(m|h|D)$/);
  if (!match) return 86_400_000;
  return (
    Number(match[1]) *
    ({ m: 60_000, h: 3_600_000, D: 86_400_000 } as const)[
      match[2] as "m" | "h" | "D"
    ]
  );
}

function formatIntervalStep(milliseconds: number) {
  if (milliseconds >= 86_400_000) return `${milliseconds / 86_400_000} dzień`;
  if (milliseconds >= 3_600_000) return `${milliseconds / 3_600_000} godz.`;
  return `${milliseconds / 60_000} min`;
}

function PriceChart({
  candles,
  layer,
  windowStart,
  windowEnd,
  sharedStart,
  sharedEnd,
  onPan,
  onZoom,
}: {
  candles: Candle[];
  layer: boolean;
  windowStart: number;
  windowEnd: number;
  sharedStart: number | null;
  sharedEnd: number | null;
  onPan: (fraction: number) => void;
  onZoom: (factor: number, anchor: number) => void;
}) {
  const chartRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const chart = chartRef.current;
    if (!chart) return;
    const handleWheel = (event: WheelEvent) => {
      event.preventDefault();
      event.stopPropagation();
      const bounds = chart.getBoundingClientRect();
      onZoom(
        event.deltaY < 0 ? 0.8 : 1.25,
        (event.clientX - bounds.left) / bounds.width,
      );
    };
    chart.addEventListener("wheel", handleWheel, { passive: false });
    return () => chart.removeEventListener("wheel", handleWheel);
  }, [onZoom]);
  const ownEnd = candles.reduce(
    (latest, candle) => Math.max(latest, Date.parse(candle.open_time)),
    0,
  );
  const end = sharedEnd ?? ownEnd;
  const first =
    sharedStart ??
    candles.reduce(
      (earliest, candle) => Math.min(earliest, Date.parse(candle.open_time)),
      Number.POSITIVE_INFINITY,
    );
  const timeSpan = Math.max(end - first, 1);
  const start = first + (timeSpan * windowStart) / 100;
  const selectedEnd = first + (timeSpan * windowEnd) / 100;
  const ranged = candles.filter((candle) => {
    const time = Date.parse(candle.open_time);
    return time >= start && time <= selectedEnd;
  });
  const visible = ranged.slice(-120);
  const prices = visible.map((candle) => Number(candle.close));
  if (!prices.some(Number.isFinite))
    return <p className="muted">Brak wartości do wykresu.</p>;
  const min = Math.min(
    ...visible.map((candle) => Number(candle.low)).filter(Number.isFinite),
  );
  const max = Math.max(
    ...visible.map((candle) => Number(candle.high)).filter(Number.isFinite),
  );
  const span = max - min || 1;
  const y = (value: number, bottom = 78) =>
    bottom - ((value - min) / span) * 70;
  const x = (index: number) => ((index + 0.5) / visible.length) * 100;
  const ema = visible.reduce<number[]>((values, candle, index) => {
    const close = Number(candle.close);
    const previous = values[index - 1] ?? close;
    values.push(previous + (close - previous) * (2 / 21));
    return values;
  }, []);
  const emaPoints = ema
    .map((value, index) => `${x(index)},${y(value)}`)
    .join(" ");
  return (
    <div
      ref={chartRef}
      className="price-chart"
      aria-label="Wykres świec OHLCV"
      onPointerDown={(event) => {
        event.currentTarget.setPointerCapture(event.pointerId);
        event.currentTarget.dataset.panX = String(event.clientX);
        event.currentTarget.classList.add("is-panning");
      }}
      onPointerMove={(event) => {
        const previous = Number(event.currentTarget.dataset.panX);
        if (!Number.isFinite(previous)) return;
        const delta = event.clientX - previous;
        if (delta === 0) return;
        event.currentTarget.dataset.panX = String(event.clientX);
        onPan(delta / event.currentTarget.clientWidth);
      }}
      onPointerUp={(event) => {
        delete event.currentTarget.dataset.panX;
        event.currentTarget.classList.remove("is-panning");
      }}
      onPointerCancel={(event) => {
        delete event.currentTarget.dataset.panX;
        event.currentTarget.classList.remove("is-panning");
      }}
    >
      <svg viewBox="0 0 100 100" role="img" preserveAspectRatio="none">
        {[8, 30, 52, 74].map((line) => (
          <line
            key={line}
            x1="0"
            x2="100"
            y1={line}
            y2={line}
            className="chart-grid"
            vectorEffect="non-scaling-stroke"
          />
        ))}
        {visible.map((candle, index) => {
          const open = Number(candle.open);
          const close = Number(candle.close);
          const high = Number(candle.high);
          const low = Number(candle.low);
          const width = Math.max(0.35, 38 / visible.length);
          const top = y(Math.max(open, close));
          const height = Math.max(0.7, Math.abs(y(open) - y(close)));
          const volume = candle.volume == null ? 0 : Number(candle.volume);
          const maxVolume = Math.max(
            ...visible.map((item) => Number(item.volume) || 0),
            1,
          );
          return (
            <g
              key={candle.id}
              className={close >= open ? "candle-up" : "candle-down"}
            >
              <line
                x1={x(index)}
                x2={x(index)}
                y1={y(high)}
                y2={y(low)}
                vectorEffect="non-scaling-stroke"
              />
              <rect
                x={x(index) - width / 2}
                y={top}
                width={width}
                height={height}
              />
              <rect
                className="volume-bar"
                x={x(index) - width / 2}
                y={98 - (volume / maxVolume) * 16}
                width={width}
                height={(volume / maxVolume) * 16}
              />
            </g>
          );
        })}
        {layer && (
          <polyline
            points={emaPoints}
            className="chart-overlay"
            fill="none"
            vectorEffect="non-scaling-stroke"
          />
        )}
      </svg>
      <div className="chart-axis" aria-label="Zakres czasu">
        <time dateTime={visible[0]?.open_time}>
          {visible[0] ? chartTime(visible[0].open_time) : "—"}
        </time>
        <span>UTC</span>
        <time dateTime={visible.at(-1)?.open_time}>
          {visible.at(-1) ? chartTime(visible.at(-1)!.open_time) : "—"}
        </time>
      </div>
    </div>
  );
}

function Series({
  instrumentId,
  interval,
  refreshKey,
  windowStart,
  windowEnd,
  sharedStart,
  sharedEnd,
  onBounds,
  onPan,
  onZoom,
}: {
  instrumentId: string;
  interval: string;
  refreshKey: number;
  windowStart: number;
  windowEnd: number;
  sharedStart: number | null;
  sharedEnd: number | null;
  onBounds: (interval: string, candles: Candle[]) => void;
  onPan: (fraction: number) => void;
  onZoom: (factor: number, anchor: number) => void;
}) {
  const [page, setPage] = useState<CandlePage | null>(null);
  const [error, setError] = useState(false);
  const [layer, setLayer] = useState(true);
  useEffect(() => {
    setPage(null);
    setError(false);
    void fetch(
      `/api/v1/instruments/${instrumentId}/candles?interval=${interval}&limit=500`,
    )
      .then((response) => {
        if (!response.ok) throw new Error();
        return response.json() as Promise<CandlePage>;
      })
      .then(setPage)
      .catch(() => setError(true));
  }, [instrumentId, interval, refreshKey]);
  useEffect(() => {
    if (page) onBounds(interval, page.candles);
  }, [interval, onBounds, page]);
  return (
    <article className="terminal-series">
      <div className="panel-heading">
        <h2>{interval}</h2>
        <button
          type="button"
          className="link-button"
          onClick={() => setLayer((value) => !value)}
        >
          {layer ? "Ukryj EMA20" : "Pokaż EMA20"}
        </button>
        {page?.provenance && (
          <small>
            {page.provenance.provider} · {page.provenance.feed} ·{" "}
            {page.provenance.currency}
            {page.provenance.stale ? " · nieaktualne" : " · aktualne"}
          </small>
        )}
      </div>
      {error ? (
        <p className="form-error" role="alert">
          Dane niedostępne.
        </p>
      ) : !page ? (
        <p role="status">Ładowanie świec…</p>
      ) : page.candles.length === 0 ? (
        <p className="muted">Brak zapisanej historii.</p>
      ) : (
        <>
          <PriceChart
            candles={page.candles}
            layer={layer}
            windowStart={windowStart}
            windowEnd={windowEnd}
            sharedStart={sharedStart}
            sharedEnd={sharedEnd}
            onPan={onPan}
            onZoom={onZoom}
          />
        </>
      )}
    </article>
  );
}

export function Terminal({
  instrumentId,
  ticker = "Instrument",
}: {
  instrumentId: string;
  ticker?: string;
}) {
  const [main, setMain] = useState("5m");
  const [confirmation, setConfirmation] = useState("1h");
  const [fallbackNotice, setFallbackNotice] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);
  const [windowStart, setWindowStart] = useState(0);
  const [windowEnd, setWindowEnd] = useState(100);
  const [seriesBounds, setSeriesBounds] = useState<Record<string, Candle[]>>(
    {},
  );
  const [viewMode, setViewMode] = useState<"CURRENT" | "SNAPSHOT">("CURRENT");
  const [history, setHistory] = useState<
    {
      id: string;
      interval: string;
      status: string;
      created_at: string;
      snapshot_url: string;
    }[]
  >([]);
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const onBounds = useCallback((interval: string, candles: Candle[]) => {
    setSeriesBounds((current) => ({ ...current, [interval]: candles }));
  }, []);
  const sharedStart = Object.values(seriesBounds)
    .flat()
    .reduce<number | null>((earliest, candle) => {
      const time = Date.parse(candle.open_time);
      return earliest === null ? time : Math.min(earliest, time);
    }, null);
  const sharedEnd = Object.values(seriesBounds)
    .flat()
    .reduce<number | null>(
      (latest, candle) =>
        Math.max(latest ?? 0, Date.parse(candle.open_time)) || latest,
      null,
    );
  const availableTimes = Array.from(
    new Set(
      Object.values(seriesBounds)
        .flat()
        .map((candle) => Date.parse(candle.open_time)),
    ),
  ).sort((left, right) => left - right);
  const rangeDataPoints = new Set(
    Object.values(seriesBounds)
      .flat()
      .map((candle) => candle.open_time),
  ).size;
  const rangeStep = 100 / Math.max(rangeDataPoints - 1, 1);
  const snapToData = useCallback(
    (value: number) => {
      if (availableTimes.length < 2) return value;
      return availableTimes.reduce((best, _time, index) => {
        const candidate = (index / (availableTimes.length - 1)) * 100;
        return Math.abs(candidate - value) < Math.abs(best - value)
          ? candidate
          : best;
      }, 0);
    },
    [availableTimes],
  );
  const timeForRange = (value: number) => {
    if (!availableTimes.length) return null;
    const index = Math.round((value / 100) * (availableTimes.length - 1));
    return availableTimes[
      Math.max(0, Math.min(index, availableTimes.length - 1))
    ];
  };
  const panRange = useCallback(
    (fraction: number) => {
      const span = windowEnd - windowStart;
      const shift = fraction * span;
      setWindowStart((value) =>
        snapToData(Math.max(0, Math.min(100 - span, value - shift))),
      );
      setWindowEnd((value) =>
        snapToData(Math.max(span, Math.min(100, value - shift))),
      );
    },
    [snapToData, windowEnd, windowStart],
  );
  const zoomRange = useCallback(
    (factor: number, anchor: number) => {
      const currentSpan = windowEnd - windowStart;
      const nextSpan = Math.max(rangeStep, Math.min(100, currentSpan * factor));
      const nextStart = Math.max(
        0,
        Math.min(
          100 - nextSpan,
          windowStart + currentSpan * anchor - nextSpan * anchor,
        ),
      );
      setWindowStart(snapToData(nextStart));
      setWindowEnd(snapToData(nextStart + nextSpan));
    },
    [rangeStep, snapToData, windowEnd, windowStart],
  );
  useEffect(() => {
    let cancelled = false;
    void Promise.all(
      ["5m", "1h"].map((interval) =>
        fetch(
          `/api/v1/instruments/${instrumentId}/candles?interval=${interval}&limit=1`,
        ).then((response) =>
          response.ok
            ? (response.json() as Promise<CandlePage>)
            : Promise.reject(),
        ),
      ),
    )
      .then(async (pages) => {
        if (cancelled || pages.some((page) => page.candles.length > 0)) return;
        const dailyResponse = await fetch(
          `/api/v1/instruments/${instrumentId}/candles?interval=1D&limit=1`,
        );
        if (!dailyResponse.ok || cancelled) return;
        const daily = (await dailyResponse.json()) as CandlePage;
        if (!cancelled && daily.candles.length > 0) {
          setMain("1D");
          setConfirmation("1D");
          setFallbackNotice(true);
        }
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [instrumentId]);
  useEffect(() => {
    void fetch(`/api/v1/analysis/runs?instrument_id=${instrumentId}&limit=10`)
      .then((response) =>
        response.ok
          ? (response.json() as Promise<{ results: typeof history }>)
          : Promise.reject(),
      )
      .then((value) => setHistory(value.results))
      .catch(() => setHistory([]));
  }, [instrumentId]);
  const openSnapshot = async (item: (typeof history)[number]) => {
    try {
      const response = await fetch(`${item.snapshot_url}?limit=500`);
      if (!response.ok) throw new Error();
      setSnapshot((await response.json()) as Snapshot);
      setViewMode("SNAPSHOT");
    } catch {
      setSnapshot(null);
    }
  };
  return (
    <section className="workspace-page" aria-labelledby="terminal-title">
      <div className="page-heading">
        <div>
          <p className="eyebrow">UI-05 · TERMINAL</p>
          <h1 id="terminal-title">Terminal analityczny</h1>
          <p className="muted">
            Odczyt z zapisanej bazy. Widok nie wywołuje dostawcy ani LLM.
          </p>
        </div>
        <div className="heading-actions">
          <button
            type="button"
            className={
              viewMode === "CURRENT" ? "primary-action" : "secondary-action"
            }
            onClick={() => setViewMode("CURRENT")}
          >
            Bieżące dane
          </button>
          <button
            type="button"
            className={
              viewMode === "SNAPSHOT" ? "primary-action" : "secondary-action"
            }
            disabled={!snapshot}
            onClick={() => setViewMode("SNAPSHOT")}
          >
            Snapshot
          </button>
          <label>
            Główny
            <select
              value={main}
              onChange={(event) => setMain(event.target.value)}
            >
              <option>5m</option>
              <option>15m</option>
              <option>1h</option>
              <option>1D</option>
            </select>
          </label>
          <label>
            Potwierdzający
            <select
              value={confirmation}
              onChange={(event) => setConfirmation(event.target.value)}
            >
              <option>5m</option>
              <option>15m</option>
              <option>1h</option>
              <option>1D</option>
            </select>
          </label>
          <button
            type="button"
            className="secondary-action"
            onClick={() => setRefreshKey((value) => value + 1)}
          >
            Odśwież dane
          </button>
          <a
            className="secondary-action"
            href={`/agents?new=technical&instrument=${instrumentId}`}
          >
            Techniczna
          </a>
          <a
            className="secondary-action"
            href={`/agents?new=ai&instrument=${instrumentId}`}
          >
            AI na żądanie
          </a>
        </div>
      </div>
      {fallbackNotice && (
        <p className="data-notice" role="status">
          Brak zapisanych świec dla 5m i 1h. Pokazuję dostępny interwał 1D.
        </p>
      )}
      {viewMode === "CURRENT" ? (
        <div className="terminal-stack">
          <div
            className="chart-range-controls"
            role="group"
            aria-label="Wspólny zakres wykresów"
          >
            <div className="chart-range-heading">
              <strong>{ticker}</strong>
            </div>
            <div className="range-dual" aria-label="Wybór zakresu danych">
              <span className="range-dual-label">Od</span>
              <div className="range-dual-track">
                <input
                  aria-label="Początek zakresu wykresów"
                  type="range"
                  min="0"
                  max="100"
                  step={rangeStep}
                  value={windowStart}
                  disabled={sharedStart === null}
                  onChange={(event) =>
                    setWindowStart(
                      snapToData(
                        Math.min(
                          Number(event.target.value),
                          windowEnd - rangeStep,
                        ),
                      ),
                    )
                  }
                />
                <input
                  aria-label="Koniec zakresu wykresów"
                  type="range"
                  min="0"
                  max="100"
                  step={rangeStep}
                  value={windowEnd}
                  disabled={sharedStart === null}
                  onChange={(event) =>
                    setWindowEnd(
                      snapToData(
                        Math.max(
                          Number(event.target.value),
                          windowStart + rangeStep,
                        ),
                      ),
                    )
                  }
                />
              </div>
              <span className="range-dual-label">Do</span>
            </div>
            <div className="range-ticks" aria-hidden="true">
              {[0, 0.25, 0.5, 0.75, 1].map((point) => {
                const index = Math.round(
                  point * Math.max(availableTimes.length - 1, 0),
                );
                const time = availableTimes[index];
                return (
                  <span key={point}>
                    {time ? chartTime(new Date(time).toISOString()) : "—"}
                  </span>
                );
              })}
            </div>
            <span className="chart-range-value">
              {sharedStart !== null && sharedEnd !== null
                ? `${chartTime(new Date(timeForRange(windowStart) ?? sharedStart).toISOString())} — ${chartTime(new Date(timeForRange(windowEnd) ?? sharedEnd).toISOString())}`
                : "Ładowanie zakresu…"}
              <small>
                Dostępne:{" "}
                {sharedStart !== null && sharedEnd !== null
                  ? `${chartTime(new Date(sharedStart).toISOString())} — ${chartTime(new Date(sharedEnd).toISOString())}`
                  : "—"}{" "}
                · krok:{" "}
                {formatIntervalStep(
                  Math.min(
                    intervalMilliseconds(main),
                    intervalMilliseconds(confirmation),
                  ),
                )}{" "}
                · przewiń, aby przybliżyć
              </small>
            </span>
          </div>
          <Series
            instrumentId={instrumentId}
            interval={main}
            refreshKey={refreshKey}
            windowStart={windowStart}
            windowEnd={windowEnd}
            sharedStart={sharedStart}
            sharedEnd={sharedEnd}
            onBounds={onBounds}
            onPan={panRange}
            onZoom={zoomRange}
          />
          <Series
            instrumentId={instrumentId}
            interval={confirmation}
            refreshKey={refreshKey}
            windowStart={windowStart}
            windowEnd={windowEnd}
            sharedStart={sharedStart}
            sharedEnd={sharedEnd}
            onBounds={onBounds}
            onPan={panRange}
            onZoom={zoomRange}
          />
        </div>
      ) : snapshot ? (
        <div className="panel snapshot-review">
          <p>
            <strong>Snapshot {snapshot.interval}</strong> · hash{" "}
            {snapshot.content_hash}
          </p>
          <p className="muted">
            To są zapisane wartości; nie są przeliczane według bieżących
            ustawień.
          </p>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Czas</th>
                  <th>H</th>
                  <th>L</th>
                  <th>C</th>
                  <th>Wolumen</th>
                </tr>
              </thead>
              <tbody>
                {snapshot.candles.slice(-30).map((candle) => (
                  <tr key={candle.open_time}>
                    <td>{new Date(candle.open_time).toLocaleString()}</td>
                    <td>{candle.high}</td>
                    <td>{candle.low}</td>
                    <td>{candle.close}</td>
                    <td>{candle.volume ?? "N/D"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="form-error">
            Seria potwierdzająca: niedostępna w tym snapshotcie.
          </p>
        </div>
      ) : (
        <p className="muted">Wybierz snapshot z historii.</p>
      )}
      <section
        className="panel analysis-history"
        aria-labelledby="history-title"
      >
        <div className="panel-heading">
          <div>
            <p className="eyebrow">ARCHIWUM ODCZYTÓW</p>
            <h2 id="history-title">Historia analiz</h2>
          </div>
          <span className="history-count">
            {history.length
              ? `${history.length} zapisanych`
              : "Brak zapisanych analiz"}
          </span>
        </div>
        {history.length > 0 ? (
          <ol className="analysis-history-list">
            {history.map((item) => (
              <li key={item.id} className="analysis-history-row">
                <span className="history-type">Analiza techniczna</span>
                <strong>{item.interval}</strong>
                <span
                  className={`status-chip status-${item.status.toLowerCase()}`}
                >
                  {item.status}
                </span>
                <time dateTime={item.created_at}>
                  {new Date(item.created_at).toLocaleString()}
                </time>
                <button
                  type="button"
                  className="secondary-action"
                  onClick={() => void openSnapshot(item)}
                >
                  Otwórz snapshot
                </button>
              </li>
            ))}
          </ol>
        ) : (
          <div className="history-empty">
            <strong>Brak zapisanych analiz</strong>
            <span>
              Uruchom analizę techniczną lub AI, aby jej snapshot pojawił się
              tutaj.
            </span>
          </div>
        )}
      </section>
      <p className="muted">
        Warstwy są lokalną prezentacją; zmiana ich widoczności nie zmienia
        zapisanych wyników.
      </p>
    </section>
  );
}

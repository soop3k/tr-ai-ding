import { Fragment, useEffect, useState } from "react";
import {
  type Indicator,
  type Run,
  type Snapshot,
  exactValue,
  indicatorName,
  indicatorUnit,
  latest,
  numberText,
  parameters,
  readSnapshot,
  record,
  snapshotCandle,
  SNAPSHOT_PAGE_SIZE,
  string,
  utc,
} from "./technicalReportData";

const LIMIT = 25;

const ACQUISITION_ISSUES: Record<string, string> = {
  NO_VERIFIED_DATA_ROUTE:
    "Brak skonfigurowanego źródła z potwierdzonym mapowaniem instrumentu.",
  UNSUPPORTED_CAPABILITY:
    "Dostawca nie potwierdził danych dla brakującego zakresu.",
  NO_CLOSED_CANDLES_RETURNED:
    "Dostawca nie zwrócił zamkniętych świec dla brakującego zakresu.",
};

function Value({ entry }: { entry: unknown }) {
  const { value, components } = record(entry);
  const fields = record(components);
  if ("support" in fields || "resistance" in fields) {
    return [
      ["Wsparcie", fields.support],
      ["Opór", fields.resistance],
    ]
      .flatMap(([label, amount]) => {
        const exact = exactValue(amount);
        return exact === undefined ? [] : [`${label} ${exact}`];
      })
      .join(" · ");
  }
  if ("macd" in fields) {
    return [
      ["MACD", fields.macd ?? value],
      ["Linia sygnału", fields.signal],
      ["Histogram", fields.histogram],
    ]
      .flatMap(([label, amount]) => {
        const exact = exactValue(amount);
        return exact === undefined ? [] : [`${label} ${exact}`];
      })
      .join(" · ");
  }
  return exactValue(value) ?? null;
}

export function quality(snapshot: Snapshot | null) {
  const { route } = snapshotCandle(snapshot);
  const delay = route.delayed;
  const stale = route.stale;
  return {
    stale: stale === true,
    label:
      stale === true
        ? delay === true
          ? "Nieaktualne i opóźnione"
          : "Nieaktualne"
        : delay === true
          ? "Opóźnione"
          : stale === false && delay === false
            ? "Bez oznaczenia opóźnienia"
            : "Aktualność nieznana",
  };
}

function IndicatorHistory({
  item,
  name,
  currency,
}: {
  item: Indicator;
  name: string;
  currency?: string;
}) {
  const [page, setPage] = useState(0);
  const end = item.values.length - page * LIMIT;
  const start = Math.max(0, end - LIMIT);
  return (
    <div className="report-series">
      <div className="table-wrap">
        <table>
          <caption className="sr-only">Wartości {name}</caption>
          <thead>
            <tr>
              <th scope="col">Czas (UTC)</th>
              <th scope="col">Wartość ({indicatorUnit(item, currency)})</th>
            </tr>
          </thead>
          <tbody>
            {item.values
              .slice(start, end)
              .reverse()
              .map((entry, index) => (
                <tr key={end - index}>
                  <td>{utc(record(entry).timestamp)}</td>
                  <td>
                    <Value entry={entry} />
                  </td>
                </tr>
              ))}
          </tbody>
        </table>
      </div>
      {(start > 0 || page > 0) && (
        <div className="pagination">
          <button
            type="button"
            className="secondary-action"
            disabled={!page}
            onClick={() => setPage(page - 1)}
          >
            Nowsze wartości
          </button>
          <span>
            {start + 1}–{end} z {item.values.length}
          </span>
          <button
            type="button"
            className="secondary-action"
            disabled={!start}
            onClick={() => setPage(page + 1)}
          >
            Starsze wartości
          </button>
        </div>
      )}
    </div>
  );
}

export function IndicatorDetails({
  run,
  snapshot,
  currency,
}: {
  run: Run;
  snapshot: Snapshot | null;
  currency?: string;
}) {
  const [expanded, setExpanded] = useState<string | null>(null);
  const results = run.results.filter(
    (item) => item.status === "available" && item.values.length > 0,
  );
  if (!results.length)
    return <p className="empty-state">Brak obliczonych wartości.</p>;
  return (
    <div className="table-wrap report-table">
      <table>
        <caption className="sr-only">Wyniki wskaźników technicznych</caption>
        <thead>
          <tr>
            {[
              "Wskaźnik",
              "Wartość",
              "Jednostka",
              "Parametry",
              "Czas (UTC)",
              "Algorytm",
              "Status",
              "Jakość danych",
            ].map((header) => (
              <th key={header} scope="col">
                {header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {results.map((item) => {
            const name = indicatorName(item, results);
            const point = latest(item);
            const open = expanded === item.indicator;
            const canExpand =
              item.values.length > 1 || item.evidence_refs.length > 0;
            return (
              <Fragment key={item.indicator}>
                <tr>
                  <th scope="row">
                    {canExpand ? (
                      <button
                        className="report-open-series text-link"
                        type="button"
                        aria-expanded={open}
                        onClick={() =>
                          setExpanded(open ? null : item.indicator)
                        }
                      >
                        {name}{" "}
                        <span aria-hidden="true">{open ? "▴" : "▾"}</span>
                      </button>
                    ) : (
                      name
                    )}
                  </th>
                  <td>
                    <Value entry={point} />
                  </td>
                  <td>{indicatorUnit(item, currency)}</td>
                  <td>{parameters(item) || "—"}</td>
                  <td>{utc(point.timestamp)}</td>
                  <td>{item.algorithm_version}</td>
                  <td>
                    {item.values_truncated ? "Seria ucięta" : "Obliczono"}
                  </td>
                  <td>
                    {snapshot?.end_time &&
                    Date.parse(string(point.timestamp) ?? "") ===
                      Date.parse(snapshot.end_time)
                      ? quality(snapshot).label
                      : "Wg snapshotu"}
                  </td>
                </tr>
                {open && (
                  <tr>
                    <td colSpan={8}>
                      {item.values_truncated && (
                        <p className="muted">
                          API udostępnia tylko początek tej serii.
                        </p>
                      )}
                      {(item.values.length > 1 || item.values_truncated) && (
                        <IndicatorHistory
                          item={item}
                          name={name}
                          currency={currency}
                        />
                      )}
                      {item.evidence_refs.length > 0 && (
                        <details className="report-reference">
                          <summary>Referencje do danych wejściowych</summary>
                          {item.evidence_refs.map((reference, index) => (
                            <dl className="report-meta" key={index}>
                              {Object.entries(reference).map(
                                ([field, value]) => (
                                  <div key={field}>
                                    <dt>
                                      {{
                                        snapshot_id: "Snapshot",
                                        content_hash: "Skrót danych",
                                      }[field] ?? field}
                                    </dt>
                                    <dd>
                                      <code>
                                        {string(value) ?? numberText(value)}
                                      </code>
                                    </dd>
                                  </div>
                                ),
                              )}
                            </dl>
                          ))}
                        </details>
                      )}
                    </td>
                  </tr>
                )}
              </Fragment>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function CandleTable({ run, snapshot }: { run: Run; snapshot: Snapshot }) {
  const [offset, setOffset] = useState(
    Math.max(
      0,
      Math.floor((snapshot.total - 1) / SNAPSHOT_PAGE_SIZE) *
        SNAPSHOT_PAGE_SIZE,
    ),
  );
  const [data, setData] = useState<Snapshot | null>(null);
  const [errorOffset, setErrorOffset] = useState<number | null>(null);
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    if (!snapshot.total) return;
    const controller = new AbortController();
    void readSnapshot(run, controller.signal, offset, SNAPSHOT_PAGE_SIZE).then(
      (page) => {
        if (controller.signal.aborted) return;
        if (
          page.content_hash !== snapshot.content_hash ||
          page.total !== snapshot.total
        ) {
          setErrorOffset(offset);
          return;
        }
        setData(page);
        setErrorOffset(null);
      },
      () => {
        if (!controller.signal.aborted) setErrorOffset(offset);
      },
    );
    return () => controller.abort();
  }, [run, snapshot, offset, revision]);
  if (!snapshot.total)
    return <p className="empty-state">Snapshot nie zawiera świec.</p>;
  const page = data?.offset === offset ? data : null;
  return (
    <>
      {errorOffset === offset ? (
        <p role="alert" className="error-message">
          Nie udało się odczytać świec.{" "}
          <button
            type="button"
            className="secondary-action"
            onClick={() => setRevision(revision + 1)}
          >
            Ponów odczyt świec
          </button>
        </p>
      ) : (
        !page && <p role="status">Ładowanie świec…</p>
      )}
      {page && (
        <div className="table-wrap report-table">
          <table>
            <caption className="sr-only">Świece użyte w analizie</caption>
            <thead>
              <tr>
                {[
                  "Otwarcie (UTC)",
                  "Zamknięcie (UTC)",
                  "Otw.",
                  "Maks.",
                  "Min.",
                  "Zamk.",
                  "Wolumen",
                  "Źródło i feed",
                ].map((label) => (
                  <th key={label} scope="col">
                    {label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {page.candles.map((_, index) => {
                const { candle, route } = snapshotCandle(page, index);
                return (
                  <tr key={index}>
                    <td>{utc(candle.open_time)}</td>
                    <td>{utc(route.close_time)}</td>
                    {["open", "high", "low", "close", "volume"].map((key) => (
                      <td key={key}>{exactValue(candle[key])}</td>
                    ))}
                    <td>
                      {[string(route.provider), string(route.feed)]
                        .filter(Boolean)
                        .join(" · ") || "—"}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      <div className="pagination">
        <button
          type="button"
          className="secondary-action"
          disabled={!offset}
          onClick={() => setOffset(offset - SNAPSHOT_PAGE_SIZE)}
        >
          Starsze świece
        </button>
        <span>
          {offset + 1}–{Math.min(offset + SNAPSHOT_PAGE_SIZE, snapshot.total)} z{" "}
          {snapshot.total}
        </span>
        <button
          type="button"
          className="secondary-action"
          disabled={offset + SNAPSHOT_PAGE_SIZE >= snapshot.total}
          onClick={() => setOffset(offset + SNAPSHOT_PAGE_SIZE)}
        >
          Nowsze świece
        </button>
      </div>
    </>
  );
}

export function SourceDetails({
  run,
  snapshot,
  snapshotUnavailable,
}: {
  run: Run;
  snapshot: Snapshot | null;
  snapshotUnavailable: boolean;
}) {
  const { route } = snapshotCandle(snapshot);
  const provenance = record(snapshot?.provenance);
  const acquisition = record(provenance.acquisition);
  const issue = string(acquisition.issue);
  return (
    <div className="report-source">
      <a
        className="text-link"
        href={`/api/v1/analysis/runs/${run.id}/snapshot`}
        target="_blank"
        rel="noreferrer"
      >
        Otwórz dane wejściowe
      </a>
      <dl className="report-meta">
        <div>
          <dt>Snapshot</dt>
          <dd>
            <code>{run.snapshot_id}</code>
          </dd>
        </div>
        {snapshot && (
          <>
            <div>
              <dt>Skrót danych</dt>
              <dd>
                <code>{snapshot.content_hash}</code>
              </dd>
            </div>
            <div>
              <dt>ID instrumentu</dt>
              <dd>
                <code>{snapshot.instrument_id}</code>
              </dd>
            </div>
            <div>
              <dt>Instrument w źródle</dt>
              <dd>{string(route.provider_symbol) ?? "—"}</dd>
            </div>
            <div>
              <dt>Dostawca i feed ostatniej świecy</dt>
              <dd>
                {[string(route.provider), string(route.feed)]
                  .filter(Boolean)
                  .join(" · ") || "—"}
              </dd>
            </div>
            <div>
              <dt>Interwał i strefa instrumentu</dt>
              <dd>
                {snapshot.interval} · {snapshot.instrument_timezone ?? "—"}
              </dd>
            </div>
            <div>
              <dt>Żądany zakres (UTC)</dt>
              <dd>
                {utc(snapshot.requested_from)} – {utc(snapshot.requested_to)}
              </dd>
            </div>
            <div>
              <dt>Pierwsza i ostatnia świeca (UTC)</dt>
              <dd>
                {utc(snapshot.start_time)} – {utc(snapshot.end_time)}
              </dd>
            </div>
            <div>
              <dt>Liczba świec</dt>
              <dd>{numberText(snapshot.total, 0)}</dd>
            </div>
            <div>
              <dt>Zamknięte świece</dt>
              <dd>
                {provenance.closed_only === true
                  ? "Wyłącznie zamknięte"
                  : "Brak potwierdzenia w zapisie"}
              </dd>
            </div>
            <div>
              <dt>Aktualność ostatniej świecy</dt>
              <dd>{quality(snapshot).label}</dd>
            </div>
            <div>
              <dt>Pobranie ostatniej świecy (UTC)</dt>
              <dd>{utc(route.fetched_at)}</dd>
            </div>
            <div>
              <dt>Korekty i wersja adaptera</dt>
              <dd>
                {[string(route.adjustment), string(route.adapter_version)]
                  .filter(Boolean)
                  .join(" · ") || "—"}
              </dd>
            </div>
            {typeof acquisition.closed_candles_saved === "number" && (
              <div>
                <dt>Świece uzupełnione podczas analizy</dt>
                <dd>{numberText(acquisition.closed_candles_saved, 0)}</dd>
              </div>
            )}
            {issue && (
              <div>
                <dt>Ograniczenia pobierania</dt>
                <dd>{ACQUISITION_ISSUES[issue] ?? issue}</dd>
              </div>
            )}
          </>
        )}
      </dl>
      {snapshot ? (
        <CandleTable run={run} snapshot={snapshot} />
      ) : (
        !snapshotUnavailable && (
          <p role="status">Ładowanie danych źródłowych…</p>
        )
      )}
    </div>
  );
}

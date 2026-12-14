import type { components } from "../../generated/api";
import { json } from "../../shared/api";
import { indicatorLabel, indicatorParameterLabel } from "./AnalysisInputs";

export type Run = components["schemas"]["AnalysisRun"];
export type Snapshot = components["schemas"]["AnalysisSnapshot"];
export type Indicator = Run["results"][number];
export type Job = Pick<
  components["schemas"]["Job"],
  "id" | "started_at" | "finished_at" | "attempt_count"
> &
  Partial<Pick<components["schemas"]["Job"], "generation">>;

type Data = Record<string, unknown>;

export function record(value: unknown): Data {
  return value && typeof value === "object" && !Array.isArray(value)
    ? (value as Data)
    : {};
}

export function string(value: unknown) {
  return typeof value === "string" && value.trim() ? value : undefined;
}

const DECIMAL = /^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?$/i;

export function numeric(value: unknown): number | undefined {
  const number =
    typeof value === "number" ||
    (typeof value === "string" && DECIMAL.test(value))
      ? Number(value)
      : NaN;
  return Number.isFinite(number) ? number : undefined;
}

export function numberText(value: unknown, digits = 2): string {
  const number = numeric(value);
  return number === undefined
    ? "—"
    : number.toLocaleString("pl-PL", { maximumFractionDigits: digits });
}

export function valueText(value: number): string {
  const absolute = Math.abs(value);
  const digits =
    absolute > 0 && absolute < 0.01 ? 1 - Math.floor(Math.log10(absolute)) : 2;
  return digits <= 18
    ? value.toLocaleString("pl-PL", {
        minimumFractionDigits: digits,
        maximumFractionDigits: digits,
      })
    : value.toLocaleString("pl-PL", {
        notation: "scientific",
        maximumFractionDigits: 2,
      });
}

export function exactValue(value: unknown): string | undefined {
  if (typeof value === "string" && DECIMAL.test(value))
    return value.replace(".", ",");
  return typeof value === "number" && Number.isFinite(value)
    ? String(value).replace(".", ",")
    : undefined;
}

export function percentage(value: number, signed = false) {
  return `${signed && value > 0 ? "+" : ""}${valueText(value)}%`;
}

export function percentOf(
  numerator: number | undefined,
  base: number | undefined,
) {
  if (numerator === undefined || base === undefined || base === 0)
    return undefined;
  const percent = (100 * numerator) / base;
  return Number.isFinite(percent) ? percent : undefined;
}

const timeFormat = new Intl.DateTimeFormat("pl-PL", {
  dateStyle: "short",
  timeStyle: "short",
  timeZone: "UTC",
});

export function utc(value: unknown) {
  const time = typeof value === "string" ? Date.parse(value) : NaN;
  return Number.isFinite(time) ? timeFormat.format(time) : "—";
}

export function duration(job: Job | undefined) {
  if (!job?.started_at || !job.finished_at) return "—";
  const elapsed = Date.parse(job.finished_at) - Date.parse(job.started_at);
  if (!Number.isFinite(elapsed) || elapsed < 0) return "—";
  return elapsed < 1000
    ? `${numberText(elapsed, 0)} ms`
    : `${numberText(elapsed / 1000)} s`;
}

export function indicatorName(item: Indicator, peers: Indicator[] = []) {
  const average = /^(sma|ema)(?:_(\d+))?$/.exec(item.indicator);
  const period = item.parameters.period;
  if (average && period) {
    const name = `${average[1].toUpperCase()}${period}`;
    return average[2] &&
      peers.some(
        (peer) =>
          peer.indicator !== item.indicator &&
          peer.indicator.split("_")[0] === average[1] &&
          peer.parameters.period === period,
      )
      ? `${name} (profil ${average[2]})`
      : name;
  }
  if (item.indicator === "rsi" || item.indicator === "atr")
    return `${item.indicator.toUpperCase()}${period ?? ""}`;
  if (item.indicator === "relative_volume")
    return period ? `RVOL (${period})` : "RVOL";
  const name =
    item.indicator === "volume_mean"
      ? "Średni wolumen"
      : indicatorLabel(item.indicator);
  return period ? `${name} (${period})` : name;
}

export function parameters(item: Indicator) {
  return Object.entries(item.parameters)
    .map(([key, value]) => `${indicatorParameterLabel(key)} ${value}`)
    .join(" · ");
}

export function latest(item: Indicator) {
  return item.status === "available" && !item.values_truncated
    ? record(item.values.at(-1))
    : {};
}

export function indicatorUnit(item: Indicator, currency?: string) {
  if (item.unit === "price") return currency ?? "jedn. ceny";
  const units: Record<string, string> = {
    percent: "%",
    ratio: "×",
    volume: "szt.",
  };
  return units[item.unit] ?? item.unit;
}

export function snapshotCandle(snapshot: Snapshot | null, index = 0) {
  const routes = snapshot?.provenance?.routes;
  return {
    candle: record(snapshot?.candles[index]),
    route: record(Array.isArray(routes) ? routes[index] : undefined),
  };
}

export const SNAPSHOT_PAGE_SIZE = 25;

export async function readSnapshot(
  run: Run,
  signal: AbortSignal,
  offset: number,
  limit: number,
) {
  const response = await fetch(
    `/api/v1/analysis/runs/${encodeURIComponent(run.id)}/snapshot?offset=${offset}&limit=${limit}`,
    {
      credentials: "same-origin",
      signal: AbortSignal.any([signal, AbortSignal.timeout(15000)]),
    },
  );
  const data = await json<Snapshot>(response);
  if (data.id !== run.snapshot_id || data.offset !== offset)
    throw new Error("Unconfirmed technical analysis snapshot");
  return data;
}

export async function readLatestSnapshot(run: Run, signal: AbortSignal) {
  const first = await readSnapshot(run, signal, 0, 1);
  if (first.total <= 1) return first;
  const last = await readSnapshot(run, signal, first.total - 1, 1);
  if (
    last.content_hash !== first.content_hash ||
    last.total !== first.total ||
    last.candles.length !== 1
  )
    throw new Error("Unconfirmed latest technical candle");
  return last;
}

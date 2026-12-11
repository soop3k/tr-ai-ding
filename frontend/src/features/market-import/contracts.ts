export type MarketStatus =
  | "UP"
  | "HEALTHY"
  | "DEGRADED"
  | "DOWN"
  | "UNKNOWN"
  | "UNAVAILABLE"
  | "NOT_CONFIGURED";
export type JobStatus =
  | "PENDING"
  | "RUNNING"
  | "RETRYING"
  | "COMPLETED"
  | "FAILED"
  | "INTERRUPTED";

export type Source = {
  id: string;
  name: string;
  status: MarketStatus;
  configured?: boolean;
  checked_at: string | null;
  stale: boolean;
  capabilities?: string[] | Record<string, unknown>;
  latency_ms?: number | null;
};

export type Instrument = {
  id: string;
  symbol: string;
  ticker?: string;
  provider_symbol?: string;
  name: string;
  exchange: string;
  type: string;
  currency: string;
  provider: string;
  capabilities?: Record<string, unknown>;
};

export type InstrumentSearchResult = Omit<Instrument, "id"> & {
  provider_symbol: string;
  capabilities: Record<string, unknown>;
};

export type Quote = {
  symbol: string;
  price: string | number | null;
  currency: string;
  as_of: string;
  source: string;
  delayed?: boolean | null;
  exchange?: string;
};

export type Fundamentals = {
  symbol: string;
  as_of: string;
  source: string;
  currency: string;
  values: Record<string, unknown>;
  units?: Record<string, string>;
};

export type Page<T> = {
  count: number;
  next?: string | null;
  previous?: string | null;
  results: T[];
};
export type AcceptedJob = {
  job_id: string;
  generation: number;
  status: JobStatus;
  status_url: string;
};
export type Job = {
  id: string;
  job_type: string;
  status: JobStatus;
  generation: number;
  attempt_count?: number;
  progress: number;
  current_step: string | null;
  result?: Record<string, unknown> | null;
  error_code?: string | null;
  error_message?: string | null;
  updated_at?: string;
  created_at?: string;
  finished_at?: string | null;
};
export type Step = {
  step_key?: string;
  type?: string;
  dependencies?: string[];
  status?: string;
  attempt?: number;
  attempt_number?: number;
  started_at?: string;
  finished_at?: string | null;
  duration_ms?: number | null;
  result_ref?: string | null;
  trace_id?: string | null;
  error_code?: string | null;
  error_message?: string | null;
};
export type StepPage = { results?: Step[]; steps?: Step[] };

export function resultCoverage(job: Job | null) {
  const result = job?.result;
  if (!result || typeof result !== "object") return null;
  const coverage = result.coverage;
  return coverage && typeof coverage === "object"
    ? (coverage as Record<string, unknown>)
    : null;
}

export function capabilityText(capabilities?: Source["capabilities"]) {
  if (!capabilities) return "Capabilities not reported";
  if (Array.isArray(capabilities))
    return capabilities.join(", ") || "Capabilities not reported";
  return (
    Object.entries(capabilities)
      .map(([key, value]) => {
        const rendered = Array.isArray(value)
          ? value.join(", ")
          : value === null || value === undefined
            ? "not reported"
            : String(value);
        return `${key}: ${rendered}`;
      })
      .join(", ") || "Capabilities not reported"
  );
}

export const terminal = (status?: JobStatus) =>
  status === "COMPLETED" || status === "FAILED" || status === "INTERRUPTED";

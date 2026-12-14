import type { components } from "../generated/api";

export type JobStatus = components["schemas"]["JobStatus"];

export const TERMINAL: JobStatus[] = [
  "COMPLETED",
  "FAILED",
  "INTERRUPTED",
  "CANCELLED",
];

const JOB_STEPS = new Map([
  ["market_import", "Pobieranie danych rynkowych"],
  ["source_test", "Sprawdzanie źródła"],
  ["technical_data_acquisition", "Sprawdzanie i pobieranie świec"],
  ["technical_calculation", "Obliczanie wskaźników"],
  ["analysis_execution", "Wykonywanie analizy"],
  ["diagnostic_checksum", "Diagnostyka"],
]);

export function jobStepLabel(step: string) {
  return JOB_STEPS.get(step) ?? step;
}

export function makeIdempotencyKey() {
  const c = globalThis.crypto;
  if (c?.randomUUID) return c.randomUUID();
  if (c?.getRandomValues) {
    const b = c.getRandomValues(new Uint8Array(16));
    b[6] = (b[6] & 15) | 64;
    b[8] = (b[8] & 63) | 128;
    const h = Array.from(b, (x) => x.toString(16).padStart(2, "0"));
    return `${h.slice(0, 4).join("")}-${h.slice(4, 6).join("")}-${h.slice(6, 8).join("")}-${h.slice(8, 10).join("")}-${h.slice(10).join("")}`;
  }
  return "00000000-0000-4000-8000-000000000000";
}

export function date(value?: string | null): string {
  return value ? new Date(value).toLocaleString("pl-PL") : "—";
}

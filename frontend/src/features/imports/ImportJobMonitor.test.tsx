import "@testing-library/jest-dom/vitest";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { ImportJobMonitor } from "./ImportJobMonitor";

const jobId = "8d48fc80-729e-4e31-bdc4-e668295c3d6a";
const importId = "e178e01d-da29-44b3-baf9-d6457b0df109";
const jobUrl = `/api/v1/system/jobs/${jobId}`;
const traceId = "8a48fc80729e4e31bdc4e668295c3d6a";
const respond = (value: unknown, status = 200) =>
  new Response(JSON.stringify(value), { status });
const completedJob = {
  id: jobId,
  import_id: importId,
  job_type: "MARKET_IMPORT",
  status: "COMPLETED",
  generation: 1,
  attempt_count: 1,
  progress: 100,
  trace_id: traceId,
};
const result = {
  id: importId,
  job_id: jobId,
  status: "COMPLETED",
  interval: "1D",
  inserted_count: 2,
  updated_count: 0,
  missing_count: 0,
  selected_route: {
    provider: "ALPACA",
    provider_symbol: "MSFT",
    feed: "iex",
    adjustment: "raw",
    delayed: true,
    stale: null,
    fetched_at: "2026-12-01T10:00:00Z",
  },
  quality_flags: ["PARTIAL_HISTORY"],
  issues: [],
};

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("loads persisted counts and provenance and links the recorded trace", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      switch (url) {
        case "/api/v1/system/links":
          return respond({ jaeger: "https://jaeger.example.test/" });
        case jobUrl:
          return respond(completedJob);
        case `/api/v1/imports/${importId}`:
          return respond(result);
        default:
          throw new Error("Unexpected request");
      }
    }),
  );

  render(<ImportJobMonitor jobId={jobId} />);
  expect(screen.getByText("Ładowanie statusu importu…")).toBeTruthy();
  expect(await screen.findByText("MSFT")).toBeTruthy();
  expect(screen.getByText("ALPACA")).toBeTruthy();
  expect(screen.getByText("PARTIAL_HISTORY")).toBeTruthy();
  expect(screen.getByText("Nowe świece").nextElementSibling?.textContent).toBe(
    "2",
  );
  expect(
    screen.getByText("Zmienione świece").nextElementSibling?.textContent,
  ).toBe("0");
  expect(
    (await screen.findByRole("link", { name: "Pokaż ślad" })).getAttribute(
      "href",
    ),
  ).toBe(`https://jaeger.example.test/trace/${traceId}`);
});

it("reopens a technical result from the queue and keeps the values if the snapshot read fails", async () => {
  const runId = "62ea3031-098a-4282-af09-a1596b57dffb";
  const snapshotId = "1013051b-166f-4eb6-81d3-d72a30e3f195";
  const runUrl = `/api/v1/analysis/runs/${runId}`;
  let firstSnapshot = true;
  const fetchMock = vi.fn(async (url: string, _init?: RequestInit) => {
    if (url === "/api/v1/system/links") return respond({});
    if (url === jobUrl)
      return respond({
        ...completedJob,
        import_id: undefined,
        job_type: "TECHNICAL_ANALYSIS",
        result: {
          outcome: "COMPLETED",
          analysis_run_id: runId,
          snapshot_id: snapshotId,
          result_url: runUrl,
          snapshot_url: `${runUrl}/snapshot`,
        },
      });
    if (url === runUrl)
      return respond({
        id: runId,
        job_id: jobId,
        status: "COMPLETED",
        snapshot_id: snapshotId,
        effective_config: {},
        results: [
          {
            indicator: "sma",
            status: "available",
            unit: "price",
            algorithm_version: "1.0.0",
            parameters: { period: 2 },
            values: [
              {
                timestamp: "2026-12-01T10:00:00Z",
                value: "12.5",
                components: {},
              },
            ],
            evidence_refs: [],
            values_truncated: false,
          },
        ],
      });
    if (url === `${runUrl}/snapshot?offset=0&limit=1` && firstSnapshot) {
      firstSnapshot = false;
      return respond({}, 503);
    }
    if (url.startsWith(`${runUrl}/snapshot?`)) {
      const offset = Number(
        new URL(url, "http://localhost").searchParams.get("offset"),
      );
      return respond({
        id: snapshotId,
        offset,
        total: 4,
        interval: "1D",
        candles: [{ close: offset === 3 ? "13" : "10" }],
        content_hash: "test-hash",
      });
    }
    throw new Error("Unexpected request");
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<ImportJobMonitor jobId={jobId} />);

  expect(await screen.findByText("12,50")).toBeTruthy();
  expect(
    await screen.findByText(
      "Nie udało się odczytać danych wejściowych analizy.",
    ),
  ).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Ponów odczyt" }));
  expect(await screen.findByText(/1D · 4 świec/)).toBeTruthy();
  expect(screen.getByText("13,00", { exact: true })).toBeVisible();
  expect(screen.queryByRole("alert")).toBeNull();
  fireEvent.click(screen.getByRole("tab", { name: "Dane źródłowe" }));
  expect(
    screen.getByRole("link", { name: "Otwórz dane wejściowe" }),
  ).toHaveAttribute("href", `${runUrl}/snapshot`);
  expect(fetchMock.mock.calls.every(([, options]) => !options?.method)).toBe(
    true,
  );
});

it("recovers from a read failure without making a mutation", async () => {
  let fail = true;
  const fetchMock = vi.fn(async (url: string) => {
    if (url === "/api/v1/system/links") return respond({});
    if (url === jobUrl && fail) return respond(null, 503);
    if (url === jobUrl) return respond(completedJob);
    if (url === `/api/v1/imports/${importId}`) return respond(result);
    throw new Error("Unexpected request");
  });
  vi.stubGlobal("fetch", fetchMock);

  render(<ImportJobMonitor jobId={jobId} />);
  expect((await screen.findByRole("alert")).textContent).toContain(
    "Nie można pobrać",
  );
  fail = false;
  fireEvent.click(screen.getByRole("button", { name: "Ponów odczyt" }));
  expect(await screen.findByText("MSFT")).toBeTruthy();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(fetchMock.mock.calls.every(([url]) => !url.endsWith("/retry"))).toBe(
    true,
  );
});

it("shows the worker failure and retries the same job with an idempotency key", async () => {
  let generation = 1;
  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    if (url === "/api/v1/system/links") return respond({});
    if (url === "/api/v1/system/csrf")
      return respond({ csrf_token: "fixture" });
    if (url === `${jobUrl}/retry` && init?.method === "POST") {
      generation += 1;
      return respond(
        { job_id: jobId, status: "PENDING", generation, status_url: jobUrl },
        202,
      );
    }
    if (url === jobUrl)
      return respond({
        ...completedJob,
        generation,
        status: generation === 1 ? "FAILED" : "RETRYING",
        progress: 0,
        error_code: generation === 1 ? "NOT_CONFIGURED" : null,
      });
    throw new Error("Unexpected request");
  });
  vi.stubGlobal("fetch", fetchMock);

  render(<ImportJobMonitor jobId={jobId} />);
  expect(await screen.findByText("NOT_CONFIGURED")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Ponów import" }));
  await waitFor(() => expect(screen.getByText("RETRYING")).toBeTruthy());
  const retry = fetchMock.mock.calls.find(([url]) => url.endsWith("/retry"));
  expect(new Headers(retry?.[1]?.headers).get("Idempotency-Key")).toMatch(
    /^[a-f0-9-]{36}$/,
  );
  expect(screen.queryByText("NOT_CONFIGURED")).toBeNull();
});

it("does not fetch an invalid ID or display a mismatched job", async () => {
  const fetchMock = vi.fn(async () =>
    respond({ ...completedJob, id: importId }),
  );
  vi.stubGlobal("fetch", fetchMock);
  const { rerender } = render(<ImportJobMonitor jobId="../links" />);
  expect(screen.getByText("Nieprawidłowy identyfikator zadania.")).toBeTruthy();
  expect(fetchMock).not.toHaveBeenCalled();
  rerender(<ImportJobMonitor jobId={jobId} />);
  expect(
    await screen.findByText("Otrzymano status innego zadania."),
  ).toBeTruthy();
  expect(screen.queryByText("COMPLETED")).toBeNull();
});

it("reopens a source-test job and reports the verified capability without fetching import results", async () => {
  const fetchMock = vi.fn(async (url: string) => {
    if (url === "/api/v1/system/links") return respond({ jaeger: null });
    if (url === jobUrl)
      return respond({
        ...completedJob,
        job_type: "SOURCE_TEST",
        result: {
          provider: "TWELVE_DATA",
          market: "US",
          feed: "twelve_data",
          provider_symbol: "AAPL",
          interval: "1D",
          adjustment: "raw",
          status: "UP",
        },
      });
    throw new Error("Unexpected request");
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<ImportJobMonitor jobId={jobId} />);
  expect(await screen.findByText("TWELVE_DATA")).toBeTruthy();
  expect(screen.getByText("twelve_data")).toBeTruthy();
  expect(screen.getByText("AAPL / 1D / raw")).toBeTruthy();
  expect(fetchMock.mock.calls.some(([url]) => url.includes("/imports/"))).toBe(
    false,
  );
});

it("reports a blocked fallback from the persisted route without presenting a failed import as successful", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      if (url === "/api/v1/system/links") return respond({ jaeger: null });
      if (url === jobUrl)
        return respond({
          ...completedJob,
          status: "FAILED",
          error_code: "DATA_INCOMPATIBLE",
        });
      if (url === `/api/v1/imports/${importId}`)
        return respond({
          ...result,
          status: "FAILED",
          selected_route: {
            ...result.selected_route,
            provider_venue: "XNAS",
            fallback_decisions: [
              { provider: "ALPACA", error_code: "PROVIDER_UNAVAILABLE" },
            ],
          },
        });
      throw new Error("Unexpected request");
    }),
  );
  render(<ImportJobMonitor jobId={jobId} />);
  expect(await screen.findByText("ALPACA: PROVIDER_UNAVAILABLE")).toBeTruthy();
  expect(screen.getByText("DATA_INCOMPATIBLE")).toBeTruthy();
  expect(screen.queryByRole("heading", { name: "Wynik importu" })).toBeNull();
  expect(screen.getByRole("button", { name: "Ponów import" })).toBeTruthy();
});

it.each([
  ["unknown", "Nieznana"],
  ["verified", "0"],
  [undefined, "0"],
])(
  "shows the missing-candle count according to session coverage %s",
  async (coverage, expected) => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string) => {
        if (url === "/api/v1/system/links") return respond({ jaeger: null });
        if (url === jobUrl) return respond(completedJob);
        if (url === `/api/v1/imports/${importId}`)
          return respond({
            ...result,
            selected_route: {
              ...result.selected_route,
              session_coverage: coverage,
            },
          });
        throw new Error("Unexpected request");
      }),
    );

    render(<ImportJobMonitor jobId={jobId} />);
    const label = await screen.findByText("Brakujące świece");
    expect(label.nextElementSibling?.textContent).toBe(expected);
  },
);

it("reopens the validated AI report, persisted provenance, and explicit unknown cost", async () => {
  const runId = "8d48fc80-729e-4e31-bdc4-e668295c3d6c";
  const evidenceId = "8d48fc80-729e-4e31-bdc4-e668295c3d6d";
  const instrumentId = "8d48fc80-729e-4e31-bdc4-e668295c3d6e";
  const base = `/api/v1/analysis/runs/${runId}`;
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      if (url === "/api/v1/system/links") return respond({});
      if (url === jobUrl)
        return respond({
          id: jobId,
          job_type: "AI_ANALYSIS",
          status: "COMPLETED",
          progress: 100,
          generation: 1,
          analysis_run_id: runId,
          result: null,
        });
      if (url === base)
        return respond({
          id: runId,
          job_id: jobId,
          kind: "AI_ANALYSIS",
          status: "COMPLETED",
          snapshot_id: evidenceId,
          instrument_id: instrumentId,
          config: { routing_version: "v1", routes: {} },
          report: {
            scope: "EXPLICIT_SUBSET",
            agent_results: [
              {
                role: "fundamental",
                summary: "Dane potwierdzone",
                trend: "UNKNOWN",
                observations: [
                  { text: "Potwierdzono cenę", evidence_refs: ["quote:price"] },
                ],
                strengths: [],
                weaknesses: [],
                risks: [],
                missing_data: ["fundamental:industry"],
              },
            ],
            limitations: ["fundamental:industry:MISSING"],
          },
          technical_indicators: [],
        });
      if (url === `${base}/snapshot?offset=0&limit=1`)
        return respond({
          id: evidenceId,
          job_id: jobId,
          instrument_id: instrumentId,
          kind: "AI_ANALYSIS",
          interval: "1D",
          content_hash: "snapshot-evidence-hash",
          total: 4,
          coverage: "PARTIAL",
          facts: [
            {
              ref: "quote:price",
              field: "price",
              availability: "AVAILABLE",
              value: "112",
              currency: "USD",
              source: "ALPACA",
              as_of: "2026-12-11T00:00:00Z",
              freshness: "STALE",
            },
            {
              ref: "fundamental:industry",
              field: "industry",
              availability: "MISSING",
              value: null,
              as_of: null,
            },
          ],
        });
      if (url === `${base}/usage?offset=0&limit=20`)
        return respond({
          results: [
            {
              id: "attempt",
              job_id: jobId,
              run_id: runId,
              step_key: "fundamental",
              attempt: 1,
              model: "model",
              outcome: "UNKNOWN",
              cost_usd: null,
              reserved_usd: "0.001",
            },
          ],
          next_offset: null,
        });
      throw new Error("Unexpected request");
    }),
  );
  render(<ImportJobMonitor jobId={jobId} />);
  expect(
    await screen.findByRole("heading", { name: "Wynik analizy AI" }),
  ).toBeVisible();
  expect(
    screen.getByText("Ograniczony zakres — nie jest to pełny raport."),
  ).toBeVisible();
  expect(await screen.findByText("snapshot-evidence-hash")).toBeVisible();
  const link = screen.getByRole("link", { name: "quote:price" });
  expect(
    document.getElementById(link.getAttribute("href")?.slice(1) ?? ""),
  ).toHaveTextContent("112 USD · ALPACA");
  expect(screen.getByText("Branża").parentElement).toHaveTextContent(
    "Brak danych",
  );
  expect(await screen.findByRole("cell", { name: "Nieznany" })).toBeVisible();
  expect(screen.getByRole("cell", { name: "0.001 USD" })).toBeVisible();
});

it("requires confirmation for an active AI cancellation and never renders a cancelled run as successful", async () => {
  let cancelled = false;
  let cancelCalls = 0;
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      if (url === "/api/v1/system/links") return respond({});
      if (url === "/api/v1/system/csrf") return respond({ csrf_token: "test" });
      if (url === jobUrl)
        return respond({
          id: jobId,
          job_type: "FULL_ANALYSIS",
          status: cancelled ? "CANCELLED" : "RUNNING",
          progress: 50,
          generation: 1,
          result: null,
        });
      if (url === `${jobUrl}/cancel` && init?.method === "POST") {
        cancelled = true;
        cancelCalls++;
        return respond({ job_id: jobId, status: "CANCELLED" }, 202);
      }
      throw new Error("Unexpected request");
    }),
  );
  render(<ImportJobMonitor jobId={jobId} />);
  fireEvent.click(
    await screen.findByRole("button", { name: "Anuluj analizę" }),
  );
  expect(cancelCalls).toBe(0);
  expect(screen.getByText(/może nadal naliczyć koszt/)).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "Potwierdź anulowanie" }));
  expect(await screen.findByText(/Analiza anulowana/)).toBeVisible();
  expect(cancelCalls).toBe(1);
  expect(
    screen.queryByRole("heading", { name: "Wynik analizy AI" }),
  ).not.toBeInTheDocument();
});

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

it("does not display a diagnostic job or fetch an invalid ID", async () => {
  const fetchMock = vi.fn(async () =>
    respond({ ...completedJob, job_type: "SYSTEM_DIAGNOSTIC" }),
  );
  vi.stubGlobal("fetch", fetchMock);
  const { rerender } = render(<ImportJobMonitor jobId="../links" />);
  expect(screen.getByText("Nieprawidłowy identyfikator zadania.")).toBeTruthy();
  expect(fetchMock).not.toHaveBeenCalled();
  rerender(<ImportJobMonitor jobId={jobId} />);
  expect(
    await screen.findByText("To zadanie nie jest importem danych."),
  ).toBeTruthy();
  expect(screen.queryByText("COMPLETED")).toBeNull();
});

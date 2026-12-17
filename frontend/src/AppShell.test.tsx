import {
  cleanup,
  fireEvent,
  render,
  screen,
  within,
  waitFor,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppShell, makeIdempotencyKey } from "./main";

const UUID_V4 =
  /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

const accepted = (jobId = "job-1") =>
  new Response(
    JSON.stringify({
      job_id: jobId,
      generation: 1,
      status: "PENDING",
      status_url: `/api/v1/system/jobs/${jobId}`,
    }),
    { status: 202 },
  );
const status = (value: Record<string, unknown>) =>
  new Response(
    JSON.stringify({
      id: "job-1",
      job_type: "SYSTEM_DIAGNOSTIC",
      attempt_count: 1,
      generation: 1,
      error_code: null,
      error_message: null,
      result: null,
      ...value,
    }),
    { status: 200 },
  );
const health = (value: string, init?: ResponseInit) =>
  new Response(JSON.stringify({ status: value }), {
    status: 200,
    ...init,
  });
const healthWithComponents = (value: string, components: unknown[]) =>
  new Response(
    JSON.stringify({
      status: value,
      checked_at: "2026-12-03T19:00:00Z",
      components,
    }),
    { status: 200 },
  );

describe("diagnostic UI", () => {
  beforeEach(() => vi.restoreAllMocks());
  afterEach(() => {
    cleanup();
    window.history.replaceState({}, "", "/system");
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it("formats the random-values fallback as a UUID v4", () => {
    vi.stubGlobal("crypto", {
      getRandomValues: (bytes: Uint8Array) => {
        bytes.fill(0);
        return bytes;
      },
    });

    expect(makeIdempotencyKey()).toMatch(UUID_V4);
  });

  it("renders the compact system diagnostics shell", () => {
    render(<AppShell />);
    expect(screen.getByText("tr[A]d[I]ng")).toBeTruthy();
    expect(
      screen.getByRole("heading", { name: "System diagnostics" }),
    ).toBeTruthy();
    expect(
      screen.getByRole("button", { name: "Run communication test" }),
    ).toBeTruthy();
  });

  it("provides accessible navigation to the Backtesting placeholder", () => {
    render(<AppShell />);

    fireEvent.click(screen.getByRole("link", { name: /Backtesting/ }));

    expect(screen.getByRole("heading", { name: "Backtesting" })).toBeTruthy();
    expect(
      screen.getByText(
        "Funkcjonalność przewidziana w kolejnej wersji aplikacji.",
      ),
    ).toBeTruthy();
    expect(screen.queryByRole("button", { name: /run|start/i })).toBeNull();
  });

  it("opens the instrument picker for a new analysis", () => {
    window.history.replaceState({}, "", "/analysis/new");
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));

    render(<AppShell />);

    expect(
      screen.getByRole("heading", { name: "Nowa analiza techniczna" }),
    ).toBeTruthy();
    expect(screen.getByLabelText("Symbol instrumentu")).toBeTruthy();
  });

  it("renders a healthy API status from the health endpoint", async () => {
    const fetchMock = vi.fn().mockResolvedValue(health("UP"));
    vi.stubGlobal("fetch", fetchMock);

    render(<AppShell />);

    expect(await screen.findByText("API HEALTHY")).toBeTruthy();
    expect(fetchMock).toHaveBeenCalledWith("/api/v1/system/health", {
      credentials: "same-origin",
    });
  });

  it.each([
    ["DEGRADED", "API DEGRADED"],
    ["error", "API UNKNOWN"],
  ])("renders %s health state explicitly", async (healthState, label) => {
    const fetchMock =
      healthState === "error"
        ? vi.fn().mockRejectedValue(new Error("offline"))
        : vi.fn().mockResolvedValue(health(healthState));
    vi.stubGlobal("fetch", fetchMock);

    render(<AppShell />);

    expect(await screen.findByText(label)).toBeTruthy();
    if (healthState === "error") {
      expect(
        screen.getByRole("status", { name: "API status unavailable" }),
      ).toBeTruthy();
    }
  });

  it("renders degraded Kafka health detail and timestamp", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        healthWithComponents("DEGRADED", [
          {
            name: "kafka",
            status: "DOWN",
            checked_at: "2026-12-03T19:00:00Z",
            detail: "Broker unavailable",
          },
          {
            name: "worker",
            status: "UNKNOWN",
            checked_at: "2026-12-03T19:00:00Z",
            detail: "worker_probe_unavailable",
          },
          {
            name: "outbox",
            status: "UNKNOWN",
            checked_at: "2026-12-03T19:00:00Z",
            detail: "outbox_probe_unavailable",
          },
        ]),
      ),
    );

    render(<AppShell />);

    expect(await screen.findByText("Kafka")).toBeTruthy();
    const kafkaCard = screen.getByText("Kafka").closest("article");
    expect(kafkaCard).toBeTruthy();
    expect(within(kafkaCard as HTMLElement).getByText("DOWN")).toBeTruthy();
    expect(
      within(kafkaCard as HTMLElement).getByText(/Broker unavailable/),
    ).toBeTruthy();
    expect(
      within(kafkaCard as HTMLElement).getByText(/2026-12-03T19:00:00Z/),
    ).toBeTruthy();
    expect(screen.getByText("Worker")).toBeTruthy();
    expect(screen.getByText("Outbox")).toBeTruthy();
    expect(screen.getByText("API DEGRADED")).toBeTruthy();
  });

  it("creates a real job with one idempotency key and polls to the returned checksum", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(health("UP"))
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ csrf_token: "csrf-token" }), {
          status: 200,
        }),
      )
      .mockResolvedValueOnce(accepted())
      .mockResolvedValueOnce(
        status({
          status: "RUNNING",
          progress: 35,
          current_step: "diagnostic_checksum",
        }),
      )
      .mockResolvedValueOnce(
        status({
          status: "COMPLETED",
          progress: 100,
          result: { check: "SHA256", checksum: "a".repeat(64) },
        }),
      );
    vi.stubGlobal("fetch", fetchMock);
    render(<AppShell />);
    fireEvent.click(
      screen.getByRole("button", { name: "Run communication test" }),
    );
    expect(await screen.findByText("Starting test…")).toBeTruthy();
    await waitFor(() => expect(screen.getByText("a".repeat(64))).toBeTruthy(), {
      timeout: 3000,
    });
    expect(fetchMock.mock.calls[1]).toEqual([
      "/api/v1/system/csrf",
      { credentials: "same-origin" },
    ]);
    const createOptions = fetchMock.mock.calls[2][1] as RequestInit;
    expect(fetchMock.mock.calls[2][0]).toBe("/api/v1/system/diagnostics/jobs");
    expect(createOptions).toMatchObject({
      method: "POST",
      body: JSON.stringify({ mode: "SUCCESS" }),
      credentials: "same-origin",
    });
    expect(
      (createOptions.headers as Record<string, string>)["Idempotency-Key"],
    ).toMatch(UUID_V4);
    expect(
      (createOptions.headers as Record<string, string>)["X-CSRFToken"],
    ).toBe("csrf-token");
    expect(fetchMock.mock.calls[3][0]).toBe("/api/v1/system/jobs/job-1");
    expect(screen.getByText("COMPLETED")).toBeTruthy();
  });

  it("keeps the accepted job ID visible when status polling returns id", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(health("UP"))
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ csrf_token: "csrf-token" }), {
          status: 200,
        }),
      )
      .mockResolvedValueOnce(accepted("job-from-create"))
      .mockResolvedValueOnce(
        status({
          id: "job-from-create",
          status: "COMPLETED",
          progress: 100,
          result: { check: "SHA256", checksum: "c".repeat(64) },
        }),
      );
    vi.stubGlobal("fetch", fetchMock);
    render(<AppShell />);
    fireEvent.click(
      screen.getByRole("button", { name: "Run communication test" }),
    );

    await waitFor(() =>
      expect(screen.getByText("job-from-create")).toBeTruthy(),
    );
    expect(screen.getByText("c".repeat(64))).toBeTruthy();
  });

  it("keeps the last status stale and retries polling with backoff after a status error", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(health("UP"))
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ csrf_token: "csrf-token" }), {
          status: 200,
        }),
      )
      .mockResolvedValueOnce(accepted())
      .mockResolvedValueOnce(
        status({
          status: "RUNNING",
          progress: 35,
          current_step: "diagnostic_checksum",
        }),
      )
      .mockRejectedValueOnce(new Error("offline"))
      .mockResolvedValueOnce(
        status({
          status: "COMPLETED",
          progress: 100,
          result: { check: "SHA256", checksum: "b".repeat(64) },
        }),
      );
    vi.stubGlobal("fetch", fetchMock);
    render(<AppShell />);
    fireEvent.click(
      screen.getByRole("button", { name: "Run communication test" }),
    );
    await waitFor(() => expect(screen.getByText("RUNNING")).toBeTruthy());
    await waitFor(() =>
      expect(
        screen.getByText(
          /Showing the last confirmed state|Pokazujemy ostatni potwierdzony stan/,
        ),
      ).toBeTruthy(),
    );
    expect(screen.getByText(/Retrying status|Ponawianie/)).toBeTruthy();
    await waitFor(() => expect(screen.getByText("b".repeat(64))).toBeTruthy());
  });

  it("renders terminal failures and never invents a checksum", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValueOnce(health("UP"))
        .mockResolvedValueOnce(
          new Response(JSON.stringify({ csrf_token: "csrf-token" }), {
            status: 200,
          }),
        )
        .mockResolvedValueOnce(accepted("job-2"))
        .mockResolvedValueOnce(
          status({
            status: "FAILED",
            progress: 60,
            error_code: "DIAGNOSTIC_FAILED",
            error_message: "Diagnostic worker failed",
          }),
        ),
    );
    render(<AppShell />);
    fireEvent.click(
      screen.getByRole("button", { name: "Run communication test" }),
    );
    expect(await screen.findByText("Diagnostic worker failed")).toBeTruthy();
    expect(screen.getByText("FAILED")).toBeTruthy();
    expect(screen.queryByText(/SHA-256 result/i)).toBeNull();
  });

  it("shows an actionable error when the API is unavailable", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));
    render(<AppShell />);
    fireEvent.click(
      screen.getByRole("button", { name: "Run communication test" }),
    );
    expect((await screen.findByRole("alert")).textContent).toContain(
      "Unable to reach the diagnostics API",
    );
    expect(
      screen.getByRole("button", { name: "Retry diagnostic" }),
    ).toBeTruthy();
    expect(screen.queryByText(/COMPLETED/)).toBeNull();
  });

  it("reuses the idempotency key when retrying a network-failed POST", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(health("UP"))
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ csrf_token: "csrf-token" }), {
          status: 200,
        }),
      )
      .mockRejectedValueOnce(new Error("connection reset"))
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ csrf_token: "csrf-token" }), {
          status: 200,
        }),
      )
      .mockResolvedValueOnce(accepted("retried-job"))
      .mockResolvedValueOnce(
        status({
          status: "COMPLETED",
          progress: 100,
          result: { check: "SHA256", checksum: "d".repeat(64) },
        }),
      );
    vi.stubGlobal("fetch", fetchMock);
    render(<AppShell />);

    fireEvent.click(
      screen.getByRole("button", { name: "Run communication test" }),
    );
    expect(
      await screen.findByRole("button", { name: "Retry diagnostic" }),
    ).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Retry diagnostic" }));
    await waitFor(() => expect(screen.getByText("d".repeat(64))).toBeTruthy());

    const firstPost = fetchMock.mock.calls[2][1] as RequestInit;
    const retryPost = fetchMock.mock.calls[4][1] as RequestInit;
    const firstKey = (firstPost.headers as Record<string, string>)[
      "Idempotency-Key"
    ];
    expect(firstKey).toMatch(UUID_V4);
    expect(
      (retryPost.headers as Record<string, string>)["Idempotency-Key"],
    ).toBe(firstKey);
  });
});

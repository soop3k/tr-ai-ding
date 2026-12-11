import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ExecutionMonitor } from "./ExecutionMonitor";

const response = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status });

describe("execution monitor", () => {
  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
  });

  it("renders an explicit empty state when no market imports exist", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(response({ count: 0, results: [] })),
    );
    render(<ExecutionMonitor />);
    expect(await screen.findByText("No market-import executions")).toBeTruthy();
  });

  it("keeps the last job visible as stale when detail refresh fails", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        response({
          count: 1,
          results: [
            {
              id: "job-1",
              job_type: "MARKET_IMPORT",
              status: "RUNNING",
              progress: 40,
              generation: 1,
              current_step: "fetch_candles",
              updated_at: "2026-12-08T10:00:00Z",
            },
          ],
        }),
      )
      .mockResolvedValueOnce(
        response({
          id: "job-1",
          job_type: "MARKET_IMPORT",
          status: "RUNNING",
          progress: 40,
          generation: 1,
          current_step: "fetch_candles",
        }),
      )
      .mockResolvedValueOnce(
        response({
          steps: [
            {
              step_key: "fetch_candles",
              type: "PYTHON",
              status: "RUNNING",
              attempt: 1,
            },
          ],
        }),
      )
      .mockRejectedValueOnce(new Error("offline"));
    vi.stubGlobal("fetch", fetchMock);

    render(<ExecutionMonitor />);
    fireEvent.click(await screen.findByRole("button", { name: /job-1/i }));
    expect(await screen.findByText("fetch_candles")).toBeTruthy();
    await waitFor(
      () =>
        expect(
          screen.getByText(/Showing last confirmed execution state/),
        ).toBeTruthy(),
      { timeout: 3000 },
    );
  });

  it("shows the accepted retry generation without claiming completion", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        response({
          count: 1,
          results: [
            {
              id: "job-1",
              job_type: "MARKET_IMPORT",
              status: "FAILED",
              progress: 40,
              generation: 1,
              current_step: "fetch_candles",
            },
          ],
        }),
      )
      .mockResolvedValueOnce(
        response({
          id: "job-1",
          job_type: "MARKET_IMPORT",
          status: "FAILED",
          progress: 40,
          generation: 1,
          current_step: "fetch_candles",
        }),
      )
      .mockResolvedValueOnce(response({ steps: [] }))
      .mockResolvedValueOnce(response({ csrf_token: "csrf" }))
      .mockResolvedValueOnce(
        response(
          {
            job_id: "job-1",
            generation: 2,
            status: "PENDING",
            status_url: "/api/v1/system/jobs/job-1",
          },
          202,
        ),
      )
      .mockResolvedValueOnce(
        response({
          id: "job-1",
          job_type: "MARKET_IMPORT",
          status: "PENDING",
          progress: 0,
          generation: 2,
          current_step: null,
        }),
      )
      .mockResolvedValueOnce(response({ steps: [] }));
    vi.stubGlobal("fetch", fetchMock);

    render(<ExecutionMonitor />);
    fireEvent.click(await screen.findByRole("button", { name: /job-1/i }));
    await screen.findByRole("button", { name: "Retry failed import" });
    fireEvent.click(
      screen.getByRole("button", { name: "Retry failed import" }),
    );

    expect(
      await screen.findByText("Generation 2 accepted; execution is pending"),
    ).toBeTruthy();
    expect(screen.queryByText("Import completed")).toBeNull();
  });
});

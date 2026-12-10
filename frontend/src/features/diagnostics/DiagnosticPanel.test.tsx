import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { DiagnosticPanel } from "./DiagnosticPanel";

const jobUrl = "/api/v1/system/jobs/8d48fc80-729e-4e31-bdc4-e668295c3d6a";
const respond = (value: unknown) => new Response(JSON.stringify(value));
const job = (result: unknown) => ({
  id: "8d48fc80-729e-4e31-bdc4-e668295c3d6a",
  job_type: "SYSTEM_DIAGNOSTIC",
  status: "COMPLETED",
  generation: 1,
  attempt_count: 1,
  progress: 100,
  current_step: "complete",
  result,
  error_code: null,
  error_message: null,
  trace_id: null,
  correlation_id: "8d48fc80-729e-4e31-bdc4-e668295c3d6a",
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-01T10:00:00Z",
  started_at: "2026-12-01T10:00:00Z",
  finished_at: "2026-12-01T10:00:00Z",
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

async function runWithResult(result: unknown) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      if (url === "/api/v1/system/csrf")
        return respond({ csrf_token: "token" });
      if (url === "/api/v1/system/diagnostics/jobs")
        return respond({
          job_id: job({}).id,
          status: "COMPLETED",
          status_url: jobUrl,
        });
      if (url === jobUrl) return respond(job(result));
      throw new Error(`Unexpected request: ${url}`);
    }),
  );
  render(<DiagnosticPanel refresh={vi.fn()} />);
  fireEvent.click(
    screen.getByRole("button", { name: "Run communication test" }),
  );
}

it("continues to show the checksum for diagnostic results", async () => {
  await runWithResult({ check: "SHA256", checksum: "abc123" });
  expect(await screen.findByText("SHA-256 result")).toBeTruthy();
  expect(screen.getByText("abc123")).toBeTruthy();
});

it("accepts a technical-analysis result without presenting it as a checksum", async () => {
  await runWithResult({
    outcome: "COMPLETED",
    analysis_run_id: "8d48fc80-729e-4e31-bdc4-e668295c3d6a",
    snapshot_id: "8d48fc80-729e-4e31-bdc4-e668295c3d6a",
    result_url: "/results/1",
    snapshot_url: "/snapshots/1",
  });
  expect(await screen.findByText("Current step")).toBeTruthy();
  expect(screen.queryByText("SHA-256 result")).toBeNull();
});

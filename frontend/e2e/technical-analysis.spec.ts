import {
  expect,
  test,
  type APIRequestContext,
  type Page,
} from "@playwright/test";
import type { components } from "../src/generated/api";

type Accepted = components["schemas"]["JobAccepted"];
type Job = components["schemas"]["Job"];
type Run = components["schemas"]["AnalysisRun"];
type Snapshot = components["schemas"]["AnalysisSnapshot"];

// These symbols must be registered in the isolated stack's instrument search.
// TECHNICAL_SYMBOL needs sufficient deterministic closed-candle data;
// TECHNICAL_SCARCE_SYMBOL must have fewer candles than SMA's selected period.
const symbol = process.env.E2E_TECHNICAL_SYMBOL;
const scarceSymbol = process.env.E2E_TECHNICAL_SCARCE_SYMBOL;

test.describe("real UI-16 technical analysis", () => {
  test.skip(!symbol, "Requires E2E_TECHNICAL_SYMBOL in the isolated stack.");

  async function chooseInstrument(page: Page, ticker: string) {
    await page.goto("/agents");
    await expect(
      page.getByRole("heading", { name: "Nowa analiza techniczna" }),
    ).toBeVisible();
    await page.getByLabel("Symbol instrumentu").fill(ticker);
    await page.getByRole("button", { name: "Szukaj instrumentu" }).click();
    const match = page
      .getByRole("radio", { name: new RegExp(`^${ticker} ·`) })
      .first();
    await expect(match).toBeVisible();
    await match.check();
    await page.getByRole("button", { name: "Zarejestruj instrument" }).click();
    await expect(page.getByRole("status")).toContainText(
      `Zarejestrowano ${ticker}.`,
    );
  }

  async function submitRun(page: Page) {
    const acceptedResponse = page.waitForResponse(
      (response) =>
        response.url().endsWith("/api/v1/analysis/technical-runs") &&
        response.request().method() === "POST",
    );
    await page.getByRole("button", { name: "Uruchom analizę" }).click();
    const response = await acceptedResponse;
    expect(
      response.status(),
      `technical-run response: ${await response.text()}`,
    ).toBe(202);
    const accepted = (await response.json()) as Accepted;
    expect(accepted.job_id).toBeTruthy();
    return accepted;
  }

  async function waitForPersistedRun(
    page: Page,
    request: APIRequestContext,
    accepted: Accepted,
  ) {
    // The browser follows job status and result/snapshot reads; this bounded API read
    // then verifies the exact durable representation returned by those same routes.
    await expect(
      page.getByText(accepted.job_id, { exact: true }),
    ).toBeVisible();
    await expect(
      page.getByRole("heading", { name: "Wynik analizy" }),
    ).toBeVisible({ timeout: 45_000 });
    const jobResponse = await request.get(
      `/api/v1/system/jobs/${accepted.job_id}`,
    );
    expect(jobResponse.status()).toBe(200);
    const job = (await jobResponse.json()) as Job;
    expect(["COMPLETED", "FAILED"]).toContain(job.status);
    expect(job.status).toBe("COMPLETED");
    const runId = job.result?.analysis_run_id;
    expect(runId).toBeTruthy();
    const runResponse = await request.get(`/api/v1/analysis/runs/${runId}`);
    expect(runResponse.status()).toBe(200);
    const run = (await runResponse.json()) as Run;
    const snapshotResponse = await request.get(
      `/api/v1/analysis/runs/${runId}/snapshot?offset=0&limit=1`,
    );
    expect(snapshotResponse.status()).toBe(200);
    return { run, snapshot: (await snapshotResponse.json()) as Snapshot };
  }

  test("submits from UI, polls the real job and inspects persisted result and snapshot", async ({
    page,
    request,
  }) => {
    await chooseInstrument(page, symbol!);
    const accepted = await submitRun(page);
    const { run, snapshot } = await waitForPersistedRun(
      page,
      request,
      accepted,
    );
    expect(run.job_id).toBe(accepted.job_id);
    expect(run.status).toBe("COMPLETED");
    expect(run.results.length).toBeGreaterThan(0);
    expect(snapshot.id).toBe(run.snapshot_id);
    expect(snapshot.content_hash).toBeTruthy();
    expect(snapshot.total).toBeGreaterThan(0);
    for (const result of run.results) {
      expect(result.algorithm_version).toBeTruthy();
      expect(result.unit).toBeTruthy();
      if (result.status === "available")
        expect(result.values.length).toBeGreaterThan(0);
    }
  });

  test("changed parameter creates a separate run and preserves old snapshot bytes", async ({
    page,
    request,
  }) => {
    await chooseInstrument(page, symbol!);
    const configResponse = await request.get("/api/v1/analysis/configuration");
    expect(configResponse.status()).toBe(200);
    const config =
      (await configResponse.json()) as components["schemas"]["AnalysisConfiguration"];
    const indicator = Object.entries(config.indicators).find(
      ([, spec]) =>
        Object.keys(spec.parameters).length > 0 &&
        Object.values(spec.defaults).some((value) => value < 366),
    );
    expect(
      indicator,
      "configuration must publish a bounded adjustable indicator",
    ).toBeTruthy();
    const [indicatorName, spec] = indicator!;
    const parameter = Object.keys(spec.parameters)[0]!;
    const input = page
      .locator(".indicator-row")
      .filter({ hasText: indicatorName.toUpperCase() })
      .getByLabel(parameter);
    const firstAccepted = await submitRun(page);
    const first = await waitForPersistedRun(page, request, firstAccepted);
    const firstRunId = first.run.id;
    const firstSnapshotId = first.snapshot.id;
    const firstPayload = await (
      await request.get(`/api/v1/analysis/runs/${firstRunId}/snapshot`)
    ).text();

    const original = Number(await input.inputValue());
    const { minimum, maximum } = spec.parameters[parameter]!;
    const changed = original < maximum ? original + 1 : original - 1;
    expect(changed).toBeGreaterThanOrEqual(minimum);
    await input.fill(String(changed));
    const secondAccepted = await submitRun(page);
    const second = await waitForPersistedRun(page, request, secondAccepted);
    expect(second.run.id).not.toBe(firstRunId);
    expect(second.snapshot.id).not.toBe(firstSnapshotId);
    expect(second.snapshot.indicators).not.toEqual(first.snapshot.indicators);
    expect(
      await (
        await request.get(`/api/v1/analysis/runs/${firstRunId}/snapshot`)
      ).text(),
    ).toBe(firstPayload);
  });

  test("shows typed insufficient data and no fabricated numeric output", async ({
    page,
    request,
  }) => {
    test.skip(
      !scarceSymbol,
      "Requires E2E_TECHNICAL_SCARCE_SYMBOL with deliberately sparse candles.",
    );
    await chooseInstrument(page, scarceSymbol!);
    // SMA(50) forces a clear warm-up threshold using the real published controls.
    const sma = page.locator(".indicator-row").filter({ hasText: /^SMA/ });
    await sma.getByRole("checkbox").check();
    const period = sma.getByLabel("period");
    if (await period.count()) await period.fill("50");
    const accepted = await submitRun(page);
    const { run } = await waitForPersistedRun(page, request, accepted);
    expect(run.status).toBe("INSUFFICIENT_DATA");
    expect(
      run.results.some((item) => item.status === "insufficient_data"),
    ).toBe(true);
    await expect(
      page.getByRole("status").filter({ hasText: "Za mało danych" }),
    ).toBeVisible();
    const unavailable = run.results.filter(
      (item) => item.status === "insufficient_data",
    );
    expect(unavailable.every((item) => item.values.length === 0)).toBe(true);
    await expect(
      page.getByText("Brak wymaganej liczby poprawnych obserwacji.", {
        exact: true,
      }),
    ).toBeVisible();
    await expect(page.locator(".technical-result table")).toHaveCount(0);
  });
});

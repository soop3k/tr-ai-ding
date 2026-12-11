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

// Seeded exclusively by the disposable stack in tasks/run-e2e.sh.
const symbol = "E2ESMA";
const scarceSymbol = "E2ESCARCE";

async function chooseInstrumentAndSma(
  page: Page,
  ticker: string,
  period: number,
  historyDays: number,
) {
  await page.goto("/agents");
  const analysis = page.getByRole("region", {
    name: "Nowa analiza techniczna",
  });
  await expect(
    analysis.getByRole("heading", { name: "Nowa analiza techniczna" }),
  ).toBeVisible();
  await analysis.getByLabel("Symbol instrumentu", { exact: true }).fill(ticker);
  await analysis
    .getByRole("button", { name: "Szukaj instrumentu", exact: true })
    .click();
  await analysis
    .getByRole("radio", { name: new RegExp(`^${ticker} ·`) })
    .check();
  await analysis
    .getByRole("button", { name: "Zarejestruj instrument", exact: true })
    .click();
  await expect(
    analysis.getByText(`Zarejestrowano ${ticker}.`, { exact: true }),
  ).toBeVisible();
  const range = analysis.getByRole("group", { name: "Zakres danych" });
  await range.getByRole("combobox").selectOption("1D");
  await range
    .getByRole("spinbutton", { name: "Liczba dni" })
    .fill(String(historyDays));
  const controls = analysis.getByRole("group", { name: "Wskaźniki i parametry" });
  for (const indicator of await controls.getByRole("checkbox", { name: /^(?!SMA\b)/ }).all()) {
    await indicator.uncheck();
  }
  await controls.getByRole("checkbox", { name: /^SMA\b/ }).check();
  const input = controls.getByLabel("period", { exact: true });
  await input.fill(String(period));
  return input;
}

async function submitRun(page: Page) {
  const acceptedResponse = page.waitForResponse(
    (response) =>
      new URL(response.url()).pathname === "/api/v1/analysis/technical-runs" &&
      response.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Uruchom analizę" }).click();
  const response = await acceptedResponse;
  expect(response.status(), `technical-run response: ${await response.text()}`).toBe(202);
  return (await response.json()) as Accepted;
}

async function readPersistedRun(page: Page, request: APIRequestContext, accepted: Accepted) {
  await expect(page.getByText(accepted.job_id, { exact: true })).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Wynik analizy" }),
  ).toBeVisible({ timeout: 45_000 });

  const jobResponse = await request.get(`/api/v1/system/jobs/${accepted.job_id}`);
  expect(jobResponse.ok()).toBe(true);
  const job = (await jobResponse.json()) as Job;
  expect(job.job_type).toBe("TECHNICAL_ANALYSIS");
  expect(job.status).toBe("COMPLETED");
  const refs = job.result;
  if (!refs || !("analysis_run_id" in refs)) throw new Error("Missing technical run references");
  expect(refs.result_url).toBe(`/api/v1/analysis/runs/${refs.analysis_run_id}`);
  expect(refs.snapshot_url).toBe(`${refs.result_url}/snapshot`);
  await expect(page.getByRole("link", { name: /^Otwórz dane wejściowe/ })).toHaveAttribute(
    "href", refs.snapshot_url,
  );

  const runResponse = await request.get(refs.result_url);
  const snapshotResponse = await request.get(refs.snapshot_url);
  expect(runResponse.ok()).toBe(true);
  expect(snapshotResponse.ok()).toBe(true);
  const run = (await runResponse.json()) as Run;
  const snapshot = (await snapshotResponse.json()) as Snapshot;
  expect(run.id).toBe(refs.analysis_run_id);
  expect(run.job_id).toBe(accepted.job_id);
  expect(run.status).toBe(refs.outcome);
  expect(snapshot.id).toBe(run.snapshot_id);
  expect(snapshot.id).toBe(refs.snapshot_id);
  expect(snapshot.content_hash).toBeTruthy();
  await expect(page.getByText(snapshot.content_hash, { exact: true })).toBeVisible();

  return {
    run,
    snapshot,
    refs,
    runBytes: await runResponse.body(),
    snapshotBytes: await snapshotResponse.body(),
  };
}

async function expectPriorRunUnchanged(
  request: APIRequestContext,
  first: Awaited<ReturnType<typeof readPersistedRun>>,
) {
  const priorSnapshot = await request.get(first.refs.snapshot_url);
  const priorRun = await request.get(first.refs.result_url);
  expect(priorSnapshot.ok()).toBe(true);
  expect(priorRun.ok()).toBe(true);
  expect(await priorSnapshot.body()).toEqual(first.snapshotBytes);
  expect(await priorRun.body()).toEqual(first.runBytes);
}

test.describe("real UI-16 technical analysis", () => {
  test.describe.configure({ timeout: 90_000 });

  test("submits a manual SMA and renders the real persisted result and snapshot", async ({ page, request }) => {
    await chooseInstrumentAndSma(page, symbol, 2, 30);
    const { run, snapshot } = await readPersistedRun(page, request, await submitRun(page));

    expect(run.status).toBe("COMPLETED");
    expect(snapshot.total).toBe(4);
    expect(snapshot.interval).toBe("1D");
    expect(snapshot.indicators).toEqual({ sma: { period: 2 } });
    expect(run.results).toHaveLength(1);
    const result = run.results[0]!;
    expect(result).toMatchObject({
      indicator: "sma", status: "available", unit: "price", parameters: { period: 2 },
    });
    expect(result.algorithm_version).toBeTruthy();
    expect(result.evidence_refs).not.toHaveLength(0);
    expect(result.values).toHaveLength(3);
    expect(result.values.at(-1)).toMatchObject({ timestamp: expect.any(String), value: "12.5" });
    await expect(page.getByRole("heading", { name: "SMA · price" })).toBeVisible();
    await expect(page.getByRole("cell", { name: "12.5", exact: true })).toBeVisible();
  });

  test("changed SMA period creates a separate run and preserves prior result and snapshot bytes", async ({ page, request }) => {
    // Distinct history intent prevents active-job deduplication with the parallel manual test.
    const period = await chooseInstrumentAndSma(page, symbol, 2, 31);
    const first = await readPersistedRun(page, request, await submitRun(page));
    await period.fill("3");
    const second = await readPersistedRun(page, request, await submitRun(page));
    expect(second.run.id).not.toBe(first.run.id);
    expect(second.snapshot.id).not.toBe(first.snapshot.id);
    expect(second.snapshot.content_hash).not.toBe(first.snapshot.content_hash);
    expect(second.snapshot.indicators).toEqual({ sma: { period: 3 } });
    expect(second.snapshot.candles).toEqual(first.snapshot.candles);
    expect(second.run.results[0]?.values.at(-1)).toMatchObject({ value: "12" });

    await expectPriorRunUnchanged(request, first);
  });

  test("shows typed insufficient data without rendering numeric output", async ({ page, request }) => {
    const period = await chooseInstrumentAndSma(page, scarceSymbol, 2, 30);
    const first = await readPersistedRun(page, request, await submitRun(page));
    expect(first.run.status).toBe("COMPLETED");
    await period.fill("3");
    const { run, snapshot } = await readPersistedRun(page, request, await submitRun(page));
    expect(run.id).not.toBe(first.run.id);
    expect(snapshot.id).not.toBe(first.snapshot.id);
    expect(snapshot.total).toBe(2);
    expect(run.status).toBe("INSUFFICIENT_DATA");
    expect(run.results).toHaveLength(1);
    expect(run.results[0]).toMatchObject({
      indicator: "sma", status: "insufficient_data", values: [],
    });
    await expect(page.getByRole("status").filter({ hasText: "Za mało danych" })).toBeVisible();
    await expect(page.getByText("Brak wymaganej liczby poprawnych obserwacji.", { exact: true })).toBeVisible();
    await expect(page.getByRole("table", { name: "Wartości sma" })).toHaveCount(0);
    await expectPriorRunUnchanged(request, first);
  });
});

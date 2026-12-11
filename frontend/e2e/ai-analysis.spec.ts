import {
  expect,
  test,
  type APIRequestContext,
  type Locator,
  type Page,
} from "@playwright/test";
import type { components } from "../src/generated/api";

type Job = components["schemas"]["Job"];
const fixtureEnabled = process.env.E2E_AI_FIXTURE === "1";
const aiName = "Nowa analiza AI lub pełna";
const scopedAI = (page: Page) => page.getByRole("region", { name: aiName });

async function registerInstrument(panel: Locator, ticker: string) {
  await panel.getByLabel("Symbol instrumentu", { exact: true }).fill(ticker);
  await panel
    .getByRole("button", { name: "Szukaj instrumentu", exact: true })
    .click();
  await panel.getByRole("radio", { name: new RegExp(`^${ticker} ·`) }).check();
  await panel
    .getByRole("button", { name: "Zarejestruj instrument", exact: true })
    .click();
  await expect(
    panel.getByText(`Zarejestrowano ${ticker}.`, { exact: true }),
  ).toBeVisible();
}

async function selectSMA(panel: Locator, period: number) {
  await panel.getByRole("spinbutton", { name: "Liczba dni" }).fill("33");
  const controls = panel.getByRole("group", { name: "Wskaźniki i parametry" });
  for (const indicator of await controls
    .getByRole("checkbox", { name: /^(?!SMA\b)/ })
    .all()) {
    await indicator.uncheck();
  }
  await controls.getByRole("checkbox", { name: /^SMA\b/ }).check();
  await controls.getByLabel("period", { exact: true }).fill(String(period));
}

async function saveTechnicalEvidence(page: Page, ticker: string, period: number) {
  const panel = page.getByRole("region", { name: "Nowa analiza techniczna" });
  await registerInstrument(panel, ticker);
  await selectSMA(panel, period);
  const pending = page.waitForResponse(
    (response) =>
      new URL(response.url()).pathname === "/api/v1/analysis/technical-runs" &&
      response.request().method() === "POST",
  );
  await panel
    .getByRole("button", { name: "Uruchom analizę", exact: true })
    .click();
  const response = await pending;
  expect(response.status(), await response.text()).toBe(202);
  const accepted: components["schemas"]["JobAccepted"] = await response.json();
  await expect(
    panel.getByRole("heading", { name: "Wynik analizy" }),
  ).toBeVisible({ timeout: 45_000 });
  return accepted;
}

async function completedJob(request: APIRequestContext, statusUrl: string) {
  await expect
    .poll(
      async () => {
        const status = await request.get(statusUrl);
        expect(status.ok()).toBe(true);
        const job: Job = await status.json();
        if (job.status === "FAILED" || job.status === "CANCELLED") {
          throw new Error(`Analysis ${job.status}: ${job.error_code ?? "unknown"}`);
        }
        return job.status;
      },
      { timeout: 45_000 },
    )
    .toBe("COMPLETED");
  const jobResponse = await request.get(statusUrl);
  expect(jobResponse.ok()).toBe(true);
  return (await jobResponse.json()) as Job;
}

test("unconfigured AI remains blocked without disabling Python analysis controls", async ({
  page,
}) => {
  test.skip(
    fixtureEnabled,
    "This case uses the default inert model configuration.",
  );
  await page.goto("/agents");
  const ai = scopedAI(page);
  await expect(
    ai.getByText("Brak skonfigurowanej trasy modelu."),
  ).toBeVisible();
  await expect(
    ai.getByRole("button", { name: "Uruchom analizę AI" }),
  ).toBeDisabled();
  await ai.getByRole("radio", { name: "Pełna analiza" }).check();
  await expect(
    ai.getByRole("button", { name: "Uruchom pełną analizę" }),
  ).toBeDisabled();
  await expect(
    page
      .getByRole("region", { name: "Nowa analiza techniczna" })
      .getByLabel("Symbol instrumentu"),
  ).toBeEnabled();
});

test.describe("UI-16 with disposable model transport", () => {
  test.skip(
    !fixtureEnabled,
    "Requires the disposable model transport (E2E_AI_FIXTURE=1).",
  );
  test.describe.configure({ timeout: 90_000 });

  test("opens persisted AI evidence and accounted usage from its job", async ({
    page,
    request,
  }) => {
    await page.goto("/agents");
    const technical = await saveTechnicalEvidence(page, "E2ESMA", 2);
    const ai = scopedAI(page);
    await ai
      .getByRole("button", { name: "Wybierz zapisany wynik techniczny" })
      .click();
    await expect(
      ai.getByRole("option", { name: new RegExp(technical.job_id) }),
    ).toHaveCount(1);
    await ai
      .getByLabel("Zakończona analiza techniczna")
      .selectOption(technical.job_id);
    const pending = page.waitForResponse(
      (response) =>
        new URL(response.url()).pathname === "/api/v1/analysis/ai-runs" &&
        response.request().method() === "POST",
    );
    await ai.getByRole("button", { name: "Uruchom analizę AI" }).click();
    const response = await pending;
    expect(response.status(), await response.text()).toBe(202);
    const accepted: components["schemas"]["JobAccepted"] =
      await response.json();
    await ai.getByRole("link", { name: "Otwórz zadanie analizy" }).click();
    await expect(page).toHaveURL(new RegExp(`job=${accepted.job_id}`));
    const job = await completedJob(request, accepted.status_url);
    expect(job.status).toBe("COMPLETED");
    expect(job.job_type).toBe("AI_ANALYSIS");
    expect(job.analysis_run_id).toBeTruthy();
    await expect(
      page.getByRole("heading", { name: "Wynik analizy AI" }),
    ).toBeVisible({ timeout: 45_000 });
    await expect(page.getByRole("heading", { name: "Synteza" })).toBeVisible();
    await expect(
      page.getByRole("link", { name: "Otwórz dane wejściowe analizy AI" }),
    ).toHaveAttribute(
      "href",
      `/api/v1/analysis/runs/${job.analysis_run_id}/snapshot`,
    );
    await expect(page.getByRole("cell", { name: "42 / 12" })).toHaveCount(3);
  });

  test("submits a full run and reopens its persisted synthesis", async ({
    page,
    request,
  }) => {
    await page.goto("/agents");
    const ai = scopedAI(page);
    await ai.getByRole("radio", { name: "Pełna analiza" }).check();
    await registerInstrument(ai, "E2EFULL");
    await selectSMA(ai, 2);
    const pending = page.waitForResponse(
      (response) =>
        new URL(response.url()).pathname === "/api/v1/analysis/runs" &&
        response.request().method() === "POST",
    );
    await ai.getByRole("button", { name: "Uruchom pełną analizę" }).click();
    const response = await pending;
    expect(response.status(), await response.text()).toBe(202);
    const accepted: components["schemas"]["JobAccepted"] = await response.json();
    await ai.getByRole("link", { name: "Otwórz zadanie analizy" }).click();
    await expect(page).toHaveURL(new RegExp(`job=${accepted.job_id}`));
    const job = await completedJob(request, accepted.status_url);
    expect(job.job_type).toBe("FULL_ANALYSIS");
    const detail = await request.get(
      `/api/v1/analysis/runs/${job.analysis_run_id}`,
    );
    expect(detail.ok()).toBe(true);
    expect((await detail.json()).report.scope).toBe("FULL");
    await expect(page.getByRole("heading", { name: "Synteza" })).toBeVisible();
    await expect(page.getByRole("cell", { name: "42 / 12" })).toHaveCount(3);
  });

  test("rejects prior technical evidence with insufficient data before AI dispatch", async ({
    page,
  }) => {
    await page.goto("/agents");
    const technical = await saveTechnicalEvidence(page, "E2ESCARCE", 19);
    const ai = scopedAI(page);
    await ai
      .getByRole("button", { name: "Wybierz zapisany wynik techniczny" })
      .click();
    await expect(
      ai.getByRole("option", { name: new RegExp(technical.job_id) }),
    ).toHaveCount(1);
    await ai
      .getByLabel("Zakończona analiza techniczna")
      .selectOption(technical.job_id);
    await expect(
      ai.getByText(
        "Ten wynik nie dostarcza wystarczających zapisanych danych. Wybierz inny wynik.",
      ),
    ).toBeVisible();
    await expect(
      ai.getByRole("button", { name: "Uruchom analizę AI" }),
    ).toBeDisabled();
    await expect(
      ai.getByRole("link", { name: "Otwórz zadanie analizy" }),
    ).toHaveCount(0);
  });
});

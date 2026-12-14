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
  await controls
    .getByLabel("Okres (świece)", { exact: true })
    .fill(String(period));
}

async function saveTechnicalEvidence(
  page: Page,
  ticker: string,
  period: number,
) {
  await page.goto("/agents?new=technical");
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
  await page.getByRole("link", { name: "Analiza AI lub pełna" }).click();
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
          throw new Error(
            `Analysis ${job.status}: ${job.error_code ?? "unknown"}`,
          );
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
  await page.goto("/agents?new=ai");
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
  await page.getByRole("link", { name: "Analiza techniczna" }).click();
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
    await ai
      .getByText("Agenci i modele tego uruchomienia", { exact: true })
      .click();
    await ai.getByLabel("Trasa: Techniczny").selectOption("browser-model");
    await ai.getByLabel("Temperatura: Techniczny").fill("0.5");
    await ai.getByLabel("Limit tokenów: Techniczny").fill("128");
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
    const run = await request.get(
      `/api/v1/analysis/runs/${job.analysis_run_id}`,
    );
    expect(run.ok()).toBe(true);
    expect((await run.json()).config.routes.technical).toMatchObject({
      primary: "browser-model",
      temperature: "0.5",
      max_output_tokens: 128,
    });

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
    await page.goto("/agents?new=ai");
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
    const accepted: components["schemas"]["JobAccepted"] =
      await response.json();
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
    await page.getByText("Kroki i próby zadania", { exact: true }).click();
    const graph = page.getByRole("list", { name: "Graf zależności kroków" });
    await expect(
      graph.getByText(
        "Zależy od: Interpretacja techniczna, Analiza fundamentalna",
      ),
    ).toBeVisible();
    const synthesis = graph.getByRole("button", {
      name: "Synteza",
      exact: true,
    });
    await synthesis.focus();
    await page.keyboard.press("Enter");
    const attempts = page.getByRole("region", { name: "Próby: Synteza" });
    await expect(attempts).toBeVisible();
    const attemptsTable = attempts.getByRole("table", {
      name: "Historia prób kroku",
    });
    await expect(
      attemptsTable.getByText("COMPLETED", { exact: true }),
    ).toBeVisible();
    await expect(
      attempts.getByRole("link", { name: "Zapis użycia modelu" }),
    ).toBeVisible();
    await page.getByRole("button", { name: "Tabela", exact: true }).click();
    await expect(
      page.getByRole("table", { name: "Kroki i zależności" }),
    ).toBeVisible();
    await expect(attempts).toBeVisible();
    await page.getByRole("link", { name: "Wróć do monitoringu zadań" }).click();
    const stats = page.getByRole("region", { name: "Statystyki wykonania" });
    await expect(
      stats.getByRole("table", { name: "Użycie według agenta i modelu" }),
    ).toBeVisible();
    await expect(
      stats.getByText("Nierozliczone wywołania", { exact: true }),
    ).toBeVisible();
  });

  test("cancels an active run and retains the charge without publishing a report", async ({
    page,
    request,
  }) => {
    await page.goto("/agents?new=ai");
    const ai = scopedAI(page);
    await ai.getByRole("radio", { name: "Pełna analiza" }).check();
    await registerInstrument(ai, "E2EFULL");
    await selectSMA(ai, 2);
    await ai
      .getByText("Agenci i modele tego uruchomienia", { exact: true })
      .click();
    await ai
      .getByRole("checkbox", { name: "Fundamentalny", exact: true })
      .uncheck();
    await ai.getByLabel("Trasa: Techniczny").selectOption("browser-cancel");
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

    let runId: string | null | undefined;
    const readUsage = async () => {
      const job = await request.get(accepted.status_url);
      expect(job.ok()).toBe(true);
      runId = ((await job.json()) as Job).analysis_run_id;
      if (!runId) return [];
      const usage = await request.get(`/api/v1/analysis/runs/${runId}/usage`);
      expect(usage.ok()).toBe(true);
      return (await usage.json()).results;
    };
    await expect.poll(readUsage, { timeout: 45_000 }).toMatchObject([
      { model: "browser-cancel", outcome: "RESERVED" },
    ]);

    await page.getByRole("button", { name: "Anuluj analizę" }).click();
    await page.getByRole("button", { name: "Potwierdź anulowanie" }).click();
    await expect(page.getByText(/Analiza anulowana\./)).toBeVisible();
    await expect.poll(readUsage).toMatchObject([
      {
        model: "browser-cancel",
        outcome: "CHARGED",
        prompt_tokens: 42,
        completion_tokens: 12,
      },
    ]);
    const detail = await request.get(`/api/v1/analysis/runs/${runId}`);
    expect(detail.ok()).toBe(true);
    expect((await detail.json()).report).toBeNull();
  });

  test("rejects prior technical evidence with insufficient data before AI dispatch", async ({
    page,
  }) => {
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

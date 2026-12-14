import { expect, test } from "@playwright/test";
import type { components } from "../src/generated/api";

type JobPage = components["schemas"]["JobPage"];
type Registered = components["schemas"]["RegisteredInstrument"];

test("opens on the active job queue and keeps manual forms in a separate view", async ({
  page,
}) => {
  const activeQueue = page.waitForResponse((response) => {
    const url = new URL(response.url());
    return (
      url.pathname === "/api/v1/system/jobs" &&
      url.searchParams.get("active") === "true"
    );
  });
  await page.goto("/");
  expect((await activeQueue).ok()).toBe(true);
  await expect(
    page.getByRole("heading", { name: "Monitoring zadań" }),
  ).toBeVisible();
  await expect(
    page.getByRole("region", { name: "Kolejka zadań" }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Import historyczny" }),
  ).toHaveCount(0);
  await page.getByRole("link", { name: "Nowe zadanie" }).click();
  await expect(page).toHaveURL(/\/agents\?new=import$/);
  await expect(
    page.getByRole("heading", { name: "Import historyczny" }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Analiza techniczna" }).click();
  await expect(
    page.getByRole("heading", { name: "Nowa analiza techniczna" }),
  ).toBeVisible();
});

test("filters and pages persisted job history before reopening an import", async ({
  page,
}) => {
  await page.goto("/settings/sources");
  await expect(
    page.getByRole("heading", { name: "Źródła danych" }),
  ).toBeVisible();
  expect(
    await page.getByRole("heading", { name: "Import historyczny" }).count(),
  ).toBe(0);
  await page.getByRole("link", { name: "Otwórz monitoring zadań" }).click();
  await expect(page).toHaveURL(/\/agents$/);
  const initial = await page.request.get(
    "/api/v1/system/jobs?type=MARKET_IMPORT&status=COMPLETED",
  );
  expect(initial.ok()).toBe(true);
  const jobs = (await initial.json()) as JobPage;
  const instrument = jobs.results.find(
    (job) => job.instrument?.ticker === "E2ESMA",
  )?.instrument;
  expect(
    instrument,
    "The disposable stack seeds durable import history",
  ).toBeDefined();
  const history = page.getByRole("region", { name: "Kolejka zadań" });
  await history.getByRole("button", { name: "Wszystkie" }).click();
  await history.getByLabel("Typ zadania").selectOption("MARKET_IMPORT");
  await history.getByLabel("Status").selectOption("COMPLETED");
  await history.getByLabel("ID instrumentu").fill(instrument!.id);
  await history.getByRole("button", { name: "Filtruj" }).click();
  await expect(history.getByText(/^Strona 1 ·/)).toBeVisible();

  const next = page.waitForResponse((response) => {
    const { pathname, searchParams } = new URL(response.url());
    return (
      pathname === "/api/v1/system/jobs" && searchParams.get("page") === "2"
    );
  });
  await history.getByRole("button", { name: "Następna" }).click();
  const second = await next;
  expect(second.ok()).toBe(true);
  const filters = new URL(second.url()).searchParams;
  expect(filters.get("status")).toBe("COMPLETED");
  expect(filters.get("instrument")).toBe(instrument!.id);
  expect(filters.get("type")).toBe("MARKET_IMPORT");
  const secondPage = (await second.json()) as JobPage;
  expect(secondPage.results).toHaveLength(1);
  const jobId = secondPage.results[0].id;
  await history.getByRole("link", { name: jobId }).click();
  await expect(page).toHaveURL(new RegExp(`/agents\\?job=${jobId}$`));
  await expect(
    page.getByRole("heading", { name: "Wynik importu" }),
  ).toBeVisible();
  await expect(
    page.getByText("Feed", { exact: true }).locator("+ dd"),
  ).toHaveText("iex");
  await expect(
    page.getByText("Nowe świece", { exact: true }).locator("+ dd"),
  ).toHaveText("4");
});

test("chooses an exact search match and reads routed quote and partial fundamentals", async ({
  page,
}) => {
  await page.goto("/agents?new=import");
  const form = page.getByRole("region", { name: "Import historyczny" });
  await form.getByLabel("Źródło wyszukiwania").selectOption("TWELVE_DATA");
  await form
    .getByLabel("Symbol lub nazwa instrumentu do importu")
    .fill("Browser Quote");
  await form
    .getByRole("button", { name: "Szukaj instrumentu do importu" })
    .click();
  const exact = form.getByRole("radio", {
    name: /E2EQUOTE · XNAS · USD · TWELVE_DATA · STOCK/,
  });
  await expect(exact).toBeVisible();
  await expect(
    form.getByRole("radio", {
      name: /E2EQUOTE · XNYS · USD · TWELVE_DATA · ETF/,
    }),
  ).toBeVisible();
  const register = form.getByRole("button", {
    name: "Zarejestruj instrument do importu",
  });
  await expect(register).toBeDisabled();
  await exact.check();
  const recorded = page.waitForResponse(
    (response) =>
      new URL(response.url()).pathname === "/api/v1/instruments" &&
      response.request().method() === "POST",
  );
  await register.click();
  const registration = await recorded;
  expect(registration.ok(), await registration.text()).toBe(true);
  expect((await registration.json()) as Registered).toMatchObject({
    ticker: "E2EQUOTE",
    exchange: "XNAS",
    currency: "USD",
    type: "STOCK",
    provider_mapping: {
      provider: "TWELVE_DATA",
      provider_symbol: "E2EQUOTE",
      venue: "XNAS",
    },
  });
  await expect(form.getByText("Zarejestrowano E2EQUOTE.")).toBeVisible();
  await form.getByRole("button", { name: "Pobierz dane rynkowe" }).click();
  const details = form.getByRole("region", { name: "Notowanie i fundamenty" });
  await expect(details.getByText("199.125 USD", { exact: true })).toBeVisible();
  await expect(
    details.getByText("E2EQUOTE / XNAS", { exact: true }),
  ).toHaveCount(2);
  await expect(details.getByText("TWELVE_DATA", { exact: true })).toHaveCount(
    4,
  );
  await expect(
    details.getByText("Kapitalizacja").locator("+ dd"),
  ).toContainText("3000000000 USD");
  await expect(details.getByText("Sektor").locator("+ dd")).toContainText(
    "Technology",
  );
  await expect(details.getByText("Branża").locator("+ dd")).toHaveText(
    "Brak danych",
  );
  await expect(details.getByText("Nieznana", { exact: true })).toBeVisible();
  await expect(details.getByText(/TWELVE_DATA · PROFILE/)).toContainText(
    "czas nieznany",
  );
});

test("reopens a persisted blocked fallback without reporting a successful import", async ({
  page,
}) => {
  await page.goto("/agents");
  const history = page.getByRole("region", { name: "Kolejka zadań" });
  await history.getByRole("button", { name: "Wszystkie" }).click();
  const seedResponse = await page.request.get(
    "/api/v1/system/jobs?type=MARKET_IMPORT&status=COMPLETED",
  );
  expect(seedResponse.ok()).toBe(true);
  const seed = (await seedResponse.json()) as JobPage;
  const instrument = seed.results.find(
    (job) => job.instrument?.ticker === "E2ESMA",
  )?.instrument;
  expect(instrument).toBeDefined();
  await history.getByLabel("Status").selectOption("FAILED");
  await history.getByLabel("ID instrumentu").fill(instrument!.id);
  const filtered = page.waitForResponse(
    (response) =>
      new URL(response.url()).pathname === "/api/v1/system/jobs" &&
      new URL(response.url()).searchParams.get("status") === "FAILED",
  );
  await history.getByRole("button", { name: "Filtruj" }).click();
  const response = await filtered;
  expect(response.ok()).toBe(true);
  const jobs = (await response.json()) as JobPage;
  expect(jobs.results).toHaveLength(1);
  await history.getByRole("link", { name: jobs.results[0].id }).click();
  await expect(
    page.getByText("DATA_INCOMPATIBLE", { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Próby trasowania" }),
  ).toBeVisible();
  await expect(
    page.getByText("ALPACA: PROVIDER_UNAVAILABLE", { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Wynik importu" }),
  ).toHaveCount(0);
});

test("submits only the bounded source-probe window for a Twelve Data import", async ({
  page,
  request,
}) => {
  const sourcesResponse = await request.get("/api/v1/sources");
  expect(sourcesResponse.ok()).toBe(true);
  const sources =
    (await sourcesResponse.json()) as components["schemas"]["SourceList"];
  const twelve = sources.sources.find(({ id }) => id === "TWELVE_DATA");
  expect(twelve).toMatchObject({
    provider_symbol: "AAPL",
    provider_venue: "XNGS",
    coverage_start: expect.any(String),
    coverage_end: expect.any(String),
  });
  await page.goto("/agents?new=import");
  const form = page.getByRole("region", { name: "Import historyczny" });
  await form.getByLabel("Źródło wyszukiwania").selectOption("TWELVE_DATA");
  await form.getByLabel("Symbol lub nazwa instrumentu do importu").fill("AAPL");
  await form
    .getByRole("button", { name: "Szukaj instrumentu do importu" })
    .click();
  await form
    .getByRole("radio", { name: /AAPL · XNGS · USD · TWELVE_DATA/ })
    .check();
  await form
    .getByRole("button", { name: "Zarejestruj instrument do importu" })
    .click();
  await expect(
    form.getByText(/Zweryfikowany zakres Twelve Data/),
  ).toBeVisible();

  await expect(form.getByText(/Instrument: AAPL · XNAS/)).toBeVisible();
  await expect(
    form.getByText("Mapowanie źródła: TWELVE_DATA · AAPL · XNGS"),
  ).toBeVisible();
  const accepted = page.waitForResponse(
    (response) =>
      new URL(response.url()).pathname === "/api/v1/imports" &&
      response.request().method() === "POST",
  );
  await form.getByRole("button", { name: "Zleć import" }).click();
  const response = await accepted;
  expect(response.status(), await response.text()).toBe(202);
  expect(response.request().postDataJSON()).toMatchObject({
    feed: "twelve_data",
    interval: "1D",
    adjustment: "raw",
    from_date: twelve?.coverage_start,
    to_date: twelve?.coverage_end,
  });
  const result =
    (await response.json()) as components["schemas"]["JobAccepted"];
  await expect(
    form.getByRole("link", { name: "Sprawdź postęp importu" }),
  ).toHaveAttribute("href", `/agents?job=${result.job_id}`);
});

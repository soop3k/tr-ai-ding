import { expect, test } from "@playwright/test";
import type { components } from "../src/generated/marketApi";

test("reads Alpaca configuration through the real source settings screen", async ({
  page,
}) => {
  await page.goto("/system");
  const sourceRead = page.waitForResponse(
    (response) =>
      new URL(response.url()).pathname === "/api/v1/sources" &&
      response.request().method() === "GET",
  );
  await page.getByRole("link", { name: "Źródła danych" }).click();
  await expect(page).toHaveURL(/\/settings\/sources$/);
  await expect(
    page.getByRole("heading", { name: "Źródła danych" }),
  ).toBeVisible();

  const response = await sourceRead;
  expect(response.status()).toBe(200);
  const payload = (await response.json()) as {
    sources: { id: string; configured: boolean }[];
  };
  const alpaca = payload.sources.find(({ id }) => id === "ALPACA");
  expect(alpaca).toBeDefined();
  await expect(page.getByText("Alpaca Markets", { exact: true })).toBeVisible();
  const testConnection = page.getByRole("button", {
    name: "Testuj połączenie",
  });
  if (alpaca?.configured) {
    await expect(testConnection).toBeEnabled();
  } else {
    await expect(
      page.getByText("Brak konfiguracji", { exact: true }),
    ).toBeVisible();
    await expect(testConnection).toBeDisabled();
    await expect(
      page.getByRole("button", { name: "Szukaj instrumentu" }),
    ).toBeDisabled();
    await expect(
      page.getByRole("button", { name: "Zleć import" }),
    ).toBeDisabled();
  }

  const refreshed = page.waitForResponse(
    (fresh) =>
      new URL(fresh.url()).pathname === "/api/v1/sources" &&
      fresh.request().method() === "GET",
  );
  await page.getByRole("button", { name: "Odśwież źródła" }).click();
  expect((await refreshed).status()).toBe(200);
  await expect(page.getByText("Alpaca Markets", { exact: true })).toBeVisible();
});

test("uses live Alpaca metadata to register an undifferentiated US equity", async ({
  page,
}) => {
  const symbol = process.env.E2E_ALPACA_ASSETS_SYMBOL;
  test.skip(
    !symbol,
    "Requires configured Alpaca Assets credentials on the isolated stack.",
  );
  await page.goto("/settings/sources");
  await expect(page.getByText("Skonfigurowano", { exact: true })).toBeVisible();
  await page.getByLabel("Symbol instrumentu").fill(symbol!);
  const searched = page.waitForResponse(
    (response) =>
      new URL(response.url()).pathname === "/api/v1/instruments/search",
  );
  await page.getByRole("button", { name: "Szukaj instrumentu" }).click();
  const response = await searched;
  expect(response.status()).toBe(200);
  const assets = (await response.json())
    .results as components["schemas"]["InstrumentSearchMatch"][];
  const asset = assets.find((row) => row.symbol === symbol!.toUpperCase());
  expect(asset).toMatchObject({
    asset_class: "us_equity",
    status: "active",
    exchange: expect.any(String),
    type: "US_EQUITY",
    capability: "HISTORICAL_BARS",
  });
  const result = page.getByRole("radio", {
    name: new RegExp(`^${asset!.symbol} · ${asset!.exchange} ·`),
  });
  await result.check();
  await expect(result).toBeChecked();
  const registered = page.waitForResponse(
    (reply) =>
      new URL(reply.url()).pathname === "/api/v1/instruments" &&
      reply.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Zarejestruj instrument" }).click();
  const registration = await registered;
  expect(registration.status()).toBe(200);
  expect(await registration.json()).toMatchObject({
    ticker: asset!.symbol,
    exchange: asset!.exchange,
    type: "US_EQUITY",
    provider_mapping: { provider: "ALPACA", provider_symbol: asset!.symbol },
  });
  await expect(
    page.getByText(`Zarejestrowano ${asset!.symbol}.`),
  ).toBeVisible();
  await expect(page.getByRole("button", { name: "Zleć import" })).toBeEnabled();
});

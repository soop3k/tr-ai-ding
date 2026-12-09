import { expect, test } from "@playwright/test";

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

test("uses live Alpaca metadata to discover the canonical instrument", async ({
  page,
}) => {
  const symbol = process.env.E2E_ALPACA_ASSETS_SYMBOL;
  test.skip(
    !symbol,
    "Requires configured Alpaca Assets credentials on the isolated stack.",
  );
  await page.goto("/settings/sources");
  await page.getByLabelText("Symbol instrumentu").fill(symbol!);
  const searched = page.waitForResponse(
    (response) =>
      new URL(response.url()).pathname === "/api/v1/instruments/search",
  );
  await page.getByRole("button", { name: "Szukaj instrumentu" }).click();
  const response = await searched;
  expect(response.status()).toBe(200);
  const assets = (await response.json()).results as {
    symbol: string;
    exchange: string;
    asset_class: string;
    status: string;
    type: string | null;
  }[];
  const asset = assets.find((row) => row.symbol === symbol!.toUpperCase());
  expect(asset).toMatchObject({
    asset_class: "us_equity",
    status: "active",
    exchange: expect.any(String),
  });
  await expect(
    page.getByRole("radio", {
      name: new RegExp(`^${asset!.symbol} · ${asset!.exchange} ·`),
    }),
  ).toBeVisible();
});

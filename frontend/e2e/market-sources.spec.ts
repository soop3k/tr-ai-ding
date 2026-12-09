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

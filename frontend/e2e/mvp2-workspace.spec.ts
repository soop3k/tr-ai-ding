import { expect, test } from "@playwright/test";

test("opens the MVP-2 workspace screens without starting provider work", async ({ page }) => {
  const providerCalls: string[] = [];
  page.on("request", (request) => {
    if (request.url().includes("/api/v1/instruments/search")) providerCalls.push(request.url());
  });

  await page.goto("/dashboard");
  await expect(page.getByRole("heading", { name: "Pulpit analityczny" })).toBeVisible();
  await expect(page.getByText("Odświeżenie nie uruchamia importu ani analizy.")).toBeVisible();

  await page.getByRole("link", { name: "Obserwowane" }).click();
  await expect(page).toHaveURL(/\/watchlist$/);
  await expect(page.getByRole("heading", { name: "Obserwowane instrumenty" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Szukaj u dostawcy" })).toHaveCount(0);
  expect(providerCalls).toEqual([]);

  await page.getByRole("link", { name: "Ustawienia" }).click();
  await expect(page).toHaveURL(/\/settings$/);
  await expect(page.getByRole("heading", { name: "Ustawienia" })).toBeVisible();
  await expect(page.getByText("Preferencje są trwałe")).toBeVisible();

  await page.getByRole("link", { name: "Konfiguracja analizy" }).click();
  await expect(page).toHaveURL(/\/analysis\/configuration$/);
  await expect(page.getByRole("heading", { name: "Konfiguracja analizy" })).toBeVisible();
});

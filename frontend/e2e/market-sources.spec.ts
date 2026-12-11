import { expect, test } from "@playwright/test";
import type { components } from "../src/generated/api";

test("reads configured providers through the real source settings screen", async ({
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
  const payload =
    (await response.json()) as components["schemas"]["SourceList"];
  expect(payload.sources.map(({ id }) => id)).toEqual([
    "ALPACA",
    "TWELVE_DATA",
  ]);
  for (const source of payload.sources) {
    const card = page.getByRole("article").filter({ hasText: source.name });
    await expect(card.getByText(source.name, { exact: true })).toBeVisible();
    if (source.configured) {
      await expect(
        card.getByText(source.status, { exact: true }),
      ).toBeVisible();
      await expect(
        card.getByText("Skonfigurowano", { exact: true }),
      ).toBeVisible();
    } else {
      await expect(
        card.getByText("Brak kluczy", { exact: true }),
      ).toBeVisible();
      await expect(
        card.getByText("Brak konfiguracji", { exact: true }),
      ).toBeVisible();
      await expect(
        card.getByRole("button", { name: "Testuj połączenie" }),
      ).toBeDisabled();
    }
    if (source.feed)
      await expect(
        card.getByText(`US / ${source.feed.toUpperCase()}`),
      ).toBeVisible();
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

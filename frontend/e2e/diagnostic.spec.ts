import { expect, test } from "@playwright/test";

const EXPECTED_CHECKSUM =
  "924d68c19e8c2fbfe8db72d7c7093db3c52ce0b136f76e71b3b563360d9326e5";

test("runs a SUCCESS diagnostic through the root proxy", async ({ page }) => {
  await page.goto("/system");
  await expect(
    page.getByRole("heading", { name: "System diagnostics" }),
  ).toBeVisible();

  const csrfResponse = page.waitForResponse(
    (response) =>
      response.url().endsWith("/api/v1/system/csrf") &&
      response.request().method() === "GET",
  );
  const createResponse = page.waitForResponse(
    (response) =>
      response.url().endsWith("/api/v1/system/diagnostics/jobs") &&
      response.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Run communication test" }).click();
  expect((await csrfResponse).status()).toBe(200);

  const created = await createResponse;
  expect(created.status()).toBe(202);
  const accepted = (await created.json()) as {
    job_id: string;
    status_url: string;
  };
  expect(accepted.status_url).toContain(accepted.job_id);

  await expect(page.locator(".job-summary code")).toHaveText(accepted.job_id);
  await expect(page.locator(".diagnostic-panel .status-chip")).toContainText(
    "COMPLETED",
    {
      timeout: 30_000,
    },
  );
  await expect(page.locator(".result-block code")).toHaveText(
    EXPECTED_CHECKSUM,
  );
});

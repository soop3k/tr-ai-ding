import { randomUUID } from "node:crypto";
import { expect, test, type Page } from "@playwright/test";
import type { components } from "../src/generated/marketApi";

type Job = components["schemas"]["Job"];
type Accepted = components["schemas"]["JobAccepted"];
type MarketImport = components["schemas"]["MarketImport"];
type Links = components["schemas"]["Links"];
type Feed = components["schemas"]["MarketFeed"];

// Opt-in for an isolated stack with a verified ALPACA MSFT/NASDAQ mapping,
// credentials passed to its worker, and the worker's configured feed.
const instrument = process.env.E2E_MARKET_INSTRUMENT_ID;
const feed = process.env.E2E_MARKET_FEED;

async function createImport(page: Page, route: Feed) {
  // Use Chromium's same-origin CSRF handling, as the real form does.
  await page.goto("/");
  const response = await page.evaluate(
    async ({ instrument_id, feed, key }) => {
      const csrf = await fetch("/api/v1/system/csrf");
      if (!csrf.ok) throw new Error(`CSRF request returned ${csrf.status}`);
      const { csrf_token } = (await csrf.json()) as { csrf_token: string };
      const response = await fetch("/api/v1/imports", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": csrf_token,
          "Idempotency-Key": key,
        },
        body: JSON.stringify({
          instrument_id,
          interval: "1D",
          from_date: "2025-01-06T00:00:00Z",
          to_date: "2025-01-09T00:00:00Z",
          feed,
          adjustment: "raw",
        }),
      });
      return {
        status: response.status,
        payload: (await response.json()) as Accepted,
      };
    },
    { instrument_id: instrument, feed: route, key: randomUUID() },
  );
  expect(response.status).toBe(202);
  return response.payload;
}

test("reports a missing import job from the real status API", async ({
  page,
}) => {
  const id = randomUUID();
  const status = page.waitForResponse((response) =>
    response.url().endsWith(`/api/v1/system/jobs/${id}`),
  );
  await page.goto(`/agents?job=${id}`);
  expect((await status).status()).toBe(404);
  await expect(page.getByRole("alert")).toContainText(
    "Nie można odnaleźć zadania lub wyniku importu",
  );
});

test.describe("live market import monitor", () => {
  test.skip(
    !instrument || (feed !== "iex" && feed !== "sip"),
    "Requires an isolated stack with a verified instrument and live Alpaca feed.",
  );

  test("recovers a failed status read and shows the persisted completed import", async ({
    page,
    request,
  }) => {
    const accepted = await createImport(page, feed === "sip" ? "sip" : "iex");
    // The list is the durable re-entry path, not only the POST response's URL.
    await page.goto("/agents");
    await page.getByRole("button", { name: "Wszystkie" }).click();
    const historyEntry = page.getByRole("link", { name: accepted.job_id });
    await expect(historyEntry).toBeVisible();
    await historyEntry.click();
    await expect(page).toHaveURL(
      new RegExp(`/agents\\?job=${accepted.job_id}$`),
    );
    // Delay and drop the first read without replacing any successful API data.
    let releaseRead!: () => void;
    const waitForRead = new Promise<void>((resolve) => {
      releaseRead = resolve;
    });
    await page.route(
      `**${accepted.status_url}`,
      async (route) => {
        await waitForRead;
        await route.abort();
      },
      { times: 1 },
    );
    try {
      await page.goto(`/agents?job=${accepted.job_id}`);
      await expect(page.getByText("Ładowanie statusu importu…")).toBeVisible();
    } finally {
      releaseRead();
    }
    await expect(page.getByRole("alert")).toContainText(
      "Nie można pobrać aktualnego statusu lub wyniku importu",
    );
    await expect(
      page.getByRole("heading", { name: "Wynik importu" }),
    ).toBeVisible();
    await expect(page.getByRole("alert")).toHaveCount(0);
    await expect(
      page.getByRole("progressbar", { name: "Postęp importu" }),
    ).toHaveAttribute("value", "100");

    const detail = await request.get(accepted.status_url);
    expect(detail.ok()).toBe(true);
    const job = (await detail.json()) as Job;
    expect(job.status).toBe("COMPLETED");
    expect(job.import_id).toBeTruthy();
    const persisted = await request.get(`/api/v1/imports/${job.import_id}`);
    expect(persisted.ok()).toBe(true);
    const result = (await persisted.json()) as MarketImport;
    expect(result.inserted_count + result.updated_count).toBeGreaterThan(0);
    for (const [label, expected] of [
      ["Nowe świece", result.inserted_count],
      ["Zmienione świece", result.updated_count],
      ["Brakujące świece", result.missing_count],
      ["Dostawca", "ALPACA"],
      ["Symbol dostawcy", "MSFT"],
      ["Feed", feed],
      ["Korekta", "raw"],
    ] as const) {
      await expect(
        page.getByText(label, { exact: true }).locator("+ dd"),
      ).toHaveText(String(expected));
    }

    const links = (await (
      await request.get("/api/v1/system/links")
    ).json()) as Links;
    expect(job.trace_id).toMatch(/^[a-f0-9]{32}$/);
    if (links.jaeger) {
      await expect(
        page.getByRole("link", { name: "Pokaż ślad" }),
      ).toHaveAttribute("href", `${links.jaeger}/trace/${job.trace_id}`);
    } else {
      await expect(
        page.getByText(job.trace_id!, { exact: true }),
      ).toBeVisible();
    }
  });

  test("shows a real worker failure and retries the same job in a new generation", async ({
    page,
  }) => {
    // Alpaca must reject the opposite feed rather than silently switching.
    const accepted = await createImport(page, feed === "sip" ? "iex" : "sip");
    await page.goto(`/agents?job=${accepted.job_id}`);
    const status = page.getByRole("region", { name: "Status zadania importu" });
    await expect(status.getByRole("status")).toHaveText(/FAILED$/);
    await expect(
      status.getByText("DATA_INCOMPATIBLE", { exact: true }),
    ).toBeVisible();
    await expect(
      page.getByRole("heading", { name: "Wynik importu" }),
    ).toHaveCount(0);

    const retried = page.waitForResponse(
      (response) =>
        response.url().endsWith(`${accepted.status_url}/retry`) &&
        response.request().method() === "POST",
    );
    await page.getByRole("button", { name: "Ponów import" }).click();
    const response = await retried;
    expect(response.status()).toBe(202);
    const replay = (await response.json()) as Accepted;
    expect(replay.job_id).toBe(accepted.job_id);
    expect(replay.generation).toBe(accepted.generation + 1);
    await expect(
      page.getByText("Generacja / próby", { exact: true }).locator("+ dd"),
    ).toHaveText(new RegExp(`^${replay.generation} / `));
    await expect(status.getByRole("status")).toHaveText(/FAILED$/);
  });
});

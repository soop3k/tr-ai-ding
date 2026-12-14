import "@testing-library/jest-dom/vitest";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AppShell } from "../../app/AppShell";

const instrumentId = "8d48fc80-729e-4e31-bdc4-e668295c3d6a";
const jobId = "68f965e3-71a8-459d-a5a2-f674e08d5428";
const reply = (value: unknown, status = 200) =>
  new Response(JSON.stringify(value), { status });
const primary = {
  id: "ALPACA",
  name: "Alpaca Markets",
  primary: true,
  configured: true,
  status: "UNKNOWN",
  feed: "iex",
  market: "US",
  intervals: ["1D", "1h"],
};

function openScreen(
  handle: (path: string, init?: RequestInit) => Promise<Response>,
  route = "/agents?new=import",
  sources: unknown[] = [primary],
) {
  window.history.replaceState({}, "", route);
  const fetchMock = vi.fn(async (path: string, init?: RequestInit) => {
    if (path === "/api/v1/system/health") return reply({ status: "UP" });
    if (path === "/api/v1/sources")
      return reply({ primary: "ALPACA", sources });
    if (path.startsWith("/api/v1/system/jobs?"))
      return reply({ count: 0, results: [], next: null, previous: null });
    return handle(path, init);
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<AppShell />);
  return fetchMock;
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.history.replaceState({}, "", "/system");
});

const result = {
  symbol: "SPY",
  exchange: "ARCX",
  currency: "USD",
  type: "US_EQUITY",
  provider: "ALPACA",
  name: "SPDR S&P 500",
  capability: "HISTORICAL_BARS",
};
const registration = {
  id: instrumentId,
  ticker: result.symbol,
  exchange: result.exchange,
  type: result.type,
  currency: result.currency,
  name: result.name,
  provider_mapping: {
    provider: result.provider,
    provider_symbol: result.symbol,
    venue: result.exchange,
  },
};
const unavailable = () => Promise.resolve(reply({}, 503));

async function searchAndSelect() {
  fireEvent.change(
    screen.getByLabelText("Symbol lub nazwa instrumentu do importu"),
    {
      target: { value: "spdr" },
    },
  );
  fireEvent.click(
    screen.getByRole("button", { name: "Szukaj instrumentu do importu" }),
  );
  const radio = await screen.findByRole("radio", {
    name: /SPY · ARCX · USD · ALPACA/,
  });
  const register = screen.getByRole("button", {
    name: "Zarejestruj instrument do importu",
  });
  expect(register).toBeDisabled();
  fireEvent.click(radio);
  expect(register).toBeEnabled();
  fireEvent.click(register);
  expect(await screen.findByText("Zarejestrowano SPY.")).toBeTruthy();
}

describe("MVP-1B market data navigation", () => {
  it("opens on the active job queue at the application root", async () => {
    const calls = openScreen(unavailable, "/");
    expect(
      await screen.findByRole("heading", { name: "Kolejka zadań" }),
    ).toBeTruthy();
    expect(
      calls.mock.calls.some(
        ([url]) =>
          url.includes("/api/v1/system/jobs?") && url.includes("active=true"),
      ),
    ).toBe(true);
    expect(
      screen.queryByRole("heading", { name: "Import historyczny" }),
    ).toBeNull();
  });

  it("shows the job queue first and links to the separate manual form", async () => {
    openScreen(unavailable, "/settings/sources");
    await screen.findByText("Alpaca Markets");
    expect(
      screen.queryByRole("button", {
        name: /search instruments|szukaj instrumentu/i,
      }),
    ).toBeNull();
    fireEvent.click(screen.getByRole("link", { name: "Monitoring zadań" }));
    expect(
      screen.getByRole("heading", { name: "Monitoring zadań" }),
    ).toBeTruthy();
    expect(screen.getByRole("link", { name: "Nowe zadanie" })).toHaveAttribute(
      "href",
      "/agents?new=import",
    );
    expect(
      screen.queryByRole("button", {
        name: "Szukaj instrumentu do importu",
      }),
    ).toBeNull();
  });

  it("selects exact identity and retries the actual import request without changing its idempotency key", async () => {
    let posts = 0;
    const calls = openScreen(async (url, init) => {
      if (url === "/api/v1/system/csrf")
        return reply({ csrf_token: "fixture" });
      if (url.startsWith("/api/v1/instruments/search?"))
        return reply({ results: [result, { ...result, exchange: "XNAS" }] });
      if (url === "/api/v1/instruments" && init?.method === "POST")
        return reply(registration);
      if (url === "/api/v1/imports") {
        if (posts++ === 0) throw new Error("offline");
        return reply({ job_id: jobId }, 202);
      }
      return reply({}, 404);
    });
    await searchAndSelect();
    const search = calls.mock.calls.find(([url]) =>
      url.startsWith("/api/v1/instruments/search?"),
    );
    expect(search?.[0]).toBe("/api/v1/instruments/search?q=spdr&limit=20");
    const registrationRequest = calls.mock.calls.find(
      ([url]) => url === "/api/v1/instruments",
    );
    expect(JSON.parse(String(registrationRequest?.[1]?.body))).toMatchObject({
      provider: "ALPACA",
      provider_symbol: "SPY",
      exchange: "ARCX",
      type: "US_EQUITY",
    });
    const create = screen.getByRole("button", { name: "Zleć import" });
    fireEvent.click(create);
    expect(
      await screen.findByText(/Nie udało się potwierdzić zlecenia/),
    ).toBeTruthy();
    expect(
      screen.queryByRole("link", { name: "Sprawdź postęp importu" }),
    ).toBeNull();
    fireEvent.click(create);
    expect(
      await screen.findByRole("link", { name: "Sprawdź postęp importu" }),
    ).toHaveAttribute("href", `/agents?job=${jobId}`);
    const submissions = calls.mock.calls.filter(
      ([url]) => url === "/api/v1/imports",
    );
    expect(submissions).toHaveLength(2);
    expect(submissions[1]).toEqual(submissions[0]);
    expect(JSON.parse(String(submissions[1][1]?.body))).toEqual({
      instrument_id: instrumentId,
      provider_venue: "ARCX",
      interval: "1D",
      feed: "iex",
      adjustment: "raw",
    });
  });
});

it.each([
  ["XNGS", true],
  ["XNYS", false],
] as const)(
  "uses the selected dates or an exact verified default for Twelve Data (selected %s)",
  async (exchange, allowed) => {
    const start = "2026-11-18T00:00:00Z";
    const end = "2026-12-01T00:00:00Z";
    const match = {
      ...result,
      symbol: "AAPL",
      provider: "TWELVE_DATA",
      exchange,
      type: "STOCK",
    };
    const calls = openScreen(
      async (url) => {
        if (url === "/api/v1/system/csrf")
          return reply({ csrf_token: "fixture" });
        if (url.startsWith("/api/v1/instruments/search?"))
          return reply({ results: [match] });
        if (url === "/api/v1/instruments")
          return reply({
            ...registration,
            exchange: exchange === "XNGS" ? "XNAS" : exchange,
            ticker: match.symbol,
            type: match.type,
            provider_mapping: {
              provider: match.provider,
              provider_symbol: match.symbol,
              venue: exchange,
            },
          });
        if (url === "/api/v1/imports") return reply({ job_id: jobId }, 202);
        return reply({}, 404);
      },
      "/agents?new=import",
      [
        primary,
        {
          id: "TWELVE_DATA",
          name: "Twelve Data",
          configured: true,
          status: "UP",
          stale: false,
          feed: "twelve_data",
          intervals: ["1D"],
          provider_symbol: "AAPL",
          provider_venue: "XNGS",
          coverage_start: start,
          coverage_end: end,
        },
      ],
    );

    fireEvent.change(await screen.findByLabelText("Źródło wyszukiwania"), {
      target: { value: "TWELVE_DATA" },
    });
    fireEvent.change(
      screen.getByLabelText("Symbol lub nazwa instrumentu do importu"),
      { target: { value: "AAPL" } },
    );
    fireEvent.click(
      screen.getByRole("button", { name: "Szukaj instrumentu do importu" }),
    );
    fireEvent.click(
      await screen.findByRole("radio", {
        name: new RegExp(`AAPL · ${exchange} · USD`),
      }),
    );
    fireEvent.click(
      screen.getByRole("button", { name: "Zarejestruj instrument do importu" }),
    );
    await screen.findByText("Zarejestrowano AAPL.");
    const submit = screen.getByRole("button", { name: "Zleć import" });
    if (!allowed) {
      expect(submit).toBeDisabled();
      expect(calls.mock.calls.some(([url]) => url === "/api/v1/imports")).toBe(
        false,
      );
      const form = within(
        screen.getByRole("region", { name: "Import historyczny" }),
      );
      fireEvent.change(form.getByLabelText("Od (UTC)"), {
        target: { value: "2026-11-18" },
      });
      expect(submit).toBeDisabled();
      fireEvent.change(form.getByLabelText("Do (UTC, włącznie)"), {
        target: { value: "2026-11-30" },
      });
    } else {
      expect(screen.getByText(/Zweryfikowany zakres Twelve Data/)).toBeTruthy();
    }
    expect(submit).toBeEnabled();
    fireEvent.click(submit);
    await screen.findByRole("link", { name: "Sprawdź postęp importu" });
    const creation = calls.mock.calls.find(
      ([url]) => url === "/api/v1/imports",
    );
    expect(JSON.parse(String(creation?.[1]?.body))).toEqual({
      instrument_id: instrumentId,
      provider_venue: exchange,
      interval: "1D",
      feed: "twelve_data",
      adjustment: "raw",
      from_date: allowed ? start : new Date(start).toISOString(),
      to_date: allowed ? end : new Date(end).toISOString(),
    });
  },
);

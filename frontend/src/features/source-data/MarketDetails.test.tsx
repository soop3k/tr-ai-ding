import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { MarketDetails } from "./MarketDetails";

const identity = {
  source: "TWELVE_DATA",
  provider_symbol: "E2E",
  provider_venue: "XNAS",
  feed: "twelve_data",
  currency: "USD",
  as_of: null,
  freshness: "UNKNOWN",
};
const quote = {
  ...identity,
  price: "199.125",
  bid: null,
  ask: null,
  delayed: null,
  price_basis: "PROVIDER_QUOTE",
  field_availability: { price: "AVAILABLE", bid: "MISSING", ask: "MISSING" },
};
const response = (value: unknown, status = 200) =>
  new Response(JSON.stringify(value), { status });

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("shows routed quote provenance and marks absent fundamentals and timestamps honestly", async () => {
  const calls = vi.fn(async (url: string) => {
    if (url.endsWith("/quote")) return response(quote);
    if (url.endsWith("/fundamentals"))
      return response({
        ...identity,
        values: {
          market_cap: "3000000000",
          sector: null,
          industry: "Software",
        },
        units: { market_cap: "USD" },
        field_availability: {
          market_cap: "AVAILABLE",
          sector: "MISSING",
          industry: "AVAILABLE",
        },
      });
    return response({}, 404);
  });
  vi.stubGlobal("fetch", calls);
  render(<MarketDetails instrumentId="fixture" />);
  fireEvent.click(screen.getByRole("button", { name: "Pobierz dane rynkowe" }));
  expect(screen.getByText("Ładowanie danych rynkowych…")).toBeTruthy();
  expect(await screen.findByText("199.125 USD")).toBeTruthy();
  expect(screen.getAllByText("E2E / XNAS")).toHaveLength(2);
  expect(screen.getAllByText("TWELVE_DATA", { exact: true })).toHaveLength(4);
  expect(screen.getAllByText("Nieznana")).toHaveLength(2);
  expect(
    screen.getByText("Kapitalizacja").nextElementSibling,
  ).toHaveTextContent("3000000000 USD");
  expect(screen.getByText("Sektor").nextElementSibling).toHaveTextContent(
    "Brak danych",
  );
  expect(screen.getByText("Branża").nextElementSibling).toHaveTextContent(
    "Software",
  );
  expect(calls.mock.calls.map(([url]) => url)).toEqual([
    "/api/v1/instruments/fixture/quote",
    "/api/v1/instruments/fixture/fundamentals",
  ]);
});

it("keeps the successful quote when fundamentals are unsupported", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) =>
      url.endsWith("/quote") ? response(quote) : response({}, 422),
    ),
  );
  render(<MarketDetails instrumentId="fixture" />);
  fireEvent.click(screen.getByRole("button", { name: "Pobierz dane rynkowe" }));
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "Dostawca nie obsługuje tego odczytu.",
  );
  expect(screen.getByText("199.125 USD")).toBeTruthy();
  expect(
    screen.getByText("Kapitalizacja").nextElementSibling,
  ).toHaveTextContent("Brak danych");
});

it("aborts pending reads when changing instrument", async () => {
  const signals: AbortSignal[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn((_url: string, init: RequestInit) => {
      if (init.signal) signals.push(init.signal);
      return new Promise<Response>(() => undefined);
    }),
  );
  const { rerender } = render(
    <MarketDetails key="first" instrumentId="first" />,
  );
  fireEvent.click(screen.getByRole("button", { name: "Pobierz dane rynkowe" }));
  expect(signals).toHaveLength(2);
  rerender(<MarketDetails key="second" instrumentId="second" />);
  expect(signals.every((signal) => signal.aborted)).toBe(true);
  expect(
    screen.getByRole("button", { name: "Pobierz dane rynkowe" }),
  ).toBeEnabled();
});

it("does not inherit a valuation timestamp for another field and labels unsupported fields", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) =>
      url.endsWith("/quote")
        ? response(quote)
        : response({
            ...identity,
            as_of: "2026-12-01T10:00:00Z",
            values: { market_cap: null, sector: "Technology", industry: null },
            field_availability: {
              market_cap: "UNSUPPORTED",
              sector: "AVAILABLE",
              industry: "MISSING",
            },
            units: {},
            field_provenance: {
              sector: {
                source: "TWELVE_DATA",
                endpoint: "PROFILE",
                as_of: null,
              },
            },
          }),
    ),
  );
  render(<MarketDetails instrumentId="fixture" />);
  fireEvent.click(screen.getByRole("button", { name: "Pobierz dane rynkowe" }));
  expect(await screen.findByText(/TWELVE_DATA · PROFILE/)).toHaveTextContent(
    "czas nieznany",
  );
  expect(
    screen.getByText("Kapitalizacja").nextElementSibling,
  ).toHaveTextContent("Pole nieobsługiwane");
  expect(screen.getByText("Branża").nextElementSibling).toHaveTextContent(
    "Brak danych",
  );
});

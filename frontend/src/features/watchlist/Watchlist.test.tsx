import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Watchlist } from "./Watchlist";

const instrument = {
  id: "instrument-1",
  ticker: "AAPL",
  name: "Apple Inc.",
  exchange: "XNAS",
  currency: "USD",
  type: "STOCK",
};
const entry = {
  id: "entry-1",
  instrument,
  monitor_mode: "FULL",
  price: null,
  change_percent: null,
  price_interval: null,
  price_at: null,
  stale: null,
  last_analysis: null,
};

describe("Watchlist", () => {
  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
  });
  it("loads an empty state and does not search providers automatically", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(
        new Response(
          JSON.stringify({ results: [], has_more: false, next_offset: null }),
          { status: 200 },
        ),
      );
    vi.stubGlobal("fetch", fetchMock);
    render(<Watchlist />);
    expect(
      await screen.findByText("Brak obserwowanych instrumentów"),
    ).toBeTruthy();
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/watchlist?limit=25&offset=0",
      { credentials: "same-origin" },
    );
    expect(fetchMock).not.toHaveBeenCalledWith(
      expect.stringContaining("/search"),
    );
  });

  it("adds a local catalog match and renders the persisted entry", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({ results: [], has_more: false, next_offset: null }),
          { status: 200 },
        ),
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ results: [instrument] }), {
          status: 200,
        }),
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ csrf_token: "test-token" }), {
          status: 200,
        }),
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify(entry), { status: 201 }),
      )
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            results: [entry],
            has_more: false,
            next_offset: null,
          }),
          { status: 200 },
        ),
      );
    vi.stubGlobal("fetch", fetchMock);
    render(<Watchlist />);
    fireEvent.change(screen.getByLabelText("Szukaj lokalnie"), {
      target: { value: "AAPL" },
    });
    await waitFor(() => expect(screen.getByRole("option")).toBeTruthy());
    fireEvent.click(screen.getByRole("option"));
    expect(await screen.findByText("AAPL")).toBeTruthy();
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/watchlist",
      expect.objectContaining({
        headers: expect.objectContaining({ "X-CSRFToken": "test-token" }),
      }),
    );
  });

  it("keeps provider search explicit and registers the selected instrument", async () => {
    const registered = {
      ...instrument,
      type: "STOCK",
      provider_mapping: {
        provider: "ALPACA",
        provider_symbol: "AAPL",
        venue: "XNAS",
      },
    };
    const providerMatch = {
      symbol: "AAPL",
      name: "Apple Inc.",
      exchange: "XNAS",
      currency: "USD",
      type: "STOCK",
      provider: "ALPACA",
    };
    let added = false;
    const fetchMock = vi.fn((url: string, init?: RequestInit) => {
      if (url.startsWith("/api/v1/watchlist") && !init?.method)
        return Promise.resolve(
          new Response(
            JSON.stringify({
              results: added ? [entry] : [],
              has_more: false,
              next_offset: null,
            }),
            { status: 200 },
          ),
        );
      if (url.startsWith("/api/v1/instruments?q="))
        return Promise.resolve(
          new Response(JSON.stringify({ results: [] }), { status: 200 }),
        );
      if (url.startsWith("/api/v1/instruments/search?"))
        return Promise.resolve(
          new Response(JSON.stringify({ results: [providerMatch] }), {
            status: 200,
          }),
        );
      if (url === "/api/v1/system/csrf")
        return Promise.resolve(
          new Response(JSON.stringify({ csrf_token: "test-token" }), {
            status: 200,
          }),
        );
      if (url === "/api/v1/instruments" && init?.method === "POST")
        return Promise.resolve(
          new Response(
            JSON.stringify({
              ...registered,
              id: "8d48fc80-729e-4e31-bdc4-e668295c3d6a",
            }),
            { status: 201 },
          ),
        );
      if (url.startsWith("/api/v1/watchlist") && init?.method === "POST") {
        added = true;
        return Promise.resolve(
          new Response(JSON.stringify(entry), { status: 201 }),
        );
      }
      return Promise.resolve(new Response("{}", { status: 404 }));
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<Watchlist />);
    fireEvent.change(screen.getByLabelText("Szukaj lokalnie"), {
      target: { value: "AAPL" },
    });
    await waitFor(() =>
      expect(
        screen.getByRole("button", { name: "Szukaj u dostawcy" }),
      ).toBeTruthy(),
    );
    fireEvent.click(screen.getByRole("button", { name: "Szukaj u dostawcy" }));
    fireEvent.click(screen.getByRole("button", { name: "Szukaj instrumentu" }));
    expect(await screen.findByRole("radio")).toBeTruthy();
    fireEvent.click(screen.getByRole("radio"));
    fireEvent.click(screen.getByRole("button", { name: "Dodaj instrument" }));
    expect(await screen.findByText("AAPL")).toBeTruthy();
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/instruments/search?q=AAPL&limit=20&provider=ALPACA",
      expect.anything(),
    );
  });
});

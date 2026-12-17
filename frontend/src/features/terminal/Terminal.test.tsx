import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Terminal } from "./Terminal";

const candles = [
  {
    id: 1,
    open_time: "2026-01-01T00:00:00Z",
    open: "10",
    high: "12",
    low: "9",
    close: "11",
    volume: "100",
  },
];
const page = {
  candles,
  next_cursor: null,
  has_more: false,
  provenance: {
    provider: "ALPACA",
    feed: "iex",
    adjustment: "raw",
    currency: "USD",
    stale: false,
  },
};

describe("Terminal", () => {
  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
  });

  it("loads both persisted series and keeps provider work out of reads", async () => {
    const fetchMock = vi.fn((url: string) => {
      if (url.startsWith("/api/v1/analysis/runs"))
        return Promise.resolve(
          new Response(JSON.stringify({ results: [] }), { status: 200 }),
        );
      return Promise.resolve(
        new Response(JSON.stringify(page), { status: 200 }),
      );
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<Terminal instrumentId="instrument-1" />);
    expect(await screen.findAllByLabelText("Wykres świec OHLCV")).toHaveLength(
      2,
    );
    expect(fetchMock).not.toHaveBeenCalledWith(
      expect.stringContaining("/search"),
    );
  });

  it("refreshes both series explicitly", async () => {
    const fetchMock = vi.fn((url: string) =>
      Promise.resolve(
        new Response(
          JSON.stringify(
            url.startsWith("/api/v1/analysis/runs") ? { results: [] } : page,
          ),
          { status: 200 },
        ),
      ),
    );
    vi.stubGlobal("fetch", fetchMock);
    render(<Terminal instrumentId="instrument-1" />);
    await screen.findAllByLabelText("Wykres świec OHLCV");
    const before = fetchMock.mock.calls.length;
    fireEvent.click(screen.getByRole("button", { name: "Odśwież dane" }));
    await waitFor(() =>
      expect(fetchMock.mock.calls.length).toBeGreaterThan(before),
    );
  });

  it("does not offer another candle page", async () => {
    const fetchMock = vi.fn((url: string) =>
      Promise.resolve(
        new Response(
          JSON.stringify(
            url.startsWith("/api/v1/analysis/runs")
              ? { results: [] }
              : { ...page, has_more: true, next_cursor: "older" },
          ),
          { status: 200 },
        ),
      ),
    );
    vi.stubGlobal("fetch", fetchMock);
    render(<Terminal instrumentId="instrument-1" />);
    await screen.findAllByLabelText("Wykres świec OHLCV");
    expect(
      screen.queryByRole("button", { name: "Wczytaj kolejną stronę" }),
    ).toBeNull();
    expect(fetchMock).not.toHaveBeenCalledWith(
      expect.stringContaining("cursor=older"),
    );
  });

  it("shows time axes and applies one range control to both charts", async () => {
    const fetchMock = vi.fn((url: string) => {
      if (url.startsWith("/api/v1/analysis/runs"))
        return Promise.resolve(
          new Response(JSON.stringify({ results: [] }), { status: 200 }),
        );
      return Promise.resolve(
        new Response(
          JSON.stringify({
            ...page,
            candles: [
              ...page.candles,
              {
                ...page.candles[0],
                id: 2,
                open_time: "2026-01-03T00:00:00Z",
              },
            ],
          }),
          { status: 200 },
        ),
      );
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<Terminal instrumentId="instrument-1" />);
    expect(await screen.findAllByLabelText("Zakres czasu")).toHaveLength(2);
    const startSlider = screen.getByRole("slider", {
      name: "Początek zakresu wykresów",
    });
    fireEvent.change(startSlider, { target: { value: "25" } });
    expect((startSlider as HTMLInputElement).value).toBe("0");
    expect(
      screen.getByRole("group", { name: "Wspólny zakres wykresów" }),
    ).toBeTruthy();
  });

  it("does not combine a current confirmation series with a historical snapshot", async () => {
    const fetchMock = vi.fn((url: string) => {
      if (url.startsWith("/api/v1/analysis/runs?"))
        return Promise.resolve(
          new Response(
            JSON.stringify({
              results: [
                {
                  id: "run-1",
                  interval: "5m",
                  status: "COMPLETED",
                  created_at: "2026-01-01T00:00:00Z",
                  snapshot_url: "/api/v1/analysis/runs/run-1/snapshot",
                },
              ],
            }),
            { status: 200 },
          ),
        );
      if (url.startsWith("/api/v1/analysis/runs/run-1/snapshot"))
        return Promise.resolve(
          new Response(
            JSON.stringify({
              id: "snapshot-1",
              interval: "5m",
              content_hash: "a".repeat(64),
              candles: [],
              total: 0,
            }),
            { status: 200 },
          ),
        );
      return Promise.resolve(
        new Response(JSON.stringify(page), { status: 200 }),
      );
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<Terminal instrumentId="instrument-1" />);
    fireEvent.click(
      await screen.findByRole("button", { name: "Otwórz snapshot" }),
    );
    expect(
      await screen.findByText(
        "Seria potwierdzająca: niedostępna w tym snapshotcie.",
      ),
    ).toBeTruthy();
  });
});

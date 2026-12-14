import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { TechnicalRunPanel } from "./TechnicalRunPanel";

vi.mock("../sources/InstrumentPicker", () => ({
  InstrumentPicker: ({ onRegister }: { onRegister: (id: string) => void }) => (
    <button
      type="button"
      onClick={() => onRegister("00000000-0000-4000-8000-000000000001")}
    >
      Wybierz MSFT
    </button>
  ),
}));

const instrumentId = "00000000-0000-4000-8000-000000000001";
const jobId = "00000000-0000-4000-8000-000000000002";
const runId = "00000000-0000-4000-8000-000000000003";
function response(value: unknown, status = 200) {
  return new Response(JSON.stringify(value), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}
const config = {
  config_version: "1",
  max_input_candles: 2375,
  defaults: { interval: "1D", history_days: 90 },
  indicators: {
    sma: {
      algorithm_version: "sma-1",
      defaults: { period: 20 },
      parameters: { period: { minimum: 2, maximum: 200 } },
      unit: "price",
    },
  },
};

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("submits bounded technical configuration and renders asynchronous insufficient-data result with snapshot evidence", async () => {
  const fetchMock = vi.fn(
    async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/analysis/configuration")) return response(config);
      if (url.endsWith("/system/csrf")) return response({ csrf_token: "csrf" });
      if (url.endsWith("/analysis/technical-runs")) {
        const body = JSON.parse(String(init?.body));
        expect(body).toMatchObject({
          instrument_id: instrumentId,
          interval: "1D",
          history_days: 90,
          indicators: { sma: { period: 20 } },
        });
        return response(
          {
            job_id: jobId,
            generation: 1,
            status: "PENDING",
            status_url: `/api/v1/system/jobs/${jobId}`,
          },
          202,
        );
      }
      if (url.endsWith(`/system/jobs/${jobId}`))
        return response({
          id: jobId,
          job_type: "TECHNICAL_ANALYSIS",
          status: "COMPLETED",
          progress: 100,
          current_step: null,
          error_code: null,
          error_message: null,
          result: { analysis_run_id: runId },
        });
      if (url.endsWith(`/analysis/runs/${runId}`))
        return response({
          id: runId,
          job_id: jobId,
          status: "INSUFFICIENT_DATA",
          snapshot_id: "00000000-0000-4000-8000-000000000004",
          effective_config: {
            interval: "1D",
            indicators: { sma: { period: 20 } },
          },
          created_at: "2026-12-10T00:00:00Z",
          finished_at: "2026-12-10T00:01:00Z",
          results: [
            {
              indicator: "sma",
              algorithm_version: "sma-1",
              parameters: { period: 20 },
              status: "insufficient_data",
              unit: "price",
              values: [],
              evidence_refs: [
                {
                  snapshot_id: "00000000-0000-4000-8000-000000000004",
                  content_hash: "abc",
                },
              ],
            },
          ],
        });
      if (url.includes(`/analysis/runs/${runId}/snapshot`))
        return response({
          id: "00000000-0000-4000-8000-000000000004",
          content_hash: "abc",
          instrument_id: instrumentId,
          interval: "1D",
          candles: [],
          offset: 0,
          limit: 1,
          total: 0,
          provenance: { closed_only: true },
          indicators: { sma: { period: 20 } },
          algorithm_versions: { sma: "sma-1" },
          config_version: "1",
        });
      throw new Error(`Unexpected request: ${url}`);
    },
  );
  vi.stubGlobal("fetch", fetchMock);
  render(<TechnicalRunPanel />);
  await screen.findByText(/SMA/);
  fireEvent.click(screen.getByRole("button", { name: "Wybierz MSFT" }));
  fireEvent.click(screen.getByRole("button", { name: "Uruchom analizę" }));
  expect(
    await screen.findByText(/Za mało danych dla co najmniej jednego wskaźnika/),
  ).toBeTruthy();
  fireEvent.click(screen.getByRole("tab", { name: "Dane źródłowe" }));
  expect(
    screen
      .getByRole("link", { name: /Otwórz dane wejściowe/ })
      .getAttribute("href"),
  ).toBe(`/api/v1/analysis/runs/${runId}/snapshot`);
  fireEvent.click(screen.getByRole("tab", { name: "Podsumowanie" }));
  expect(screen.queryByRole("region", { name: "Trend" })).toBeNull();
  expect(fetchMock).toHaveBeenCalled();
});

it("shows a recoverable configuration error and retries the actual endpoint", async () => {
  const fetchMock = vi
    .fn()
    .mockResolvedValueOnce(response({}, 503))
    .mockResolvedValueOnce(response(config));
  vi.stubGlobal("fetch", fetchMock);
  render(<TechnicalRunPanel />);
  expect(await screen.findByRole("alert")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Ponów odczyt" }));
  await waitFor(() =>
    expect(
      screen.getByRole("button", { name: "Uruchom analizę" }),
    ).toBeTruthy(),
  );
  expect(fetchMock).toHaveBeenCalledTimes(2);
});

it("shows the data acquisition phase before the indicator calculation", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/analysis/configuration")) return response(config);
      if (url.endsWith("/system/csrf")) return response({ csrf_token: "csrf" });
      if (url.endsWith("/analysis/technical-runs"))
        return response({ job_id: jobId }, 202);
      if (url.endsWith(`/system/jobs/${jobId}`))
        return response({
          id: jobId,
          status: "RUNNING",
          current_step: "technical_data_acquisition",
          result: null,
        });
      throw new Error(`Unexpected request: ${url}`);
    }),
  );
  render(<TechnicalRunPanel />);
  await screen.findByText(/Limit analizy/);
  fireEvent.click(screen.getByRole("button", { name: "Wybierz MSFT" }));
  fireEvent.click(screen.getByRole("button", { name: "Uruchom analizę" }));
  expect(
    await screen.findByText(/Sprawdzanie i pobieranie świec/),
  ).toBeTruthy();
});

it("discloses the configured candle limit before submission and explains an oversized result in Polish", async () => {
  const submitted = vi.fn();
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/analysis/configuration")) return response(config);
      if (url.endsWith("/system/csrf")) return response({ csrf_token: "csrf" });
      if (url.endsWith("/analysis/technical-runs")) {
        submitted();
        return response({ job_id: jobId }, 202);
      }
      if (url.endsWith(`/system/jobs/${jobId}`))
        return response({
          id: jobId,
          status: "FAILED",
          error_code: "TECHNICAL_INPUT_LIMIT_EXCEEDED",
          error_message: "Select a shorter range",
          result: null,
        });
      throw new Error(`Unexpected request: ${url}`);
    }),
  );

  render(<TechnicalRunPanel />);
  expect(
    await screen.findByText(/Limit analizy: 2375 zamkniętych świec/),
  ).toBeTruthy();
  expect(submitted).not.toHaveBeenCalled();

  fireEvent.click(screen.getByRole("button", { name: "Wybierz MSFT" }));
  fireEvent.click(screen.getByRole("button", { name: "Uruchom analizę" }));
  expect(
    await screen.findByText(
      "Przekroczono limit zamkniętych świec. Wybierz krótszy zakres danych.",
    ),
  ).toBeTruthy();
  expect(screen.queryByText("Select a shorter range")).toBeNull();
  expect(submitted).toHaveBeenCalledTimes(1);
});

it("summarizes the latest values, preserves pivot timestamps, and expands history on demand", async () => {
  const supportPivot = "2026-12-01T00:00:00Z";
  const resistancePivot = "2026-12-05T00:00:00Z";
  const resultTime = "2026-12-10T00:00:00Z";
  const result = {
    id: runId,
    job_id: jobId,
    status: "COMPLETED",
    snapshot_id: "00000000-0000-4000-8000-000000000004",
    effective_config: {},
    results: [
      ...(
        [
          ["sma_50", 3],
          ["ema_50", 50],
        ] as const
      ).map(([indicator, period]) => ({
        indicator,
        algorithm_version: "1.0.0",
        parameters: { period },
        status: "available",
        unit: "price",
        values: [
          { timestamp: "2026-12-09T00:00:00Z", value: "99", components: {} },
          {
            timestamp: resultTime,
            value: indicator === "sma_50" ? "100.1234567890123456789" : "100",
            components: {},
          },
        ],
        values_truncated: false,
        evidence_refs: [],
      })),
      {
        indicator: "macd",
        algorithm_version: "1.0.0",
        parameters: { fast_period: 12, slow_period: 26, signal_period: 9 },
        status: "available",
        unit: "price",
        values: [
          {
            timestamp: resultTime,
            value: "2.5",
            components: {
              macd: "2.5",
              signal: "2",
              histogram: "0.00000042345654321",
            },
          },
        ],
        values_truncated: false,
        evidence_refs: [],
      },
      ...[
        ["rsi", "54.19875", 14],
        ["atr", "4.12599", 14],
        ["volume_mean", "1000.00001", 20],
        ["relative_volume", "1.25", 20],
      ].map(([indicator, value, period]) => ({
        indicator,
        algorithm_version: "1.0.0",
        status: "available",
        parameters: { period },
        unit: "price",
        values: [{ timestamp: resultTime, value, components: {} }],
        values_truncated: false,
        evidence_refs: [],
      })),
      {
        indicator: "sma",
        algorithm_version: "1.0.0",
        status: "insufficient_data",
        parameters: { period: 20 },
        unit: "price",
        values: [],
        values_truncated: false,
        evidence_refs: [],
      },
      {
        indicator: "support_resistance",
        algorithm_version: "1.0.0",
        parameters: { lookback: 50 },
        status: "available",
        unit: "price",
        values: [
          {
            timestamp: resultTime,
            value: null,
            components: {
              support: "95.25",
              support_timestamp: supportPivot,
              resistance: "105.75",
              resistance_timestamp: resistancePivot,
            },
          },
        ],
        values_truncated: false,
        evidence_refs: [],
      },
    ],
  };
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/analysis/configuration")) return response(config);
      if (url.endsWith("/system/csrf")) return response({ csrf_token: "csrf" });
      if (url.endsWith("/analysis/technical-runs"))
        return response({ job_id: jobId }, 202);
      if (url.endsWith(`/system/jobs/${jobId}`))
        return response({
          id: jobId,
          status: "COMPLETED",
          result: { analysis_run_id: runId },
        });
      if (url.endsWith(`/analysis/runs/${runId}`)) return response(result);
      if (url.includes(`/analysis/runs/${runId}/snapshot`))
        return response({
          id: result.snapshot_id,
          offset: 0,
          content_hash: "abc",
          total: 1,
          candles: [{ close: "101" }],
        });
      throw new Error(`Unexpected request: ${url}`);
    }),
  );

  render(<TechnicalRunPanel />);
  await screen.findByText(/Limit analizy/);
  fireEvent.click(screen.getByRole("button", { name: "Wybierz MSFT" }));
  fireEvent.click(screen.getByRole("button", { name: "Uruchom analizę" }));

  const trend = within(await screen.findByRole("region", { name: "Trend" }));
  expect(trend.getByText("SMA3", { exact: true })).toBeTruthy();
  expect(trend.getByText("EMA50", { exact: true })).toBeTruthy();
  expect(trend.queryByText("SMA50", { exact: true })).toBeNull();
  expect(trend.getByText("100,12", { exact: true })).toBeTruthy();
  expect(trend.getByText("100,00", { exact: true })).toBeTruthy();
  expect(screen.queryByText("SMA20", { exact: true })).toBeNull();
  expect(screen.queryByText(jobId, { exact: true })).toBeNull();
  expect(trend.queryByText("99", { exact: true })).toBeNull();

  const momentum = within(screen.getByRole("region", { name: "Momentum" }));
  expect(momentum.getByText("Linia sygnału")).toBeTruthy();
  expect(momentum.getByText("2,00", { exact: true })).toBeTruthy();
  expect(momentum.getByText("Histogram")).toBeTruthy();
  expect(momentum.getByText("0,00000042", { exact: true })).toBeTruthy();
  expect(momentum.getByRole("meter", { name: "RSI14" })).toBeTruthy();
  expect(screen.getByText("ATR14", { exact: true })).toBeTruthy();
  expect(
    screen.getByRole("figure", { name: "RVOL 1,25 razy średni wolumen" }),
  ).toBeTruthy();

  const levels = await screen.findByRole("region", { name: "Wsparcie i opór" });
  expect(within(levels).getByText("95,25", { exact: true })).toBeTruthy();
  expect(levels.querySelector(`time[datetime="${supportPivot}"]`)).toBeTruthy();
  expect(within(levels).getByText("105,75", { exact: true })).toBeTruthy();
  expect(
    levels.querySelector(`time[datetime="${resistancePivot}"]`),
  ).toBeTruthy();

  fireEvent.click(screen.getByRole("tab", { name: "Wskaźniki" }));
  fireEvent.click(screen.getByRole("button", { name: "SMA3" }));
  const history = within(
    await screen.findByRole("table", { name: "Wartości SMA3" }),
  );
  expect(history.getByText("99", { exact: true })).toBeTruthy();
  expect(
    history.getByText("100,1234567890123456789", { exact: true }),
  ).toBeTruthy();
  expect(screen.queryByText("SMA20", { exact: true })).toBeNull();
  fireEvent.click(screen.getByRole("tab", { name: "Wykonanie" }));
  expect(screen.getByText(jobId, { exact: true })).toBeTruthy();
});

it("offers both API-configured SMA and EMA defaults as distinct selected series", async () => {
  const submitted = vi.fn();
  const average = (period: number) => ({
    algorithm_version: "1.0.0",
    defaults: { period },
    parameters: { period: { minimum: 2, maximum: 500 } },
    unit: "price",
  });
  const configWithAverages = {
    ...config,
    indicators: {
      sma: average(20),
      sma_50: average(50),
      ema: average(20),
      ema_50: average(50),
    },
  };
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/analysis/configuration"))
        return response(configWithAverages);
      if (url.endsWith("/system/csrf")) return response({ csrf_token: "csrf" });
      if (url.endsWith("/analysis/technical-runs")) {
        submitted(JSON.parse(String(init?.body)));
        return response({ job_id: jobId }, 202);
      }
      if (url.endsWith(`/system/jobs/${jobId}`))
        return response({ id: jobId, status: "COMPLETED", result: null });
      throw new Error(`Unexpected request: ${url}`);
    }),
  );

  render(<TechnicalRunPanel />);
  const indicators = within(
    screen.getByRole("group", { name: "Wskaźniki i parametry" }),
  );
  for (const label of [/^SMA\b/, /^SMA50\b/, /^EMA\b/, /^EMA50\b/]) {
    expect(
      await indicators.findByRole("checkbox", { name: label }),
    ).toHaveProperty("checked", true);
  }
  expect(
    indicators.getAllByText("Średnia cen zamknięcia z wybranego okresu."),
  ).toHaveLength(2);
  expect(
    indicators
      .getAllByRole("spinbutton", { name: "Okres (świece)" })
      .map((field) => field.getAttribute("value")),
  ).toEqual(["20", "50", "20", "50"]);

  fireEvent.click(screen.getByRole("button", { name: "Wybierz MSFT" }));
  fireEvent.click(screen.getByRole("button", { name: "Uruchom analizę" }));
  await waitFor(() => {
    expect(submitted).toHaveBeenCalledWith(
      expect.objectContaining({
        indicators: {
          sma: { period: 20 },
          sma_50: { period: 50 },
          ema: { period: 20 },
          ema_50: { period: 50 },
        },
      }),
    );
  });
});

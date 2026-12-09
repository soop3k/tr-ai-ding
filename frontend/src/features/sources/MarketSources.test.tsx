import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AppShell } from "../../app/AppShell";

const source = {
  id: "ALPACA",
  name: "Alpaca Markets",
  role: "primary",
  status: "NOT_CONFIGURED",
  configured: false,
  primary: true,
};
const reply = (value: unknown, status = 200) =>
  new Response(JSON.stringify(value), { status });
const list = (value = source) => ({ primary: "ALPACA", sources: [value] });
const API = "/api/v1/sources";

function openSources(
  handle: (path: string, init?: RequestInit) => Promise<Response>,
) {
  window.history.replaceState({}, "", "/settings/sources");
  const fetchMock = vi.fn(async (path: string, init?: RequestInit) =>
    path === "/api/v1/system/health"
      ? reply({ status: "UP" })
      : handle(path, init),
  );
  vi.stubGlobal("fetch", fetchMock);
  render(<AppShell />);
  return fetchMock;
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.history.replaceState({}, "", "/system");
});

describe("Źródła danych", () => {
  it("reports missing credentials without starting a source test or import", async () => {
    const fetchMock = openSources(async () => reply(list()));
    expect(await screen.findByText("Brak konfiguracji")).toBeTruthy();
    expect(
      (
        screen.getByRole("button", {
          name: "Testuj połączenie",
        }) as HTMLButtonElement
      ).disabled,
    ).toBe(true);
    expect(
      fetchMock.mock.calls.every(([, options]) => options?.method !== "POST"),
    ).toBe(true);
  });

  it("waits for the accepted source test and refreshes the real probe status", async () => {
    const configured = { ...source, configured: true, status: "UNKNOWN" };
    const job = "68f965e3-71a8-459d-a5a2-f674e08d5428";
    let finish!: (response: Response) => void;
    let completed = false;
    const calls = openSources(async (path) => {
      if (path === "/api/v1/system/csrf") return reply({ csrf_token: "token" });
      if (path === `${API}/ALPACA/test`) return reply({ job_id: job }, 202);
      if (path === `/api/v1/system/jobs/${job}`)
        return new Promise((resolve) => {
          finish = (response) => {
            completed = true;
            resolve(response);
          };
        });
      return reply(
        list(completed ? { ...configured, status: "UP" } : configured),
      );
    });
    await screen.findByText("Skonfigurowano");
    fireEvent.click(screen.getByRole("button", { name: "Testuj połączenie" }));
    expect(
      (
        await screen.findByRole("link", { name: "Sprawdź postęp testu" })
      ).getAttribute("href"),
    ).toBe(`/agents?job=${job}`);
    expect(screen.queryByText("Dostępne")).toBeNull();
    finish(reply({ status: "COMPLETED" }));
    expect(await screen.findByText("Dostępne")).toBeTruthy();
    expect(calls).toHaveBeenCalledWith(
      `${API}/ALPACA/test`,
      expect.objectContaining({
        method: "POST",
        headers: expect.objectContaining({ "X-CSRFToken": "token" }),
      }),
    );
  });

  it("reuses the import key after a network failure and links only after real acceptance", async () => {
    const instrument = "8dc1f150-5822-470c-b9e3-02d1e6c1afba";
    const job = "68f965e3-71a8-459d-a5a2-f674e08d5428";
    let posts = 0;
    const calls = openSources(async (path) => {
      if (path === "/api/v1/system/csrf") return reply({ csrf_token: "token" });
      if (path.startsWith("/api/v1/instruments/search?"))
        return reply({
          results: [
            {
              symbol: "AAPL",
              exchange: "XNAS",
              type: "STOCK",
              provider: "ALPACA",
              name: "Apple Inc.",
            },
          ],
        });
      if (path === "/api/v1/instruments") return reply({ id: instrument });
      if (path === "/api/v1/imports") {
        if (posts++ === 0) throw new Error("offline");
        return reply({ job_id: job, status: "PENDING" }, 202);
      }
      return reply(list({ ...source, configured: true, status: "CONFIGURED" }));
    });
    await screen.findByText("Skonfigurowano");
    fireEvent.change(screen.getByLabelText("Symbol instrumentu"), {
      target: { value: "AAPL" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Szukaj instrumentu" }));
    fireEvent.click(await screen.findByRole("radio", { name: /AAPL.*XNAS/ }));
    fireEvent.click(
      screen.getByRole("button", { name: "Zarejestruj instrument" }),
    );
    expect(await screen.findByText("Zarejestrowano AAPL.")).toBeTruthy();
    expect(
      calls.mock.calls.find(([url]) => url === "/api/v1/instruments")?.[1]
        ?.body,
    ).toBe(
      JSON.stringify({
        provider: "ALPACA",
        provider_symbol: "AAPL",
        exchange: "XNAS",
        type: "STOCK",
      }),
    );
    const create = screen.getByRole("button", { name: "Zleć import" });
    fireEvent.click(create);
    expect(
      await screen.findByText(/nie udało się potwierdzić zlecenia/i),
    ).toBeTruthy();
    expect(
      screen.queryByRole("link", { name: "Sprawdź postęp importu" }),
    ).toBeNull();

    fireEvent.click(create);
    expect(
      (
        await screen.findByRole("link", { name: "Sprawdź postęp importu" })
      ).getAttribute("href"),
    ).toBe(`/agents?job=${job}`);
    const submissions = calls.mock.calls.filter(
      ([url]) => url === "/api/v1/imports",
    );
    expect(submissions).toHaveLength(2);
    expect(submissions[1]).toEqual(submissions[0]);
    expect(submissions[1][1]?.body).toBe(
      JSON.stringify({
        instrument_id: instrument,
        interval: "1D",
        feed: "iex",
        adjustment: "raw",
      }),
    );
  });

  it("registers an undifferentiated US equity without guessing a subtype", async () => {
    const calls = openSources(async (url) => {
      if (url === "/api/v1/system/csrf") return reply({ csrf_token: "token" });
      if (url === "/api/v1/instruments")
        return reply({ id: "8dc1f150-5822-470c-b9e3-02d1e6c1afba" });
      if (url.startsWith("/api/v1/instruments/search?"))
        return reply({
          results: [
            {
              symbol: "SPY",
              exchange: "ARCX",
              currency: "USD",
              type: "US_EQUITY",
              capability: "HISTORICAL_BARS",
              asset_class: "us_equity",
              status: "active",
              provider: "ALPACA",
              name: "SPDR S&P 500 ETF Trust",
            },
          ],
        });
      return reply(list({ ...source, configured: true, status: "UNKNOWN" }));
    });
    await screen.findByText("Skonfigurowano");
    fireEvent.change(screen.getByLabelText("Symbol instrumentu"), {
      target: { value: "spy" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Szukaj instrumentu" }));
    fireEvent.click(
      await screen.findByRole("radio", {
        name: /SPY.*Instrument z USA \(bez podtypu\)/,
      }),
    );
    fireEvent.click(
      screen.getByRole("button", { name: "Zarejestruj instrument" }),
    );
    expect(await screen.findByText("Zarejestrowano SPY.")).toBeTruthy();
    expect(calls).toHaveBeenCalledWith(
      "/api/v1/instruments",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({
          provider: "ALPACA",
          provider_symbol: "SPY",
          exchange: "ARCX",
          type: "US_EQUITY",
        }),
      }),
    );
    expect(
      (screen.getByRole("button", { name: "Zleć import" }) as HTMLButtonElement)
        .disabled,
    ).toBe(false);
  });

  it("retains the last source status as stale after a failed refresh", async () => {
    let count = 0;
    openSources(async () => (count++ === 0 ? reply(list()) : reply({}, 503)));
    await screen.findByText("Brak konfiguracji");
    fireEvent.click(screen.getByRole("button", { name: "Odśwież źródła" }));
    expect(await screen.findByText(/ostatni potwierdzony stan/i)).toBeTruthy();
    expect(screen.getByText("Brak konfiguracji")).toBeTruthy();
  });
});

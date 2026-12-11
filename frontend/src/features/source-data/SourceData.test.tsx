import "@testing-library/jest-dom/vitest";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { SourceData } from "./SourceData";

const response = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status });
const alpaca = {
  id: "ALPACA",
  name: "Alpaca Markets",
  configured: true,
  primary: true,
  status: "UNKNOWN",
  market: "US",
  feed: "iex",
  intervals: ["1D"],
};
const twelve = {
  id: "TWELVE_DATA",
  name: "Twelve Data",
  configured: false,
  primary: false,
  status: "NOT_CONFIGURED",
};
const list = (...sources: unknown[]) => ({ primary: "ALPACA", sources });

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("shows loading, then an empty source response without inventing health", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => response(list())),
  );
  render(<SourceData />);
  expect(screen.getByText("Ładowanie statusu źródeł…")).toBeTruthy();
  expect(await screen.findByText("Brak źródeł w odpowiedzi API.")).toBeTruthy();
  expect(screen.queryByText("UP")).toBeNull();
  expect(
    screen.getByRole("link", { name: "Otwórz monitoring importu" }),
  ).toHaveAttribute("href", "/agents");
});

it("renders each provider's real configuration and prevents probing an unavailable source", async () => {
  const fetchMock = vi.fn(async () => response(list(alpaca, twelve)));
  vi.stubGlobal("fetch", fetchMock);
  render(<SourceData />);
  const optional = within(
    (await screen.findByText("Twelve Data")).closest("article")!,
  );
  expect(optional.getByText("Brak kluczy")).toBeTruthy();
  expect(optional.getByText("Nie wykonano żądania do dostawcy.")).toBeTruthy();
  expect(
    optional.getByRole("button", { name: "Testuj połączenie" }),
  ).toBeDisabled();
  const primary = within(
    screen.getByText("Alpaca Markets").closest("article")!,
  );
  expect(primary.getByText("US / IEX")).toBeTruthy();
  expect(primary.getByText("UNKNOWN")).toBeTruthy();
  expect(
    primary.getByRole("button", { name: "Testuj połączenie" }),
  ).toBeEnabled();
});

it("keeps last confirmed source data stale after a failed refresh", async () => {
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockResolvedValueOnce(
        response(list({ ...alpaca, stale: true, status: "UP" })),
      )
      .mockResolvedValueOnce(response({}, 503)),
  );
  render(<SourceData />);
  expect(
    await screen.findByText("Wynik testu źródła jest nieaktualny."),
  ).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Odśwież źródła" }));
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "ostatni potwierdzony stan (nieaktualny)",
  );
  expect(screen.getByText("UP")).toBeTruthy();
  expect(
    screen.getByRole("button", { name: "Testuj połączenie" }),
  ).toBeDisabled();
});

it("reuses the source test key after a network failure and updates only the tested card", async () => {
  const id = "68f965e3-71a8-459d-a5a2-f674e08d5428";
  const path = `/api/v1/system/jobs/${id}`;
  let posts = 0;
  let checked = false;
  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    if (url === "/api/v1/sources")
      return response(
        list({ ...alpaca, status: checked ? "UP" : "UNKNOWN" }, twelve),
      );
    if (url === "/api/v1/system/csrf")
      return response({ csrf_token: "fixture" });
    if (url === "/api/v1/sources/ALPACA/test") {
      if (init?.method !== "POST" || posts++ === 0) throw new Error("offline");
      return response({ job_id: id, status_url: path }, 202);
    }
    if (url === path) {
      checked = true;
      return response({ id, job_type: "SOURCE_TEST", status: "COMPLETED" });
    }
    throw new Error("Unexpected request");
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<SourceData />);
  const primary = within(
    (await screen.findByText("Alpaca Markets")).closest("article")!,
  );
  const optional = within(screen.getByText("Twelve Data").closest("article")!);
  const button = primary.getByRole("button", { name: "Testuj połączenie" });
  fireEvent.click(button);
  expect(await primary.findByRole("alert")).toHaveTextContent(
    "Nie udało się zlecić testu źródła",
  );
  expect(primary.queryByRole("link")).toBeNull();
  fireEvent.click(button);
  expect(await primary.findByText("Test źródła zakończony.")).toBeTruthy();
  expect(await primary.findByText("UP")).toBeTruthy();
  expect(
    primary.getByRole("link", { name: "Otwórz zadanie testowe" }),
  ).toHaveAttribute("href", `/agents?job=${id}`);
  expect(optional.queryByText("Test źródła zakończony.")).toBeNull();
  const requests = fetchMock.mock.calls.filter(([url]) =>
    url.endsWith("/test"),
  );
  expect(requests[0][1]?.headers).toEqual(requests[1][1]?.headers);
});

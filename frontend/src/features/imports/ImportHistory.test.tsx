import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { ImportHistory } from "./ImportHistory";

const first = "00000000-0000-4000-8000-000000000001";
const second = "00000000-0000-4000-8000-000000000002";

function response(value: unknown, status = 200) {
  return new Response(JSON.stringify(value), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("loads saved imports and keeps the selected status filter when paging", async () => {
  const fetchMock = vi.fn(async (url: string) => {
    const query = new URL(url, "http://localhost").searchParams;
    expect(query.get("type")).toBe("MARKET_IMPORT");
    const page = query.get("page");
    return response({
      count: 21,
      next: page === "1" ? "/api/v1/system/jobs?page=2" : null,
      previous: page === "2" ? "/api/v1/system/jobs?page=1" : null,
      results: [
        {
          id: page === "1" ? first : second,
          status: "COMPLETED",
          progress: 100,
          created_at: "2026-01-01T00:00:00Z",
          instrument: { id: first, ticker: "MSFT", exchange: "XNAS" },
        },
      ],
    });
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<ImportHistory />);
  expect(screen.getByText("Ładowanie historii importów…")).toBeTruthy();
  expect(
    (await screen.findByRole("link", { name: first })).getAttribute("href"),
  ).toBe(`/agents?job=${first}`);
  fireEvent.change(screen.getByLabelText("Status"), {
    target: { value: "COMPLETED" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Filtruj" }));
  await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
  await screen.findByRole("link", { name: first });
  fireEvent.click(screen.getByRole("button", { name: "Następna" }));
  expect(
    (await screen.findByRole("link", { name: second })).getAttribute("href"),
  ).toBe(`/agents?job=${second}`);
  expect(fetchMock.mock.calls[2][0]).toContain("status=COMPLETED");
});

it("shows a recoverable read error and distinguishes an empty successful list", async () => {
  const fetchMock = vi
    .fn()
    .mockResolvedValueOnce(response({}, 503))
    .mockResolvedValueOnce(
      response({ count: 0, next: null, previous: null, results: [] }),
    );
  vi.stubGlobal("fetch", fetchMock);
  render(<ImportHistory />);
  expect((await screen.findByRole("alert")).textContent).toContain(
    "Nie można pobrać historii importów.",
  );
  fireEvent.click(screen.getByRole("button", { name: "Ponów odczyt" }));
  expect(await screen.findByText("Brak pasujących importów.")).toBeTruthy();
  expect(screen.queryByRole("alert")).toBeNull();
});

it("applies a canonical instrument ID and selected job type to the bounded history query", async () => {
  const fetchMock = vi.fn(async (_url: string) =>
    response({ count: 0, next: null, previous: null, results: [] }),
  );
  vi.stubGlobal("fetch", fetchMock);
  render(<ImportHistory />);
  await screen.findByText("Brak pasujących importów.");
  fireEvent.change(screen.getByLabelText("Typ zadania"), {
    target: { value: "SOURCE_TEST" },
  });
  fireEvent.change(screen.getByLabelText("ID instrumentu"), {
    target: { value: first },
  });
  fireEvent.click(screen.getByRole("button", { name: "Filtruj" }));
  await waitFor(() => {
    const url = new URL(fetchMock.mock.calls[1][0], "http://localhost");
    expect(url.searchParams.get("type")).toBe("SOURCE_TEST");
    expect(url.searchParams.get("instrument")).toBe(first);
    expect(url.searchParams.get("page")).toBe("1");
  });
});

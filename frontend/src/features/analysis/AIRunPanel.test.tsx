import "@testing-library/jest-dom/vitest";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { AIRunPanel } from "./AIRunPanel";
import { RunChoices, defaultRoles } from "./RunChoices";

const jobId = "8d48fc80-729e-4e31-bdc4-e668295c3d6a";
const runId = "d178e01d-da29-44b3-baf9-d6457b0df109";
const snapshotId = "e178e01d-da29-44b3-baf9-d6457b0df109";
const instrumentId = "f178e01d-da29-44b3-baf9-d6457b0df109";
const acceptedId = "0178e01d-da29-44b3-baf9-d6457b0df109";
const config = {
  config_version: "v1",
  max_input_candles: 2000,
  indicators: {
    sma: {
      unit: "price",
      algorithm_version: "v1",
      defaults: { period: 2 },
      parameters: { period: { minimum: 2, maximum: 100 } },
    },
  },
  ai: {
    status: "READY",
    agents: ["technical", "fundamental", "synthesis"],
    routing_version: "v1",
    full_history_days_max: { "1D": 366 },
    models: [],
  },
};
const period = {
  starts_on: "2026-12-11",
  ends_on: "2026-12-12",
  limit_usd: "0.01",
  spent_usd: "0.001",
  reserved_usd: "0.002",
  uncertain_usd: "0.003",
  remaining_usd: "0.004",
};
const budget = { currency: "USD", daily: period, monthly: period };
const respond = (value: unknown, status = 200) =>
  new Response(JSON.stringify(value), { status });
const historyUrl =
  "/api/v1/system/jobs?type=TECHNICAL_ANALYSIS&status=COMPLETED&page=1&page_size=20";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it.each([
  ["NOT_CONFIGURED", "Brak skonfigurowanej trasy modelu."],
  ["BUDGET_BLOCKED", "Budżet AI nie pozwala na kolejne wywołanie."],
])("prevents dispatch when model execution is %s", async (status, message) => {
  const request = vi.fn(async (url: string) => {
    if (url === "/api/v1/analysis/configuration")
      return respond({ ...config, ai: { ...config.ai, status } });
    if (url === "/api/v1/llm/budget") return respond(budget);
    throw new Error("Unexpected request");
  });
  vi.stubGlobal("fetch", request);
  render(<AIRunPanel />);
  expect(await screen.findByText(new RegExp(message))).toBeTruthy();
  expect(
    screen.getByRole("button", { name: "Uruchom analizę AI" }),
  ).toBeDisabled();
  expect(request.mock.calls.some(([url]) => url.includes("/ai-runs"))).toBe(
    false,
  );
});

it("selects only confirmed saved technical evidence and reuses the mutation key after a network failure", async () => {
  const accepted = vi.fn();
  const mutations: RequestInit[] = [];
  const request = vi.fn(async (url: string, init?: RequestInit) => {
    if (url === "/api/v1/analysis/configuration")
      return respond({
        ...config,
        ai: {
          ...config.ai,
          status: "NOT_CONFIGURED",
          ready_agents: ["technical"],
          models: [
            {
              alias: "allowed",
              model: "fixture",
              provider: "openai",
              temperature: 0,
              max_output_tokens: 100,
              override_allowed: true,
            },
            {
              alias: "protected",
              model: "unavailable",
              provider: "openai",
              temperature: 0,
              max_output_tokens: 100,
              override_allowed: false,
            },
          ],
        },
      });
    if (url === "/api/v1/llm/budget") return respond(budget);
    if (url === historyUrl)
      return respond({
        results: [
          {
            id: jobId,
            job_type: "TECHNICAL_ANALYSIS",
            status: "COMPLETED",
            created_at: "2026-12-11T00:00:00Z",
            instrument: { id: instrumentId, ticker: "MSFT" },
          },
        ],
        next: null,
      });
    if (url === `/api/v1/system/jobs/${jobId}`)
      return respond({
        id: jobId,
        job_type: "TECHNICAL_ANALYSIS",
        status: "COMPLETED",
        result: {
          outcome: "COMPLETED",
          analysis_run_id: runId,
          snapshot_id: snapshotId,
        },
      });
    if (url === `/api/v1/analysis/runs/${runId}/snapshot?offset=0&limit=1`)
      return respond({
        id: snapshotId,
        instrument_id: instrumentId,
        content_hash: "saved",
      });
    if (url === "/api/v1/system/csrf") return respond({ csrf_token: "test" });
    if (url === "/api/v1/analysis/ai-runs" && init) {
      mutations.push(init);
      if (mutations.length === 1) throw new Error("network");
      return respond({ job_id: acceptedId, status: "PENDING" }, 202);
    }
    throw new Error("Unexpected request");
  });
  vi.stubGlobal("fetch", request);
  render(<AIRunPanel onAccepted={accepted} />);
  fireEvent.click(
    await screen.findByRole("button", {
      name: "Wybierz zapisany wynik techniczny",
    }),
  );
  await screen.findByRole("option", { name: /MSFT/ });
  fireEvent.change(screen.getByLabelText("Zakończona analiza techniczna"), {
    target: { value: jobId },
  });
  const button = screen.getByRole("button", { name: "Uruchom analizę AI" });
  expect(button).toBeDisabled();
  fireEvent.click(screen.getByText("Agenci i modele tego uruchomienia"));
  fireEvent.click(screen.getByRole("checkbox", { name: "Fundamentalny" }));
  expect(screen.getByRole("checkbox", { name: "Synteza" })).toBeDisabled();
  expect(screen.getByRole("checkbox", { name: "Synteza" })).not.toBeChecked();
  const route = screen.getByLabelText("Trasa: Techniczny");
  expect(screen.queryByRole("option", { name: /protected/ })).toBeNull();
  fireEvent.change(route, { target: { value: "allowed" } });
  const tokens = screen.getByLabelText("Limit tokenów: Techniczny");
  fireEvent.change(tokens, { target: { value: "101" } });
  expect(button).toBeDisabled();
  fireEvent.change(tokens, { target: { value: "70" } });
  fireEvent.change(screen.getByLabelText("Temperatura: Techniczny"), {
    target: { value: "0.5" },
  });
  await waitFor(() => expect(button).toBeEnabled());
  fireEvent.click(button);
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "Nie udało się potwierdzić zlecenia",
  );
  fireEvent.click(button);
  expect(
    await screen.findByRole("link", { name: "Otwórz zadanie analizy" }),
  ).toHaveAttribute("href", `/agents?job=${acceptedId}`);
  expect(accepted).toHaveBeenCalledWith(acceptedId);
  expect(mutations).toHaveLength(2);
  expect(mutations[0].headers).toEqual(mutations[1].headers);
  expect(JSON.parse(String(mutations[0].body))).toEqual({
    instrument_id: instrumentId,
    technical_run_id: runId,
    agents: ["technical"],
    model_overrides: {
      technical: { route: "allowed", temperature: 0.5, max_output_tokens: 70 },
    },
  });
});

it("can reset a stale selected route after the last override disappears", () => {
  const setDraft = vi.fn();
  render(
    <RunChoices
      config={{ ...config.ai, status: "READY", agents: defaultRoles }}
      disabled={false}
      selected={["technical"]}
      drafts={{
        technical: { route: "removed", temperature: "0.5", tokens: "100" },
      }}
      setSelected={vi.fn()}
      setDraft={setDraft}
      error="Wybrana trasa nie jest już dozwolona."
    />,
  );
  fireEvent.click(screen.getByText("Agenci i modele tego uruchomienia"));
  const route = screen.getByLabelText("Trasa: Techniczny");
  fireEvent.change(route, { target: { value: "" } });
  expect(setDraft).toHaveBeenCalledWith("technical", {
    route: "",
    temperature: "",
    tokens: "",
  });
});

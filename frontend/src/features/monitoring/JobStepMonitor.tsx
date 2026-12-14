import { useState } from "react";
import type { components } from "../../generated/api";
import { date } from "../../shared/formatting";
import { StatusBadge } from "../../shared/StatusBadge";
import { usd } from "../analysis/BudgetDetails";
import { stepLabel, unit } from "./monitoringLabels";
import { useMonitorRead } from "./useMonitorRead";

type Graph = components["schemas"]["JobStepGraph"];
type Node = Graph["steps"][number];
type Attempts = components["schemas"]["JobStepExecutionPage"];

export function traceHref(base: string | null, traceId: string): string | null {
  if (!base || !/^[a-f0-9]{32}$/i.test(traceId)) return null;
  try {
    const url = new URL(base, window.location.origin);
    if (
      !["http:", "https:"].includes(url.protocol) ||
      url.username ||
      url.password
    )
      return null;
    url.pathname = `${url.pathname.replace(/\/$/, "")}/trace/${traceId}`;
    url.search = "";
    url.hash = "";
    return url.href;
  } catch {
    return null;
  }
}

function StepStatus({ node }: { node: Node }) {
  return node.status === "PLANNED" ? (
    <span className="muted">Planowany · jeszcze nie wykonano</span>
  ) : (
    <StatusBadge status={node.status} />
  );
}

function StepAttempts({
  jobId,
  node,
  jaeger,
  active,
  version,
}: {
  jobId: string;
  node: Node;
  jaeger: string | null;
  active: boolean;
  version: string;
}) {
  const [page, setPage] = useState(1);
  const base = `/api/v1/system/jobs/${jobId}/steps/${encodeURIComponent(node.step_id)}/executions`;
  const attempts = useMonitorRead<Attempts>(
    `${base}?page=${page}&page_size=10`,
    active ? 5000 : undefined,
    version,
  );
  return (
    <section
      className="result-block"
      aria-label={`Próby: ${stepLabel(node.step_id)}`}
    >
      <h3>{stepLabel(node.step_id)} — próby</h3>
      <p className="muted">
        {node.step_type === "PYTHON" ? (
          "Tokeny i koszt: nie dotyczy (Python)."
        ) : node.usage ? (
          <>
            Znany koszt: {usd(node.usage.known_cost_usd)} · Nieznane
            rozliczenia: {node.usage.unknown_count} · Tokeny:{" "}
            {unit(node.usage.prompt_tokens, "wej.")} /{" "}
            {unit(node.usage.completion_tokens, "wyj.")}
          </>
        ) : (
          "Rozliczenie niedostępne."
        )}
      </p>
      {attempts.loading && <p role="status">Ładowanie prób kroku…</p>}
      {attempts.error && (
        <p className="error-message" role="status">
          {attempts.data
            ? `Próby mogą być nieaktualne · ${date(attempts.updated)}.`
            : "Nie można pobrać prób kroku."}{" "}
          <button
            type="button"
            className="secondary-action"
            onClick={attempts.refresh}
          >
            Odśwież próby
          </button>
        </p>
      )}
      {attempts.data?.results.length === 0 && (
        <p className="empty-state">Brak zapisanych prób tego kroku.</p>
      )}
      {!!attempts.data?.results.length && (
        <div className="table-wrap">
          <table>
            <caption className="sr-only">Historia prób kroku</caption>
            <thead>
              <tr>
                <th scope="col">Generacja / próba</th>
                <th scope="col">Status</th>
                <th scope="col">Rozpoczęto</th>
                <th scope="col">Czas</th>
                <th scope="col">Błąd i dowody</th>
              </tr>
            </thead>
            <tbody>
              {attempts.data.results.map((attempt) => {
                const href =
                  attempt.trace_id && traceHref(jaeger, attempt.trace_id);
                return (
                  <tr key={attempt.id}>
                    <th scope="row">
                      {attempt.generation} / {attempt.attempt_number}
                    </th>
                    <td>
                      <StatusBadge status={attempt.status} />
                    </td>
                    <td>{date(attempt.started_at)}</td>
                    <td>{unit(attempt.duration_ms, "ms")}</td>
                    <td>
                      {attempt.error_code && (
                        <div>
                          <code>{attempt.error_code}</code>
                        </div>
                      )}
                      {href ? (
                        <a
                          href={href}
                          target="_blank"
                          rel="noopener noreferrer"
                        >
                          Ślad próby
                        </a>
                      ) : attempt.trace_id ? (
                        <code>{attempt.trace_id}</code>
                      ) : null}
                      {Object.entries(attempt.references).map(
                        ([key, value]) => (
                          <div key={key}>
                            {key === "invocation_id" ? (
                              <a
                                href={`/api/v1/llm/usage/${encodeURIComponent(value)}`}
                                target="_blank"
                                rel="noopener noreferrer"
                              >
                                Zapis użycia modelu
                              </a>
                            ) : (
                              <>
                                <span>{key}: </span>
                                <code>{value}</code>
                              </>
                            )}
                          </div>
                        ),
                      )}
                      {!attempt.error_code &&
                        !attempt.trace_id &&
                        !Object.keys(attempt.references).length &&
                        "—"}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      {attempts.data && attempts.data.count > 10 && (
        <div className="pagination">
          <button
            type="button"
            className="secondary-action"
            disabled={!attempts.data.previous}
            onClick={() => setPage((old) => old - 1)}
          >
            Poprzednie próby
          </button>
          <span>
            Strona {page} · {attempts.data.count} prób
          </span>
          <button
            type="button"
            className="secondary-action"
            disabled={!attempts.data.next}
            onClick={() => setPage((old) => old + 1)}
          >
            Następne próby
          </button>
        </div>
      )}
    </section>
  );
}

export function JobStepMonitor({
  jobId,
  jaeger,
  active,
  version,
}: {
  jobId: string;
  jaeger: string | null;
  active: boolean;
  version: string;
}) {
  const [selected, setSelected] = useState<string | null>(null);
  const [display, setDisplay] = useState<"graph" | "table">("graph");
  const graph = useMonitorRead<Graph>(
    `/api/v1/system/jobs/${jobId}/steps`,
    active ? 1000 : undefined,
    version,
  );
  const nodes = graph.data?.job_id === jobId ? graph.data.steps : [];
  const node = nodes.find((row) => row.step_id === selected) ?? nodes[0];
  const depth = new Map<string, number>();
  for (const row of nodes) {
    depth.set(
      row.step_id,
      Math.max(-1, ...row.dependencies.map((key) => depth.get(key) ?? -1)) + 1,
    );
  }
  const levels = [...new Set(depth.values())].sort((a, b) => a - b);
  const button = (row: Node) => (
    <button
      type="button"
      className="secondary-action"
      aria-pressed={node?.step_id === row.step_id}
      onClick={() => setSelected(row.step_id)}
    >
      {stepLabel(row.step_id)}
    </button>
  );
  return (
    <div className="monitor-step-content">
      <div
        className="monitor-view-switch"
        role="group"
        aria-label="Widok kroków"
      >
        <button
          type="button"
          className="secondary-action"
          aria-pressed={display === "graph"}
          onClick={() => setDisplay("graph")}
        >
          Graf
        </button>
        <button
          type="button"
          className="secondary-action"
          aria-pressed={display === "table"}
          onClick={() => setDisplay("table")}
        >
          Tabela
        </button>
        <button
          type="button"
          className="secondary-action"
          onClick={graph.refresh}
        >
          Odśwież kroki
        </button>
      </div>
      {graph.loading && <p role="status">Ładowanie kroków zadania…</p>}
      {graph.error && (
        <p className="error-message" role="status">
          {nodes.length
            ? `Kroki mogą być nieaktualne · ${date(graph.updated)}.`
            : "Nie można pobrać kroków zadania."}
        </p>
      )}
      {graph.data && !nodes.length && (
        <p className="empty-state">Brak kroków do wyświetlenia.</p>
      )}
      {nodes.length > 0 &&
        (display === "graph" ? (
          <ol
            className="monitor-step-layers"
            aria-label="Graf zależności kroków"
          >
            {levels.map((level) => (
              <li key={level} className="monitor-step-layer">
                <span className="sr-only">Etap {level + 1}</span>
                <ul>
                  {nodes
                    .filter((row) => depth.get(row.step_id) === level)
                    .map((row) => (
                      <li key={row.step_id} className="monitor-step-node">
                        <div>
                          {button(row)} <small>{row.step_type}</small>
                        </div>
                        <StepStatus node={row} />
                        {!!row.dependencies.length && (
                          <small>
                            Zależy od:{" "}
                            {row.dependencies.map(stepLabel).join(", ")}
                          </small>
                        )}
                      </li>
                    ))}
                </ul>
              </li>
            ))}
          </ol>
        ) : (
          <div className="table-wrap">
            <table>
              <caption className="sr-only">Kroki i zależności</caption>
              <thead>
                <tr>
                  <th scope="col">Krok</th>
                  <th scope="col">Typ</th>
                  <th scope="col">Zależności</th>
                  <th scope="col">Status</th>
                </tr>
              </thead>
              <tbody>
                {nodes.map((row) => (
                  <tr key={row.step_id}>
                    <th scope="row">{button(row)}</th>
                    <td>{row.step_type}</td>
                    <td>{row.dependencies.map(stepLabel).join(", ") || "—"}</td>
                    <td>
                      <StepStatus node={row} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ))}
      {node && (
        <StepAttempts
          key={node.step_id}
          jobId={jobId}
          node={node}
          jaeger={jaeger}
          active={active}
          version={version}
        />
      )}
    </div>
  );
}

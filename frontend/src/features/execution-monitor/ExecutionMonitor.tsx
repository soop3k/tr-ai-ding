import { useEffect, useRef, useState } from "react";
import { json, mutate } from "../../shared/api";
import { date, makeIdempotencyKey } from "../../shared/formatting";
import { StatusBadge } from "../../shared/StatusBadge";
import type { AcceptedJob, Job, Page, Step } from "../market-import/contracts";
import { terminal } from "../market-import/contracts";

const jobsUrl = "/api/v1/system/jobs?type=MARKET_IMPORT&page=1&page_size=20";

export function ExecutionMonitor() {
  const [jobs, setJobs] = useState<Job[] | null>(null),
    [selected, setSelected] = useState<Job | null>(null),
    [steps, setSteps] = useState<Step[]>([]),
    [error, setError] = useState<string | null>(null),
    [notice, setNotice] = useState<string | null>(null),
    [stale, setStale] = useState(false),
    [loading, setLoading] = useState(true),
    [retrying, setRetrying] = useState(false);
  const token = useRef(0),
    timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const loadJobs = async () => {
    setLoading(true);
    try {
      const page = await json<Page<Job>>(
        await fetch(jobsUrl, { credentials: "same-origin" }),
      );
      setJobs(page.results);
      setError(null);
    } catch {
      setError("Execution history unavailable.");
    } finally {
      setLoading(false);
    }
  };
  useEffect(() => {
    void loadJobs();
    return () => {
      token.current += 1;
      if (timer.current) clearTimeout(timer.current);
    };
  }, []);
  const loadDetail = async (
    job: Job,
    wait = 250,
    currentToken = ++token.current,
  ) => {
    try {
      const [detail, stepData] = await Promise.all([
        json<Job>(
          await fetch(`/api/v1/system/jobs/${job.id}`, {
            credentials: "same-origin",
          }),
        ),
        json<{ steps?: Step[]; results?: Step[] }>(
          await fetch(`/api/v1/system/jobs/${job.id}/steps`, {
            credentials: "same-origin",
          }),
        ),
      ]);
      if (currentToken !== token.current) return;
      setSelected(detail);
      setSteps(stepData.steps ?? stepData.results ?? []);
      setStale(false);
      setError(null);
      if (!terminal(detail.status))
        timer.current = setTimeout(
          () => void loadDetail(detail, Math.min(wait * 2, 4000), currentToken),
          wait,
        );
    } catch {
      if (currentToken !== token.current) return;
      setStale(true);
      setError("The latest execution detail could not be loaded.");
      timer.current = setTimeout(
        () => void loadDetail(job, Math.min(wait * 2, 4000), currentToken),
        wait,
      );
    }
  };
  const open = (job: Job) => {
    if (timer.current) clearTimeout(timer.current);
    const currentToken = ++token.current;
    setSelected(job);
    setSteps([]);
    setStale(false);
    void loadDetail(job, 250, currentToken);
  };
  const retry = async () => {
    if (!selected || retrying) return;
    setRetrying(true);
    setError(null);
    setNotice(null);
    if (timer.current) clearTimeout(timer.current);
    const currentToken = ++token.current;
    try {
      const next = await mutate<AcceptedJob>(
        `/api/v1/system/jobs/${selected.id}/retry`,
        makeIdempotencyKey(),
        {},
      );
      const pending: Job = {
        ...selected,
        status: next.status,
        generation: next.generation,
        progress: 0,
        error_code: null,
        error_message: null,
      };
      setSelected(pending);
      setSteps([]);
      setStale(false);
      setNotice(`Generation ${next.generation} accepted; execution is pending`);
      void loadDetail(pending, 250, currentToken);
    } catch (retryError) {
      setError(
        retryError instanceof Error ? retryError.message : "Retry failed.",
      );
    } finally {
      setRetrying(false);
    }
  };
  return (
    <div className="feature-stack">
      <div className="page-heading">
        <div>
          <p className="eyebrow">UI-16 / OPERATIONS</p>
          <h1>Execution monitor</h1>
          <p className="muted">
            Observe durable market-import progress, Python steps, attempts,
            traces, and recoverable failures.
          </p>
        </div>
        <button
          className="secondary-action"
          type="button"
          onClick={() => void loadJobs()}
          disabled={loading}
        >
          {loading ? "Refreshing…" : "Refresh history"}
        </button>
      </div>
      {error && (
        <div className="error-message" role="alert">
          {error}
        </div>
      )}
      {notice && (
        <div className="accepted-state" role="status">
          {notice}
        </div>
      )}
      {stale && (
        <p className="stale-message">
          Showing last confirmed execution state. Retrying status refresh…
        </p>
      )}
      <section className="monitor-panel">
        <div className="panel-heading">
          <div>
            <p className="eyebrow">MARKET IMPORTS</p>
            <h2>Recent executions</h2>
          </div>
        </div>
        {loading && !jobs && (
          <div className="loading-state">Loading execution history…</div>
        )}
        {!loading && jobs?.length === 0 && (
          <div className="empty-state">No market-import executions</div>
        )}
        {jobs && jobs.length > 0 && (
          <div className="job-list">
            {jobs.map((job) => (
              <button
                type="button"
                className={`job-row ${selected?.id === job.id ? "selected" : ""}`}
                key={job.id}
                onClick={() => open(job)}
              >
                <span>
                  <strong>{job.id}</strong>
                  <small>
                    {job.current_step ?? "No active step"} · generation{" "}
                    {job.generation}
                  </small>
                </span>
                <span>
                  <StatusBadge status={job.status} />
                  <small>{job.progress}%</small>
                </span>
              </button>
            ))}
          </div>
        )}
      </section>
      {selected && (
        <section className="monitor-panel" aria-labelledby="execution-title">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">JOB DETAIL</p>
              <h2 id="execution-title">
                {selected.job_type} · generation {selected.generation}
              </h2>
              <p className="muted">
                <code>{selected.id}</code>
                {selected.updated_at
                  ? ` · updated ${date(selected.updated_at)}`
                  : ""}
              </p>
            </div>
            <div className="heading-actions">
              <StatusBadge status={selected.status} />
              {(selected.status === "FAILED" ||
                selected.status === "INTERRUPTED") && (
                <button
                  className="secondary-action"
                  type="button"
                  onClick={() => void retry()}
                  disabled={retrying}
                >
                  {retrying ? "Retrying…" : "Retry failed import"}
                </button>
              )}
            </div>
          </div>
          <div
            className="progress-track"
            role="progressbar"
            aria-valuenow={selected.progress}
            aria-valuemin={0}
            aria-valuemax={100}
            aria-label={`Progress ${selected.progress}%`}
          >
            <span style={{ width: `${selected.progress}%` }} />
          </div>
          <p className="muted">
            {selected.progress}% · {selected.current_step ?? "No active step"}
          </p>
          {(selected.status === "FAILED" ||
            selected.status === "INTERRUPTED") && (
            <div className="failure-block">
              <strong>{selected.error_code ?? "IMPORT_FAILED"}</strong>
              <p>{selected.error_message ?? "The import did not complete."}</p>
            </div>
          )}
          <h3>Python step graph</h3>
          {steps.length === 0 ? (
            <div className="empty-state">
              Step detail unavailable or no steps recorded yet.
            </div>
          ) : (
            <ol className="step-list">
              {steps.map((step, index) => (
                <li key={`${step.step_key ?? "step"}-${index}`}>
                  <div>
                    <strong>{step.step_key ?? `Step ${index + 1}`}</strong>
                    <small>
                      {step.type ?? "PYTHON"} · attempt{" "}
                      {step.attempt ?? step.attempt_number ?? 1}
                    </small>
                  </div>
                  <StatusBadge status={step.status} />
                  <div className="step-meta">
                    {step.duration_ms != null
                      ? `${step.duration_ms} ms`
                      : "Duration pending"}
                    {step.trace_id
                      ? ` · trace ${step.trace_id}`
                      : " · trace unavailable"}
                    {step.error_code ? ` · ${step.error_code}` : ""}
                  </div>
                </li>
              ))}
            </ol>
          )}
        </section>
      )}
    </div>
  );
}

import { useEffect, useRef, useState } from "react";
import type { components } from "../../generated/api";
import { json, mutate } from "../../shared/api";
import { makeIdempotencyKey, TERMINAL } from "../../shared/formatting";
import { StatusBadge as Badge } from "../../shared/StatusBadge";

type Mode = components["schemas"]["DiagnosticRequest"]["mode"];
type Job = components["schemas"]["Job"];
type Accepted = components["schemas"]["JobAccepted"];

const CREATE = "/api/v1/system/diagnostics/jobs";

export function DiagnosticPanel({ refresh }: { refresh: () => void }) {
  const [job, setJob] = useState<Job | null>(null),
    [accepted, setAccepted] = useState<Pick<
      Accepted,
      "job_id" | "status" | "status_url"
    > | null>(null),
    [mode, setMode] = useState<Mode>("SUCCESS"),
    [busy, setBusy] = useState(false),
    [error, setError] = useState<string | null>(null),
    [stale, setStale] = useState(false),
    [delay, setDelay] = useState<number | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null),
    active = useRef(0),
    key = useRef<string | null>(null),
    requestController = useRef<AbortController | null>(null);
  useEffect(
    () => () => {
      active.current++;
      if (timer.current) clearTimeout(timer.current);
      requestController.current?.abort();
    },
    [],
  );
  const poll = async (
    url: string,
    wait: number,
    request: number,
  ): Promise<void> => {
    if (request !== active.current) return;
    try {
      const controller = new AbortController();
      requestController.current = controller;
      const next = await json<Job>(
        await fetch(url, {
          credentials: "same-origin",
          signal: controller.signal,
        }),
      );
      if (request !== active.current) return;
      setJob(next);
      setError(null);
      setStale(false);
      setDelay(null);
      if (!TERMINAL.includes(next.status))
        timer.current = setTimeout(
          () => void poll(url, Math.min(wait * 2, 4000), request),
          wait,
        );
      else refresh();
    } catch {
      if (request !== active.current) return;
      setStale(true);
      setError(
        "The latest status could not be loaded. Ostatni status jest niedostępny.",
      );
      setDelay(wait);
      timer.current = setTimeout(
        () => void poll(url, Math.min(wait * 2, 4000), request),
        wait,
      );
    }
  };
  const run = async () => {
    if (busy) return;
    if (accepted && !job) {
      active.current++;
      const request = active.current;
      if (timer.current) clearTimeout(timer.current);
      requestController.current?.abort();
      setBusy(true);
      setError(null);
      setStale(false);
      try {
        await poll(accepted.status_url, 250, request);
      } finally {
        if (request === active.current) setBusy(false);
      }
      return;
    }
    active.current++;
    const request = active.current;
    if (timer.current) clearTimeout(timer.current);
    requestController.current?.abort();
    setBusy(true);
    setError(null);
    setStale(false);
    setAccepted(null);
    const requestKey = key.current ?? (key.current = makeIdempotencyKey());
    try {
      const accepted = await mutate<Accepted>(CREATE, requestKey, { mode });
      if (request !== active.current) return;
      key.current = null;
      setJob(null);
      setAccepted(accepted);
      await poll(accepted.status_url, 250, request);
    } catch {
      if (request === active.current)
        setError(
          "Unable to reach the diagnostics API. Nie można połączyć się z API diagnostyki.",
        );
    } finally {
      if (request === active.current) setBusy(false);
    }
  };
  const status = job?.status ?? accepted?.status ?? "UNKNOWN";
  return (
    <section className="diagnostic-panel" aria-labelledby="diagnostic-title">
      <div className="panel-heading">
        <div>
          <p className="eyebrow">SYSTEM / DIAGNOSTICS</p>
          <h2 id="diagnostic-title">Communication test</h2>
          <p className="muted">REST → database → outbox → Kafka → worker</p>
        </div>
        <Badge status={status} />
      </div>
      {error && (
        <div className="error-message" role="alert">
          {error}
        </div>
      )}
      {stale && (
        <p className="stale-message">
          Pokazujemy ostatni potwierdzony stan. Ponawianie
          {delay ? ` za ${delay} ms` : ""}…
        </p>
      )}
      <div className="mode-picker" aria-label="Diagnostic mode">
        <span className="label">Tryb testu</span>
        {(["SUCCESS", "FAILURE_ONCE", "FAILURE_ALWAYS"] as Mode[]).map(
          (item) => (
            <button
              key={item}
              type="button"
              className={mode === item ? "mode-button selected" : "mode-button"}
              onClick={() => setMode(item)}
              disabled={busy}
            >
              {item}
            </button>
          ),
        )}
      </div>
      <div className="job-summary">
        <div>
          <span className="label">Job ID</span>
          <code>{job?.id ?? accepted?.job_id ?? "—"}</code>
        </div>
        <div>
          <span className="label">Progress</span>
          <strong>{job?.progress != null ? `${job.progress}%` : "—"}</strong>
        </div>
        <div>
          <span className="label">Current step</span>
          <strong>{job?.current_step ?? "—"}</strong>
        </div>
      </div>
      {job?.progress != null && (
        <div
          className="progress-track"
          role="progressbar"
          aria-valuenow={job.progress}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-label={`Progress ${job.progress}%`}
        >
          <span style={{ width: `${job.progress}%` }} />
        </div>
      )}
      {job?.result && "check" in job.result && status === "COMPLETED" && (
        <div className="result-block">
          <span className="label">SHA-256 result</span>
          <code>{job.result.checksum}</code>
        </div>
      )}
      {(status === "FAILED" || status === "INTERRUPTED") && (
        <div className="failure-block">
          <strong>{job?.error_code ?? "DIAGNOSTIC_FAILED"}</strong>
          <p>{job?.error_message ?? "The diagnostic job did not complete."}</p>
        </div>
      )}
      <button
        className="primary-action"
        type="button"
        onClick={() => void run()}
        disabled={busy}
      >
        {busy
          ? "Starting test…"
          : accepted && !job
            ? "Retry status"
            : error && !job
              ? "Retry diagnostic"
              : "Run communication test"}
      </button>
    </section>
  );
}

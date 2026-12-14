import { useEffect, useState } from "react";
import { json } from "../../shared/api";

type ReadState<T> = {
  url: string;
  data: T | null;
  updated: string | null;
  error: boolean;
};

export function useMonitorRead<T>(
  url: string,
  interval?: number,
  version?: string | number,
) {
  const [stored, setStored] = useState<ReadState<T> | null>(null);
  const [refreshVersion, setRefreshVersion] = useState(0);

  useEffect(() => {
    let ended = false;
    let pending: AbortController | null = null;
    let timer: ReturnType<typeof setTimeout>;
    let failures = 0;

    function clearTimer() {
      clearTimeout(timer);
    }

    async function read() {
      if (ended || document.hidden || pending) return;
      clearTimer();
      const request = new AbortController();
      pending = request;
      try {
        const response = await fetch(url, {
          credentials: "same-origin",
          signal: AbortSignal.any([request.signal, AbortSignal.timeout(15000)]),
        });
        const data = await json<T>(response);
        if (!ended && !request.signal.aborted) {
          failures = 0;
          setStored({
            url,
            data,
            updated: new Date().toISOString(),
            error: false,
          });
        }
      } catch {
        if (!ended && !request.signal.aborted) {
          failures += 1;
          setStored((old) => ({
            url,
            data: old?.url === url ? old.data : null,
            updated: old?.url === url ? old.updated : null,
            error: true,
          }));
        }
      } finally {
        if (pending === request) {
          pending = null;
          if (!ended && !document.hidden && interval !== undefined) {
            const delay = Math.min(
              interval * 2 ** Math.min(failures, 4),
              120000,
            );
            timer = setTimeout(() => void read(), delay);
          }
        }
      }
    }

    function onVisibility() {
      if (document.hidden) {
        clearTimer();
        pending?.abort();
        pending = null;
      } else {
        void read();
      }
    }
    const onFocus = () => void read();
    window.addEventListener("focus", onFocus);
    document.addEventListener("visibilitychange", onVisibility);
    void read();
    return () => {
      ended = true;
      pending?.abort();
      clearTimer();
      window.removeEventListener("focus", onFocus);
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, [url, interval, version, refreshVersion]);

  const current = stored?.url === url ? stored : null;
  return {
    data: current?.data ?? null,
    error: current?.error ?? false,
    updated: current?.updated ?? null,
    loading: current === null,
    refresh: () => setRefreshVersion((old) => old + 1),
  };
}

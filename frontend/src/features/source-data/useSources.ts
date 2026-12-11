import { useCallback, useEffect, useState } from "react";
import type { components } from "../../generated/api";
import { json } from "../../shared/api";

export type Source = components["schemas"]["Source"];
export const SOURCES_URL = "/api/v1/sources";

export function useSources() {
  const [sources, setSources] = useState<Source[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);
  const [revision, setRevision] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    void fetch(SOURCES_URL, {
      credentials: "same-origin",
      signal: AbortSignal.any([controller.signal, AbortSignal.timeout(15000)]),
    })
      .then(json<components["schemas"]["SourceList"]>)
      .then(({ sources }) => {
        if (!controller.signal.aborted) setSources(sources);
      })
      .catch(() => {
        if (!controller.signal.aborted) setError(true);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [revision]);

  const refresh = useCallback(() => {
    setLoading(true);
    setError(false);
    setRevision((value) => value + 1);
  }, []);

  return { sources, loading, error, refresh };
}

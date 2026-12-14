import { act, cleanup, renderHook } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { useMonitorRead } from "./useMonitorRead";

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

const response = (val: string) => new Response(JSON.stringify(val));

it("retains the last good value, pauses hidden polling, and revalidates on return", async () => {
  vi.useFakeTimers();
  let hidden = false;
  vi.spyOn(document, "hidden", "get").mockImplementation(() => hidden);
  const fetchMock = vi
    .fn()
    .mockResolvedValueOnce(response("current"))
    .mockRejectedValueOnce(new Error("offline"))
    .mockResolvedValueOnce(response("updated"));
  vi.stubGlobal("fetch", fetchMock);
  const { result } = renderHook(() => useMonitorRead<string>("/sample", 1000));
  await act(async () => vi.advanceTimersByTimeAsync(0));
  expect(result.current.data).toBe("current");
  await act(async () => vi.advanceTimersByTimeAsync(1000));
  expect(result.current.error).toBe(true);
  expect(result.current.data).toBe("current");
  expect(result.current.updated).not.toBeNull();

  hidden = true;
  act(() => document.dispatchEvent(new Event("visibilitychange")));
  await act(async () => vi.advanceTimersByTimeAsync(10000));
  expect(fetchMock).toHaveBeenCalledTimes(2);
  hidden = false;
  await act(async () => document.dispatchEvent(new Event("visibilitychange")));
  expect(result.current.data).toBe("updated");
  expect(result.current.error).toBe(false);
});

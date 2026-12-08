export class ApiError extends Error {
  status?: number;
  constructor(message: string, status?: number) {
    super(message);
    this.status = status;
  }
}

export async function json<T>(response: Response): Promise<T> {
  if (!response.ok) {
    let detail = "Żądanie API nie powiodło się.";
    try {
      const p = (await response.json()) as { detail?: string; title?: string };
      detail = p.detail ?? p.title ?? detail;
    } catch {
      /* safe fallback */
    }
    throw new ApiError(detail, response.status);
  }
  return response.json() as Promise<T>;
}

export async function csrf() {
  return json<{ csrf_token: string }>(
    await fetch("/api/v1/system/csrf", { credentials: "same-origin" }),
  );
}

export async function mutate<T>(
  url: string,
  key: string,
  body: unknown,
): Promise<T> {
  const token = await csrf();
  return json<T>(
    await fetch(url, {
      method: "POST",
      credentials: "same-origin",
      headers: {
        "Content-Type": "application/json",
        "Idempotency-Key": key,
        "X-CSRFToken": token.csrf_token,
      },
      body: JSON.stringify(body),
    }),
  );
}

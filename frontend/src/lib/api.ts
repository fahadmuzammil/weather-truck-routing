import type { Plan, TripInput } from "./types";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly fields: Record<string, string> = {},
  ) {
    super(message);
  }
}

export async function planTrip(trip: TripInput, signal: AbortSignal): Promise<Plan> {
  let response: Response;
  try {
    response = await fetch("/api/plan", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(trip),
      signal,
    });
  } catch (error) {
    if (signal.aborted) throw error;
    throw new ApiError("Can't reach the server. Check your connection and try again.");
  }
  const body = await response.json().catch(() => null);
  if (!response.ok || !body) {
    throw new ApiError(body?.error ?? "Something went wrong. Try again.", body?.fields);
  }
  return body as Plan;
}

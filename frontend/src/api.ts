import type { AnalystResult, Environment } from "./types";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), 90_000);
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, { headers: { "Content-Type": "application/json" }, signal: controller.signal, ...init });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw new Error("Analysis timed out after 90 seconds. Please try again.");
    throw error;
  } finally { window.clearTimeout(timeout); }
  if (!response.ok) {
    const message = await response.text();
    throw new Error(message || `Request failed with ${response.status}`);
  }
  return response.json() as Promise<T>;
}

export function getEnvironment(): Promise<Environment> {
  return request<Environment>("/api/environment");
}

export function askAnalyst(message: string, sessionId?: string): Promise<AnalystResult> {
  return request<AnalystResult>("/api/analyst/message", {
    method: "POST",
    body: JSON.stringify({ message, ...(sessionId ? { session_id: sessionId } : {}) }),
  });
}

import { replay, staticDemo } from "./replay";
export type EventRow = {
  id: string;
  title: string;
  topic: string;
  source: string;
  observed_at: string;
  sentiment: string;
  url: string | null;
};
export type Dashboard = {
  snapshot: string;
  freshness: string | null;
  total: number;
  events: EventRow[];
  topics: Record<string, number>;
  sources: Record<string, number>;
  sentiment: Record<string, number>;
  timeline: Record<string, number>;
  selected_topic: string | null;
};
export type Hit = {
  id: string;
  score: number;
  evidence: {
    title: string;
    excerpt: string;
    source: string;
    observed_at: string;
    url: string | null;
    topic: string;
  };
};
export type Answer = {
  answer: string;
  citations: Hit[];
  status: string;
  model: string;
  conversation_id: string;
};
export async function api<T>(
  path: string,
  body?: object,
  signal?: AbortSignal,
): Promise<T> {
  if (staticDemo) return (await replay(path, body)) as T;
  const response = await fetch("/api/v1/" + path, {
    signal: signal
      ? AbortSignal.any([signal, AbortSignal.timeout(65000)])
      : AbortSignal.timeout(65000),
    ...(body
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }
      : {}),
  });
  if (!response.ok) {
    const data = await response.json().catch(() => null);
    throw new Error(
      typeof data?.detail === "string"
        ? data.detail
        : "The workspace could not complete this request.",
    );
  }
  return response.json();
}
export function safeLink(value: string | null): string | undefined {
  if (!value) return;
  try {
    const url = new URL(value);
    if (["https:", "http:"].includes(url.protocol)) return url.href;
  } catch {
    return;
  }
}
export const day = (value: string) =>
  new Intl.DateTimeFormat("en", {
    month: "short",
    day: "numeric",
    timeZone: "UTC",
  }).format(new Date(value));

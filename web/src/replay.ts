import type { Answer, Dashboard, Hit } from "./api";

type Fixture = {
  dashboard: Dashboard;
  topics: Record<string, Dashboard>;
  example: { chat_response: Answer };
};
let pending: Promise<Fixture> | undefined;
export const staticDemo = import.meta.env.VITE_STATIC_DEMO === "1";

export async function replay(path: string, body?: object): Promise<unknown> {
  pending ??= fetch(import.meta.env.BASE_URL + "demo.json")
    .then((response) => {
      if (!response.ok) throw new Error("Replay fixture unavailable.");
      return response.json();
    })
    .catch((error) => {
      pending = undefined;
      throw error;
    });
  const data = await pending;
  const url = new URL(path, "https://demo.invalid/");
  if (url.pathname === "/dashboard") {
    const topic = url.searchParams.get("topic");
    return topic ? data.topics[topic] : data.dashboard;
  }
  if (url.pathname === "/system/health") return { status: "ready" };
  if (url.pathname === "/search/hybrid") {
    const value = body as { query: string };
    const words = value.query.toLowerCase().match(/[a-z0-9]+/g) ?? [];
    const unique = new Map<string, Hit>();
    for (const row of data.dashboard.events) {
      const count = words.filter((word) =>
        row.title.toLowerCase().includes(word),
      ).length;
      if (count && !unique.has(row.title))
        unique.set(row.title, {
          id: row.id,
          score: count,
          evidence: { ...row, excerpt: "" },
        });
    }
    return [...unique.values()].sort((a, b) => b.score - a.score).slice(0, 6);
  }
  throw new Error(
    "This operation is available in the local engineering edition.",
  );
}
export async function recordedAnswer(): Promise<Answer> {
  await replay("system/health");
  return (await pending!).example.chat_response;
}

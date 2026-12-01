import { createRoot } from "react-dom/client";
import {
  useEffect,
  useRef,
  useState,
  type FormEvent,
  type ReactNode,
} from "react";
import {
  Activity,
  CheckCircle2,
  FlaskConical,
  ArrowDownRight,
  ArrowRight,
  AudioLines,
  BarChart3,
  CircleHelp,
  Database,
  FileText,
  GitBranch,
  Globe2,
  LayoutDashboard,
  List,
  Moon,
  Radio,
  Search,
  ShieldCheck,
  Sparkles,
  Sun,
  TrendingUp,
} from "lucide-react";
import gsap from "gsap";
import { useGSAP } from "@gsap/react";
import {
  api,
  day,
  safeLink,
  type Dashboard,
  type Answer,
  type Hit,
  type EventRow,
} from "./api";
import { recordedAnswer, staticDemo } from "./replay";
import "./style.css";

gsap.registerPlugin(useGSAP);
const routes = [
  ["overview", "Overview", LayoutDashboard],
  ["feed", "Event feed", Radio],
  ["topics", "Topics", TrendingUp],
  ["sentiment", "Sentiment", BarChart3],
  ["search", "Semantic explorer", Search],
  ["copilot", "Lens AI", Sparkles],
  ["reports", "Reports", FileText],
  ["sources", "Sources", Database],
  ["pipeline", "Pipeline", GitBranch],
  ["quality", "Data quality", CheckCircle2],
  ["models", "Model lab", FlaskConical],
] as const;
type Page = (typeof routes)[number][0];
const topicColors = ["#246bf5", "#8b5cf6", "#14b8a6", "#f59e0b", "#ec6694"];
const fmt = new Intl.NumberFormat("en");
function Logo() {
  return (
    <span className="brand">
      <img
        src={import.meta.env.BASE_URL + "lens.svg"}
        alt=""
        width="33"
        height="33"
      />
      Live<span>Lens</span>
    </span>
  );
}
function Panel({
  title,
  sub,
  children,
  action,
}: {
  title: string;
  sub?: string;
  children: ReactNode;
  action?: ReactNode;
}) {
  return (
    <section className="panel">
      <div className="panel-heading">
        <div>
          <h2>{title}</h2>
          {sub && <p>{sub}</p>}
        </div>
        {action}
      </div>
      {children}
    </section>
  );
}
function Pill({ children }: { children: ReactNode }) {
  return (
    <span className="pill">
      <i />
      {children}
    </span>
  );
}
function Volume({ timeline }: { timeline: Record<string, number> }) {
  const data = Object.entries(timeline).slice(-14),
    max = Math.max(4, ...data.map(([, v]) => v));
  const coords = data.map(([, v], i) => [
    48 + (i * 550) / Math.max(1, data.length - 1),
    174 - (v * 140) / max,
  ]);
  const path = coords
    .map(([x, y], i) => (i ? "L" : "M") + x + " " + y)
    .join(" ");
  return (
    <svg
      className="chart"
      viewBox="0 0 620 208"
      role="img"
      aria-label={
        "Daily event volume: " +
        data.map(([d, v]) => day(d) + " " + v).join(", ")
      }
    >
      <defs>
        <linearGradient id="chart-fill" x2="0" y2="1">
          <stop stopColor="#2e72ff" stopOpacity=".23" />
          <stop offset="100%" stopColor="#2e72ff" stopOpacity="0" />
        </linearGradient>
      </defs>
      {[0, 1, 2, 3, 4].map((i) => (
        <g key={i}>
          <line
            x1="48"
            x2="598"
            y1={174 - i * 35}
            y2={174 - i * 35}
            className="gridline"
          />
          <text x="34" textAnchor="end" y={178 - i * 35}>
            {Math.round((max * i) / 4)}
          </text>
        </g>
      ))}
      {coords.length > 0 && (
        <>
          <path
            d={path + " L " + coords.at(-1)![0] + " 174 L 48 174 Z"}
            fill="url(#chart-fill)"
          />
          <path
            d={path}
            stroke="#2c70f6"
            strokeWidth="3"
            fill="none"
            strokeLinejoin="round"
          />
          {coords.map(([x, y], i) => (
            <g key={data[i][0]}>
              <circle cx={x} cy={y} r="4" fill="#2c70f6">
                <title>
                  {day(data[i][0])}: {data[i][1]} events
                </title>
              </circle>
              {(data.length < 9 || i % 2 === 0) && (
                <text x={x} textAnchor="middle" y="198">
                  {day(data[i][0])}
                </text>
              )}
            </g>
          ))}
        </>
      )}
    </svg>
  );
}
function TopicList({
  data,
  select,
}: {
  data: Dashboard;
  select: (topic: string) => void;
}) {
  return (
    <div className="topic-list">
      {Object.entries(data.topics).map(([name, count], i) => (
        <button key={name} onClick={() => select(name)}>
          <span className="topic-icon" style={{ color: topicColors[i % 5] }}>
            <TrendingUp size={16} />
          </span>
          <span>
            {name}
            <small>
              {Math.round((count / Math.max(1, data.total)) * 100)}% of events
            </small>
          </span>
          <strong>{count}</strong>
          <ArrowDownRight size={14} />
        </button>
      ))}
    </div>
  );
}
function CompareTopics({ data }: { data: Dashboard }) {
  const choices = Object.keys(data.topics);
  const [first, setFirst] = useState("");
  const [second, setSecond] = useState("");
  const left = choices.includes(first) ? first : choices[0];
  const right = choices.includes(second) ? second : choices[1];
  if (!left || !right) return null;
  return (
    <Panel title="Compare topics" sub="Event counts in the current snapshot">
      <div className="query-form">
        <label>
          First topic
          <select value={left} onChange={(e) => setFirst(e.target.value)}>
            {choices.map((name) => (
              <option key={name}>{name}</option>
            ))}
          </select>
        </label>
        <label>
          Second topic
          <select value={right} onChange={(e) => setSecond(e.target.value)}>
            {choices.map((name) => (
              <option key={name}>{name}</option>
            ))}
          </select>
        </label>
      </div>
      <div className="source-list" aria-live="polite">
        <div>
          <strong>{left}</strong>
          <span>{data.topics[left]} events</span>
        </div>
        <div>
          <strong>{right}</strong>
          <span>{data.topics[right]} events</span>
        </div>
      </div>
    </Panel>
  );
}
function Sentiment({ data }: { data: Dashboard }) {
  return (
    <>
      <div className="sentiment-bar" aria-hidden="true">
        {Object.entries(data.sentiment).map(([label, count]) => (
          <span key={label} className={label} style={{ flex: count }} />
        ))}
      </div>
      <div className="sentiment-values">
        {Object.entries(data.sentiment).map(([label, count]) => (
          <div key={label}>
            <i className={label} />
            <span>{label}</span>
            <strong>{count}</strong>
          </div>
        ))}
      </div>
    </>
  );
}
function Feed({ events }: { events: EventRow[] }) {
  return events.length ? (
    <div className="feed-table">
      <table>
        <thead>
          <tr>
            <th scope="col">Event</th>
            <th scope="col">Topic</th>
            <th scope="col">Sentiment</th>
            <th scope="col">Observed UTC</th>
          </tr>
        </thead>
        <tbody>
          {events.map((row) => (
            <tr key={row.id}>
              <td>
                {safeLink(row.url) ? (
                  <a href={safeLink(row.url)} target="_blank" rel="noreferrer">
                    {row.title}
                  </a>
                ) : (
                  row.title
                )}
                <small>{row.source}</small>
              </td>
              <td>{row.topic}</td>
              <td>
                <span className={"label " + row.sentiment}>
                  {row.sentiment}
                </span>
              </td>
              <td>
                {day(row.observed_at)} · {row.observed_at.slice(11, 16)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  ) : (
    <p className="empty">No events in this selection.</p>
  );
}
function Evidence({ hits }: { hits: Hit[] }) {
  return (
    <div className="evidence">
      {hits.map((hit) => (
        <article key={hit.id}>
          <small>
            {hit.evidence.topic} · {hit.evidence.source} ·{" "}
            {day(hit.evidence.observed_at)}
          </small>
          <h3>
            {safeLink(hit.evidence.url) ? (
              <a
                href={safeLink(hit.evidence.url)}
                target="_blank"
                rel="noreferrer"
              >
                {hit.evidence.title}
              </a>
            ) : (
              hit.evidence.title
            )}
          </h3>
          <p>{hit.evidence.excerpt}</p>
          <code>{hit.id}</code>
        </article>
      ))}
    </div>
  );
}
function SearchPanel({ copilot }: { copilot: boolean }) {
  const [query, setQuery] = useState(""),
    [mode, setMode] = useState("hybrid"),
    [hits, setHits] = useState<Hit[] | null>(null),
    [answer, setAnswer] = useState<Answer>(),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  async function submit(event: FormEvent) {
    event.preventDefault();
    if (busy || !query.trim()) return;
    setBusy(true);
    setError("");
    try {
      if (copilot)
        setAnswer(
          await api<Answer>("copilot/chat", {
            query,
            conversation_id: answer?.conversation_id,
            limit: 3,
          }),
        );
      else
        setHits(await api<Hit[]>("search/hybrid", { query, mode, limit: 6 }));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <Panel
      title={copilot ? "Ask Lens AI" : "Search the evidence index"}
      sub={
        copilot
          ? "Answers are linked to retrieved evidence."
          : staticDemo
            ? "Search the bundled replay titles."
            : "Search titles and excerpts across the loaded snapshot."
      }
    >
      <form className="query-form" onSubmit={submit}>
        <label className="sr" htmlFor="question">
          {copilot ? "Question" : "Search query"}
        </label>
        <input
          id="question"
          value={query}
          maxLength={1000}
          onChange={(e) => setQuery(e.target.value)}
          placeholder={
            copilot
              ? "What did the solar facility achieve?"
              : "Search for solar energy, privacy, backups…"
          }
          required
        />
        {!copilot && !staticDemo && (
          <select
            aria-label="Retrieval mode"
            value={mode}
            onChange={(e) => setMode(e.target.value)}
          >
            <option value="hybrid">Hybrid</option>
            <option value="semantic">Vector</option>
            <option value="lexical">Lexical</option>
          </select>
        )}
        <button className="primary" disabled={busy}>
          {busy ? "Working…" : copilot ? "Ask" : "Search"}
          <ArrowRight size={16} />
        </button>
      </form>
      <p role="status" className="result-status">
        {busy ? "Searching the snapshot…" : ""}
      </p>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      {copilot && answer && (
        <>
          <div className="answer">
            <small>
              {answer.status === "extractive"
                ? "Extractive response"
                : answer.model + " · " + answer.status.replaceAll("_", " ")}
            </small>
            <p>
              {answer.status === "extractive"
                ? [...new Set(answer.answer.split("\n"))].join("\n")
                : answer.answer}
            </p>
          </div>
          <h3>Evidence citations</h3>
          <Evidence hits={answer.citations} />
        </>
      )}
      {!copilot &&
        hits &&
        (hits.length ? (
          <Evidence hits={hits} />
        ) : (
          <p className="empty">No matching evidence. Try a different query.</p>
        ))}
    </Panel>
  );
}
function Recorded() {
  const [answer, setAnswer] = useState<Answer>(),
    [error, setError] = useState("");
  useEffect(() => {
    recordedAnswer()
      .then(setAnswer)
      .catch((e) => setError(e.message));
  }, []);
  return (
    <Panel
      title="Recorded Copilot example"
      sub="Previously executed on the local CPU model. Public replay does not run inference."
    >
      {error && <p role="alert">{error}</p>}
      {answer && (
        <>
          <h3>How many megawatts did solar panels supply?</h3>
          <div className="answer">
            <p>
              {answer.status === "extractive"
                ? [...new Set(answer.answer.split("\n"))].join("\n")
                : answer.answer}
            </p>
            <small>{answer.model}</small>
          </div>
          <Evidence hits={answer.citations} />
        </>
      )}
    </Panel>
  );
}
function Reports() {
  const [start, setStart] = useState("2026-01-01"),
    [end, setEnd] = useState("2026-01-08"),
    [report, setReport] = useState<{
      id: string;
      events: number;
      start: string;
      end_exclusive: string;
    }>(),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      setReport(
        await api(
          "reports/generate?" + new URLSearchParams({ start, end }),
          {},
        ),
      );
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <Panel
      title="Interval report"
      sub="Generate a snapshot-addressed report over a UTC date interval."
    >
      <form className="query-form" onSubmit={submit}>
        <label>
          From
          <input
            type="date"
            value={start}
            onChange={(e) => setStart(e.target.value)}
            required
          />
        </label>
        <label>
          Until, exclusive
          <input
            type="date"
            value={end}
            onChange={(e) => setEnd(e.target.value)}
            required
          />
        </label>
        <button className="primary" disabled={busy}>
          {busy ? "Generating…" : "Generate report"}
        </button>
      </form>
      {error && <p role="alert">{error}</p>}
      {report && (
        <div className="answer" role="status">
          <p>
            {report.events} events · {report.start} — {report.end_exclusive}
          </p>
          <a
            href={"/api/v1/reports/" + report.id}
            target="_blank"
            rel="noreferrer"
          >
            Open report JSON <span aria-hidden="true">↗</span>
          </a>
        </div>
      )}
    </Panel>
  );
}
function Landing({ enter }: { enter: () => void }) {
  const scope = useRef<HTMLElement>(null);
  useGSAP(
    () => {
      if (!matchMedia("(prefers-reduced-motion: reduce)").matches)
        gsap.from(".intro", {
          y: 16,
          opacity: 0,
          duration: 0.55,
          stagger: 0.07,
          ease: "power2.out",
          clearProps: "all",
        });
    },
    { scope },
  );
  return (
    <main className="landing" ref={scope}>
      <header>
        <Logo />
        <button className="button" onClick={enter}>
          Open workspace <ArrowRight size={16} />
        </button>
      </header>
      <div className="hero">
        <span className="hero-kicker intro">
          <AudioLines size={17} /> SOCIAL SIGNAL INTELLIGENCE
        </span>
        <h1 className="intro">
          See beyond
          <br />
          the <em>signal.</em>
        </h1>
        <p className="intro">
          Follow emerging conversations, compare social signals, and trace AI
          answers back to the evidence.
        </p>
        <button className="primary intro" onClick={enter}>
          Explore the demo <ArrowRight size={18} />
        </button>
        <div className="hero-screen intro" aria-hidden="true">
          <div className="screen-top">
            <Logo />
            <Pill>Snapshot replay</Pill>
          </div>
          <div className="hero-graphic">
            <div>
              <small>INTELLIGENCE WORKSPACE</small>
              <h2>From noise to insight.</h2>
              <div className="hero-stages">
                <span>
                  <Radio /> Collect
                </span>
                <span>
                  <Activity /> Analyze
                </span>
                <span>
                  <Sparkles /> Explain
                </span>
              </div>
            </div>
            <img
              className="hero-lens"
              src={import.meta.env.BASE_URL + "lens.svg"}
              alt=""
              width="145"
              height="145"
            />
          </div>
        </div>
        <nav className="feature-tour" aria-label="Explore LiveLens">
          <a href="#feed">
            <Radio size={20} />
            <strong>Follow the feed</strong>
            <span>Browse archived signals</span>
          </a>
          <a href="#topics">
            <TrendingUp size={20} />
            <strong>Compare topics</strong>
            <span>See what drew attention</span>
          </a>
          <a href="#search">
            <Search size={20} />
            <strong>Search evidence</strong>
            <span>Find the source records</span>
          </a>
          <a href="#copilot">
            <Sparkles size={20} />
            <strong>Open Lens AI</strong>
            <span>Inspect a cited answer</span>
          </a>
        </nav>
      </div>
    </main>
  );
}
function Quality() {
  const [quality, setQuality] = useState<{
      events: number;
      chunks: number;
      future_events: number;
      unclassified_events: number;
      pass_rate: number;
    }>(),
    [error, setError] = useState("");
  useEffect(() => {
    const c = new AbortController();
    api<typeof quality>("quality/overview", undefined, c.signal)
      .then(setQuality)
      .catch((e) => {
        if (!c.signal.aborted) setError(e.message);
      });
    return () => c.abort();
  }, []);
  return (
    <Panel
      title="Snapshot validation"
      sub="Observed event timestamps and topic coverage"
    >
      {error && <p role="alert">{error}</p>}
      {!quality && !error && <p role="status">Checking snapshot…</p>}
      {quality && (
        <div className="source-list">
          {Object.entries({
            "Events checked": quality.events,
            "Evidence chunks": quality.chunks,
            "Future events": quality.future_events,
            "Unclassified events": quality.unclassified_events,
            "Timestamp pass rate": Math.round(quality.pass_rate * 100) + "%",
          }).map(([name, value]) => (
            <div key={name}>
              <strong>{name}</strong>
              <span>{value}</span>
            </div>
          ))}
        </div>
      )}
    </Panel>
  );
}
function Models() {
  const [runs, setRuns] = useState<{ model: string; macro_f1: number }[]>(),
    [error, setError] = useState("");
  useEffect(() => {
    fetch(import.meta.env.BASE_URL + "model-evaluation.json")
      .then((r) => {
        if (!r.ok) throw new Error("Benchmark unavailable");
        return r.json();
      })
      .then(setRuns)
      .catch((e) => setError(e.message));
  }, []);
  return (
    <Panel
      title="English sentiment evaluation"
      sub="Recorded Phase 3 results on 600 held-out TweetEval examples"
    >
      {error && <p role="alert">{error}</p>}
      {runs && (
        <table>
          <thead>
            <tr>
              <th>Model</th>
              <th>Macro F1</th>
            </tr>
          </thead>
          <tbody>
            {runs.map((run) => (
              <tr key={run.model}>
                <td>{run.model}</td>
                <td>{run.macro_f1.toFixed(3)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </Panel>
  );
}
function App() {
  const readPage = (): Page | undefined =>
    routes.find(([id]) => "#" + id === location.hash)?.[0];
  const [page, setPage] = useState<Page | undefined>(readPage),
    [data, setData] = useState<Dashboard>(),
    [detail, setDetail] = useState<Dashboard>(),
    [topic, setTopic] = useState(""),
    [error, setError] = useState(""),
    [refresh, setRefresh] = useState(0),
    [dark, setDark] = useState(
      () =>
        (localStorage.getItem("livelens-theme") ??
          (matchMedia("(prefers-color-scheme: dark)").matches
            ? "dark"
            : "light")) === "dark",
    ),
    [ready, setReady] = useState<boolean>();
  const navigate = (next: Page) => {
    location.hash = next;
    setPage(next);
  };
  useEffect(() => {
    const handle = () => setPage(readPage());
    window.addEventListener("hashchange", handle);
    return () => window.removeEventListener("hashchange", handle);
  }, []);
  useEffect(() => {
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    localStorage.setItem("livelens-theme", dark ? "dark" : "light");
  }, [dark]);
  const active = Boolean(page);
  useEffect(() => {
    if (!active) return;
    const controller = new AbortController();
    setError("");
    Promise.all([
      api<Dashboard>("dashboard", undefined, controller.signal),
      api<{ status: string }>("system/health", undefined, controller.signal),
    ])
      .then(([snapshot, health]) => {
        setData(snapshot);
        setReady(health.status === "ready");
      })
      .catch((e) => {
        if (!controller.signal.aborted) {
          setError(e.message);
          setReady(false);
        }
      });
    return () => controller.abort();
  }, [active, refresh]);
  useEffect(() => {
    setDetail(undefined);
    if (page !== "topics" || !topic) return;
    const c = new AbortController();
    api<Dashboard>(
      "dashboard?" + new URLSearchParams({ topic }),
      undefined,
      c.signal,
    )
      .then(setDetail)
      .catch((e) => {
        if (!c.signal.aborted) setError(e.message);
      });
    return () => c.abort();
  }, [page, topic, refresh]);
  const select = (name: string) => {
    setTopic(name);
    navigate("topics");
  };
  if (!page) return <Landing enter={() => navigate("overview")} />;
  const header = routes.find((x) => x[0] === page)?.[1];
  return (
    <div className="workspace">
      <a
        className="skip"
        href="#main-content"
        onClick={(e) => {
          e.preventDefault();
          document.getElementById("main-content")?.focus();
        }}
      >
        Skip to content
      </a>
      <aside>
        <a className="home" href="#">
          <Logo />
        </a>
        <div className="workspace-label">
          <div className="workspace-icon">
            <Globe2 size={18} />
          </div>
          <span>
            Intelligence
            <br />
            <small>Local workspace</small>
          </span>
        </div>
        <nav aria-label="Workspace">
          <small>WORKSPACE</small>
          {routes.map(([id, label, Icon]) => (
            <a
              key={id}
              href={"#" + id}
              aria-current={page === id ? "page" : undefined}
            >
              <Icon size={18} />
              {label}
              {id === "copilot" && <i className="nav-spark" />}
            </a>
          ))}
        </nav>
        <div className="sidebar-end">
          <CircleHelp size={17} />
          <span>Guest session</span>
        </div>
      </aside>
      <div className="work-main">
        <header className="topbar">
          <div>
            Workspace <span>/</span> <strong>{header}</strong>
          </div>
          <div className="top-actions">
            <Pill>
              {ready === false
                ? "Unavailable"
                : staticDemo
                  ? "Public replay"
                  : "Snapshot workspace"}
            </Pill>
            <button
              title={dark ? "Use light theme" : "Use dark theme"}
              aria-label={dark ? "Use light theme" : "Use dark theme"}
              onClick={() => setDark(!dark)}
            >
              {dark ? <Sun size={19} /> : <Moon size={19} />}
            </button>
            <span className="avatar" title="Guest session">
              G
            </span>
          </div>
        </header>
        <main id="main-content" tabIndex={-1}>
          <div className="page-heading">
            <div>
              <div className="eyebrow">
                <span /> SIGNAL INTELLIGENCE
              </div>
              <h1>{page === "overview" ? "Intelligence overview" : header}</h1>
              <p>
                {page === "overview"
                  ? "Monitor activity, sentiment, and emerging topics in one workspace."
                  : data?.freshness
                    ? "Evidence through " + day(data.freshness) + " UTC"
                    : "Explore snapshot evidence and operational status."}
              </p>
            </div>
            <button className="button" onClick={() => setRefresh((x) => x + 1)}>
              <Activity size={16} /> Refresh snapshot
            </button>
          </div>
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
          {!data && !error && (
            <p className="empty" role="status">
              Loading workspace…
            </p>
          )}
          {data && page === "overview" && (
            <>
              <div className="stats">
                {[
                  [
                    Activity,
                    "Events observed",
                    data.total,
                    "Across this snapshot",
                  ],
                  [
                    TrendingUp,
                    "Tracked topics",
                    Object.keys(data.topics).length,
                    "Primary topic groups",
                  ],
                  [
                    Globe2,
                    "Sources represented",
                    Object.keys(data.sources).length,
                    "Sources represented",
                  ],
                  [
                    ShieldCheck,
                    "Positive sentiment",
                    Math.round(
                      ((data.sentiment.positive || 0) /
                        Math.max(1, data.total)) *
                        100,
                    ) + "%",
                    "VADER snapshot estimate",
                  ],
                ].map(([Icon, label, value, detail]) => {
                  const Metric = Icon as typeof Activity;
                  return (
                    <article className="stat" key={String(label)}>
                      <span className="stat-icon">
                        <Metric size={17} />
                      </span>
                      <small>{String(label)}</small>
                      <strong>{String(value)}</strong>
                      <p>{String(detail)}</p>
                    </article>
                  );
                })}
              </div>
              <div className="columns">
                <Panel
                  title="Signal volume"
                  sub="Events observed per day · UTC"
                  action={
                    <span className="tight">
                      <i /> Snapshot replay
                    </span>
                  }
                >
                  <Volume timeline={data.timeline} />
                </Panel>
                <Panel
                  title="Trending topics"
                  sub="Ranked by snapshot event count"
                >
                  <TopicList data={data} select={select} />
                </Panel>
              </div>
              <div className="columns minor">
                <Panel
                  title="Recent events"
                  sub="Latest records in the loaded snapshot"
                  action={
                    <button
                      className="text-button"
                      onClick={() => navigate("feed")}
                    >
                      View feed <ArrowRight size={15} />
                    </button>
                  }
                >
                  <Feed events={data.events.slice(0, 4)} />
                </Panel>
                <Panel
                  title="Sentiment mix"
                  sub="VADER estimate on archived text"
                >
                  <Sentiment data={data} />
                </Panel>
              </div>
            </>
          )}
          {data && page === "feed" && (
            <Panel
              title="Snapshot event feed"
              sub="Replay of stored evidence, newest first"
            >
              <Feed events={data.events} />
            </Panel>
          )}
          {data && page === "topics" && (
            <div className="columns">
              <Panel title="Top topics">
                <TopicList data={data} select={select} />
              </Panel>
              <Panel title={topic || "Choose a topic"}>
                {detail ? (
                  <>
                    <Volume timeline={detail.timeline} />
                    <Feed events={detail.events.slice(0, 5)} />
                  </>
                ) : (
                  <p className="empty">
                    {topic
                      ? "Loading topic…"
                      : "Select a topic to inspect its activity."}
                  </p>
                )}
              </Panel>
            </div>
          )}
          {data && page === "topics" && <CompareTopics data={data} />}
          {data && page === "sentiment" && (
            <Panel
              title="Sentiment distribution"
              sub="English VADER estimate from snapshot text"
            >
              <Sentiment data={data} />
              <Feed events={data.events} />
            </Panel>
          )}
          {page === "search" && <SearchPanel key="search" copilot={false} />}
          {page === "copilot" &&
            (staticDemo ? <Recorded /> : <SearchPanel key="copilot" copilot />)}
          {page === "quality" &&
            (staticDemo ? (
              <Panel title="Data quality">
                <p>
                  Snapshot validation is available in the local engineering
                  edition.
                </p>
              </Panel>
            ) : (
              <Quality />
            ))}
          {page === "models" && <Models />}
          {page === "reports" &&
            (staticDemo ? (
              <Panel title="Report generation">
                <p>Available in the local engineering edition.</p>
              </Panel>
            ) : (
              <Reports />
            ))}
          {data && page === "sources" && (
            <Panel
              title="Observed sources"
              sub="Source coverage in the selected snapshot"
            >
              <div className="source-list">
                {Object.entries(data.sources).map(([source, count]) => (
                  <div key={source}>
                    <Database size={19} />
                    <strong>{source}</strong>
                    <span>{fmt.format(count)} events</span>
                  </div>
                ))}
              </div>
            </Panel>
          )}
          {data && page === "pipeline" && (
            <Panel
              title="Evidence pipeline"
              sub="Processing stages and the current API health probe"
            >
              <div className="pipeline">
                {[
                  ["Bronze", "Archived events"],
                  ["Silver", "Validated facts"],
                  ["Evidence", "Versioned chunks"],
                  [
                    "Workspace",
                    staticDemo
                      ? "Static replay"
                      : ready
                        ? "API ready"
                        : "API unavailable",
                  ],
                ].map(([label, copy]) => (
                  <div key={label}>
                    <List size={20} />
                    <h3>{label}</h3>
                    <p>{copy}</p>
                  </div>
                ))}
              </div>
              <small>
                Snapshot <code>{data.snapshot.slice(0, 16)}</code>
              </small>
            </Panel>
          )}
        </main>
      </div>
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<App />);

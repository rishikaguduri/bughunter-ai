import React, { useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Activity,
  ArrowDownToLine,
  ArrowLeft,
  ArrowRight,
  ArrowUpRight,
  Bot,
  Bug,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  CircleDot,
  ClipboardCheck,
  Code2,
  Compass,
  FileText,
  GitBranch,
  GitFork as Github,
  Globe2,
  LayoutDashboard,
  LoaderCircle,
  Menu,
  Plus,
  ScanLine,
  Search,
  Settings2,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  Terminal,
  TriangleAlert,
  X,
  XCircle,
} from "lucide-react";
import "./styles.css";

type Kind = "demo" | "website" | "repository";
type Finding = {
  id: string;
  title: string;
  severity: string;
  category: string;
  url: string;
  evidence: string;
  diagnosis: string;
  recommendation: string;
  screenshot: string | null;
};
type Test = {
  id: string;
  title: string;
  category: string;
  url: string;
  status: string;
  detail: string;
  duration_ms: number;
};
type Proposal = {
  id: string;
  title: string;
  finding_id: string;
  path: string;
  diff: string;
  review: string;
  status: string;
  verification: string;
  pull_request: string;
};
type Event = { agent: string; status: string; message: string; time: string };
type Run = {
  id: string;
  kind: Kind;
  target: string;
  status: string;
  created_at: string;
  finished_at: string | null;
  progress: number;
  ai_mode: string;
  ai_warning: string;
  pages: string[];
  tests: Test[];
  findings: Finding[];
  proposals: Proposal[];
  activity: Event[];
  error: string;
  quality_score: number | null;
};
type Health = {
  status: string;
  ai_configured: boolean;
  public_demo: boolean;
  external_targets: boolean;
  repositories: boolean;
  task_mode: string;
};
type View =
  "Overview" | "Test runs" | "Findings" | "Agent activity" | "Settings";

const AGENTS = [
  ["Planner", "Testing strategy", Compass],
  ["Explorer", "Target discovery", Search],
  ["Test Engineer", "Test case generation", ClipboardCheck],
  ["Execution", "Browser & static runner", Terminal],
  ["Bug Detection", "Evidence collection", Bug],
  ["Debugger", "Root cause analysis", ScanLine],
  ["Developer", "Repair proposals", Code2],
  ["Reviewer", "Safety & correctness", ShieldCheck],
  ["Verification", "Human-gated retesting", CheckCircle2],
] as const;
const NAV = [
  ["Overview", LayoutDashboard],
  ["Test runs", Activity],
  ["Findings", Bug],
  ["Agent activity", Bot],
  ["Settings", Settings2],
] as const;
const SEVERITIES = ["critical", "high", "medium", "low"];
const date = (s: string) =>
  new Date(s).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
const displayTarget = (r: Run) =>
  r.kind === "demo"
    ? "Northstar Supply · demo"
    : r.target.replace(/^https?:\/\//, "").replace(/\/$/, "");
const active = (r: Run) =>
  r.status === "running" ||
  r.status === "queued" ||
  r.proposals.some((p) => p.status === "approved");
const iconFor = (kind: Kind) =>
  kind === "repository" ? Github : kind === "demo" ? ScanLine : Globe2;
function Status({ status }: { status: string }) {
  return (
    <span className={"status status-" + status}>
      <span />
      {status === "unverified" ? "Static checked" : status}
    </span>
  );
}
function Severity({ severity }: { severity: string }) {
  return (
    <span className={"severity sev-" + severity}>
      <span />
      {severity}
    </span>
  );
}
function Empty({
  icon: Icon = ScanLine,
  title,
  detail,
  children,
}: {
  icon?: typeof ScanLine;
  title: string;
  detail: string;
  children?: React.ReactNode;
}) {
  return (
    <div className="empty">
      <div className="empty-icon">
        <Icon size={25} />
      </div>
      <h3>{title}</h3>
      <p>{detail}</p>
      {children}
    </div>
  );
}
function App() {
  const [view, setView] = useState<View>("Overview"),
    [runs, setRuns] = useState<Run[]>([]),
    [selected, setSelected] = useState<Run | null>(null);
  const [health, setHealth] = useState<Health | null>(null),
    [token, setToken] = useState(""),
    [tokenDraft, setTokenDraft] = useState("");
  const [modal, setModal] = useState(false),
    [kind, setKind] = useState<Kind>("demo"),
    [target, setTarget] = useState(""),
    [confirmed, setConfirmed] = useState(false),
    [ai, setAi] = useState(false),
    [maxPages, setMaxPages] = useState(3);
  const [busy, setBusy] = useState(false),
    [notice, setNotice] = useState(""),
    [filter, setFilter] = useState("all"),
    [query, setQuery] = useState(""),
    [finding, setFinding] = useState<Finding | null>(null),
    [mobile, setMobile] = useState(false),
    [tab, setTab] = useState<"findings" | "tests" | "repairs">("findings");
  const [connected, setConnected] = useState(false),
    [loading, setLoading] = useState(true);
  const headers = () => ({
    "Content-Type": "application/json",
    ...(token ? { "X-Admin-Token": token } : {}),
  });
  async function request<T>(url: string, opts: RequestInit = {}): Promise<T> {
    const res = await fetch(url, {
      ...opts,
      headers: { ...headers(), ...opts.headers },
    });
    if (!res.ok) {
      let error = "Request failed (" + res.status + ").";
      try {
        const j = await res.json();
        if (typeof j.detail === "string") error = j.detail;
        else if (Array.isArray(j.detail))
          error = j.detail.map((d: { msg: string }) => d.msg).join(" ");
      } catch {}
      throw new Error(error);
    }
    return res.json() as Promise<T>;
  }
  const update = (r: Run) => {
    setRuns((prev) =>
      [r, ...prev.filter((x) => x.id !== r.id)].sort((a, b) =>
        b.created_at.localeCompare(a.created_at),
      ),
    );
    setSelected((old) => (old?.id === r.id ? r : old));
  };
  async function refresh() {
    try {
      const data = await request<Run[]>("/api/runs");
      setRuns(data);
      setConnected(true);
      setSelected((old) =>
        old ? data.find((r) => r.id === old.id) || null : null,
      );
    } catch (e) {
      setConnected(false);
      setNotice((e as Error).message);
    } finally {
      setLoading(false);
    }
  }
  useEffect(() => {
    let cancelled = false;
    fetch("/api/health")
      .then((r) => {
        if (!r.ok) throw Error();
        return r.json();
      })
      .then((h) => {
        if (!cancelled) {
          setHealth(h);
          setConnected(true);
        }
      })
      .catch(() => {
        if (!cancelled) setConnected(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);
  useEffect(() => {
    void refresh();
    const t = window.setInterval(() => void refresh(), 4000);
    return () => window.clearInterval(t);
  }, [token]);
  const runId = selected?.id;
  useEffect(() => {
    if (!runId) return;
    const ws = new WebSocket(
      (location.protocol === "https:" ? "wss:" : "ws:") +
        "//" +
        location.host +
        "/ws/runs/" +
        runId,
    );
    ws.onopen = () => ws.send(JSON.stringify({ token }));
    ws.onmessage = (e) => {
      try {
        update(JSON.parse(e.data) as Run);
      } catch {}
    };
    return () => ws.close();
  }, [runId, token]);
  const latest = selected || runs[0] || null;
  const allFindings = latest?.findings || [];
  const passed = latest?.tests.filter((t) => t.status === "passed").length || 0;
  const failed = latest?.tests.filter((t) => t.status === "failed").length || 0;
  const pending =
    latest?.proposals.filter((p) => p.status === "pending").length || 0;
  const filtered = useMemo(
    () =>
      allFindings.filter(
        (f) =>
          (filter === "all" || f.severity === filter) &&
          (!query ||
            [f.title, f.category, f.url, f.evidence]
              .join(" ")
              .toLowerCase()
              .includes(query.toLowerCase())),
      ),
    [allFindings, filter, query],
  );
  const showRun = (r: Run) => {
    setSelected(r);
    setView("Test runs");
    setTab("findings");
    setFilter("all");
    setQuery("");
    setFinding(null);
  };
  const navigate = (next: View) => {
    setView(next);
    window.scrollTo({ top: 0 });
    setMobile(false);
    setFinding(null);
    setFilter("all");
    setQuery("");
  };
  const launch = () => {
    setKind("demo");
    setTarget("");
    setConfirmed(false);
    setAi(false);
    setMaxPages(3);
    setModal(true);
  };
  async function start(e?: React.FormEvent) {
    e?.preventDefault();
    setBusy(true);
    setNotice("");
    try {
      const r = await request<Run>("/api/runs", {
        method: "POST",
        body: JSON.stringify({
          kind,
          target,
          authorized: confirmed,
          max_pages: maxPages,
          ai_opt_in: ai,
        }),
      });
      update(r);
      showRun(r);
      setModal(false);
    } catch (e) {
      setNotice((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function quickDemo() {
    setBusy(true);
    setNotice("");
    try {
      const r = await request<Run>("/api/runs", {
        method: "POST",
        body: JSON.stringify({ kind: "demo", max_pages: 3 }),
      });
      update(r);
      showRun(r);
    } catch (e) {
      setNotice((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function decision(p: Proposal, approve: boolean) {
    if (!latest) return;
    setBusy(true);
    try {
      update(
        await request<Run>(
          "/api/runs/" + latest.id + "/proposals/" + p.id + "/decision",
          { method: "POST", body: JSON.stringify({ approve }) },
        ),
      );
      setNotice(
        approve
          ? "Repair approved. Isolated verification queued."
          : "Repair rejected. No changes applied.",
      );
    } catch (e) {
      setNotice((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function publish(p: Proposal) {
    if (
      !latest ||
      !window.confirm(
        "Create a new branch and draft pull request in the approved GitHub repository? No merge will be performed.",
      )
    )
      return;
    setBusy(true);
    try {
      update(
        await request<Run>(
          "/api/runs/" + latest.id + "/proposals/" + p.id + "/pull-request",
          { method: "POST", body: JSON.stringify({ approve: true }) },
        ),
      );
      setNotice("Draft pull request created.");
    } catch (e) {
      setNotice((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function issue(f: Finding) {
    if (
      !latest ||
      !window.confirm(
        "Publish this evidence to the approved GitHub repository as a new issue?",
      )
    )
      return;
    setBusy(true);
    try {
      const result = await request<{ url: string }>(
        "/api/runs/" + latest.id + "/findings/" + f.id + "/issue",
        { method: "POST", body: JSON.stringify({ approve: true }) },
      );
      setNotice("Issue created: " + result.url);
    } catch (e) {
      setNotice((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function report() {
    if (!latest) return;
    try {
      const res = await fetch("/api/runs/" + latest.id + "/report", {
        headers: headers(),
      });
      if (!res.ok) throw Error("Report download failed.");
      const url = URL.createObjectURL(await res.blob());
      const a = document.createElement("a");
      a.href = url;
      a.download = "bughunter-" + latest.id.slice(0, 8) + ".md";
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (e) {
      setNotice((e as Error).message);
    }
  }
  function FindingTable() {
    return (
      <section className="panel">
        <div className="panel-header">
          <div>
            <h2>Detected findings</h2>
            <p>Evidence-backed defects from the selected run.</p>
          </div>
          <span className="count">{filtered.length} findings</span>
        </div>
        <div className="table-controls">
          <div className="search">
            <Search size={16} />
            <input
              aria-label="Search findings"
              placeholder="Search findings..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>
          <select
            aria-label="Filter by severity"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
          >
            <option value="all">All severities</option>
            {SEVERITIES.map((s) => (
              <option key={s} value={s}>
                {s[0].toUpperCase() + s.slice(1)}
              </option>
            ))}
          </select>
        </div>
        {filtered.length ? (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Finding</th>
                  <th>Severity</th>
                  <th>Category</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {filtered.map((f) => (
                  <tr key={f.id} onClick={() => setFinding(f)}>
                    <td>
                      <button
                        className="text-button"
                        onClick={() => setFinding(f)}
                      >
                        {f.title}
                      </button>
                      <small className="target-sub">
                        {f.url.replace("https://demo.bughunter.test", "")}
                      </small>
                    </td>
                    <td>
                      <Severity severity={f.severity} />
                    </td>
                    <td>{f.category}</td>
                    <td>
                      <ChevronRight size={17} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <Empty
            icon={ShieldCheck}
            title={
              latest && active(latest)
                ? "Collecting evidence"
                : "No matching findings"
            }
            detail="Findings will appear here as tests complete."
          />
        )}
      </section>
    );
  }
  function AgentFlow() {
    return (
      <section className="panel">
        <div className="panel-header">
          <div>
            <h2>Agent pipeline</h2>
            <p>Live workflow for the selected scan.</p>
          </div>
          <span className="count">
            {latest
              ? new Set(
                  latest.activity
                    .filter(
                      (a) => a.status === "completed" || a.status === "waiting",
                    )
                    .map((a) => a.agent),
                ).size
              : 0}
            /9 stages
          </span>
        </div>
        <div className="agent-grid">
          {AGENTS.map(([name, description, Icon], i) => {
            const ev = latest?.activity.filter((a) => a.agent === name).at(-1);
            return (
              <div
                className={"agent " + (ev ? "agent-" + ev.status : "")}
                key={name}
              >
                <div className="agent-icon">
                  <Icon size={19} />
                </div>
                <div>
                  <strong>{name}</strong>
                  <small>{description}</small>
                </div>
                <span className="agent-state" title={ev?.status || "idle"}>
                  {[
                    "completed",
                    "approved",
                    "rejected",
                    "verified",
                    "published",
                  ].includes(ev?.status || "") ? (
                    <Check size={14} />
                  ) : ev?.status === "running" ? (
                    <LoaderCircle className="spin" size={14} />
                  ) : ev?.status === "waiting" ? (
                    <CircleDot size={14} />
                  ) : (
                    <span className="agent-number">
                      {String(i + 1).padStart(2, "0")}
                    </span>
                  )}
                </span>
              </div>
            );
          })}
        </div>
      </section>
    );
  }
  function RecentRuns() {
    return (
      <section className="panel">
        <div className="panel-header">
          <div>
            <h2>Recent runs</h2>
            <p>Explore, inspect and compare test execution.</p>
          </div>
          <button className="link-button" onClick={() => navigate("Test runs")}>
            All runs <ArrowRight size={15} />
          </button>
        </div>
        {runs.length ? (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Target</th>
                  <th>Status</th>
                  <th>Findings</th>
                  <th>Started</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {runs.slice(0, 6).map((r) => {
                  const Icon = iconFor(r.kind);
                  return (
                    <tr key={r.id} onClick={() => showRun(r)}>
                      <td>
                        <div className="target-cell">
                          <span className="target-icon">
                            <Icon size={17} />
                          </span>
                          <button
                            className="text-button"
                            onClick={() => showRun(r)}
                          >
                            {displayTarget(r)}
                          </button>
                        </div>
                      </td>
                      <td>
                        <Status status={r.status} />
                      </td>
                      <td>
                        <strong>{r.findings.length}</strong>
                      </td>
                      <td>{date(r.created_at)}</td>
                      <td>
                        <ChevronRight size={17} />
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <Empty
            title={loading ? "Loading runs…" : "Your first scan awaits"}
            detail="Launch a test run to collect real browser evidence."
          />
        )}
      </section>
    );
  }
  function ActivityList() {
    return (
      <section className="panel">
        <div className="panel-header">
          <div>
            <h2>Execution activity</h2>
            <p>Step-by-step agent events as they happen.</p>
          </div>
          <span className="live-label">
            <span /> {latest && active(latest) ? "Live" : "Event log"}
          </span>
        </div>
        {latest?.activity.length ? (
          <div className="events">
            {[...latest.activity].reverse().map((ev, i) => (
              <div className="event" key={ev.time + i}>
                <div className="event-marker">
                  <Bot size={16} />
                </div>
                <div>
                  <div className="event-heading">
                    <strong>{ev.agent}</strong>
                    <Status status={ev.status} />
                  </div>
                  <p>{ev.message}</p>
                  <small>{date(ev.time)}</small>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <Empty
            icon={Bot}
            title="No agent activity yet"
            detail="Start a scan to see each agent's work and live progress."
          />
        )}
      </section>
    );
  }
  function Metrics() {
    return (
      <div className="metrics">
        <div className="metric">
          <div className="metric-label">
            <span className="metric-icon purple">
              <ShieldCheck size={18} />
            </span>{" "}
            Quality score
          </div>
          <strong>
            {latest?.quality_score == null ? "—" : latest.quality_score}
            <small>{latest?.quality_score != null ? "%" : ""}</small>
          </strong>
          <span className="metric-note">
            {latest?.quality_score == null
              ? "Awaiting test results"
              : "Passed checks / all checks"}
          </span>
          <div className="mini-bar">
            <i style={{ width: (latest?.quality_score || 0) + "%" }} />
          </div>
        </div>
        <div className="metric">
          <div className="metric-label">
            <span className="metric-icon teal">
              <ClipboardCheck size={18} />
            </span>{" "}
            Tests executed
          </div>
          <strong>{latest?.tests.length || 0}</strong>
          <span className="metric-note">
            <b className="green">{passed} passed</b> · {failed} failed
          </span>
        </div>
        <div className="metric">
          <div className="metric-label">
            <span className="metric-icon orange">
              <Bug size={18} />
            </span>{" "}
            Findings
          </div>
          <strong>{allFindings.length}</strong>
          <span className="metric-note">
            {
              allFindings.filter((f) =>
                ["high", "critical"].includes(f.severity),
              ).length
            }{" "}
            high priority
          </span>
        </div>
        <div className="metric">
          <div className="metric-label">
            <span className="metric-icon blue">
              <GitBranch size={18} />
            </span>{" "}
            Repair proposals
          </div>
          <strong>{latest?.proposals.length || 0}</strong>
          <span className="metric-note">{pending} awaiting approval</span>
        </div>
      </div>
    );
  }
  function Distribution() {
    const max = Math.max(
      1,
      ...SEVERITIES.map(
        (s) => allFindings.filter((f) => f.severity === s).length,
      ),
    );
    return (
      <section className="panel severity-panel">
        <div className="panel-header">
          <div>
            <h2>Finding severity</h2>
            <p>Risk distribution</p>
          </div>
          <SlidersHorizontal size={18} />
        </div>
        <div className="severity-chart">
          {SEVERITIES.map((s) => {
            const n = allFindings.filter((f) => f.severity === s).length;
            return (
              <div className="chart-row" key={s}>
                <div>
                  <Severity severity={s} />
                  <strong>{n}</strong>
                </div>
                <div className="chart-track">
                  <i
                    className={"bar-" + s}
                    style={{ width: (n / max) * 100 + "%" }}
                  />
                </div>
              </div>
            );
          })}
        </div>
        <div className="chart-footer">
          <span>Total findings</span>
          <strong>{allFindings.length}</strong>
        </div>
      </section>
    );
  }
  return (
    <div className="shell">
      {mobile && (
        <div className="mobile-backdrop" onClick={() => setMobile(false)} />
      )}
      <aside className={"sidebar " + (mobile ? "show" : "")}>
        <div className="brand">
          <div className="brand-mark">
            <Bug size={25} />
          </div>
          <div>
            <strong>
              BugHunter<span>AI</span>
            </strong>
            <small>Quality engineering</small>
          </div>
        </div>
        <div className="workspace-label">WORKSPACE</div>
        <nav>
          {NAV.map(([name, Icon]) => (
            <button
              className={view === name ? "nav-item nav-active" : "nav-item"}
              key={name}
              onClick={() => navigate(name)}
            >
              <Icon size={19} />
              <span>{name}</span>
              {view === name && <span className="nav-indicator" />}
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="runner">
            <div className="runner-icon">
              <ShieldCheck size={19} />
            </div>
            <div>
              <strong>Safe execution</strong>
              <small>Human approval required</small>
            </div>
          </div>
          <div className="sidebar-divider" />
          <div className="profile">
            <div className="avatar">BH</div>
            <div>
              <strong>Workspace</strong>
              <small>BugHunter AI v1.0</small>
            </div>
            <ChevronDown size={16} />
          </div>
        </div>
      </aside>
      <main className="main">
        <header className="topbar">
          <div className="breadcrumbs">
            <button
              className="icon-button hamburger"
              aria-label="Open navigation"
              onClick={() => setMobile(true)}
            >
              <Menu size={21} />
            </button>
            <span>Workspace</span>
            <ChevronRight size={15} />
            <strong>{view}</strong>
          </div>
          <div className="top-actions">
            <span
              className={"connection " + (connected ? "online" : "offline")}
            >
              <span />
              {connected ? "Engine online" : "Engine offline"}
            </span>
            <button className="primary small" onClick={launch}>
              <Plus size={17} /> New scan
            </button>
          </div>
        </header>
        <div className="content">
          {notice && (
            <div role="status" className="notice">
              <TriangleAlert size={18} />
              <span>{notice}</span>
              <button
                className="icon-button"
                aria-label="Dismiss notice"
                onClick={() => setNotice("")}
              >
                <X size={17} />
              </button>
            </div>
          )}
          {view === "Overview" && (
            <>
              <div className="page-heading">
                <div>
                  <span className="eyebrow">
                    <span className="accent-dot" /> QUALITY ENGINEERING
                  </span>
                  <h1>Test with confidence.</h1>
                  <p>
                    Monitor software quality, investigate defects and verify
                    repairs.
                  </p>
                </div>
                <button
                  className="secondary"
                  onClick={() => navigate("Agent activity")}
                >
                  <Bot size={17} /> Agent activity <ArrowRight size={15} />
                </button>
              </div>
              <section className="hero">
                <div className="hero-content">
                  <div className="hero-tag">
                    <Sparkles size={15} /> Autonomous QA workspace
                  </div>
                  <h2>
                    From discovery
                    <br />
                    to verified fixes.
                  </h2>
                  <p>
                    Launch a bounded scan. Nine specialist agents turn real test
                    evidence into actionable repair proposals.
                  </p>
                  <div className="hero-buttons">
                    <button className="hero-primary" onClick={launch}>
                      <Plus size={18} /> Start a scan <ArrowRight size={17} />
                    </button>
                    <button
                      className="hero-secondary"
                      disabled={busy || health?.public_demo === false}
                      onClick={quickDemo}
                    >
                      {busy ? (
                        <LoaderCircle className="spin" size={17} />
                      ) : (
                        <ScanLine size={17} />
                      )}{" "}
                      Run a live demo
                    </button>
                  </div>
                </div>
                <div className="hero-art" aria-hidden="true">
                  <div className="orbit orbit-one" />
                  <div className="orbit orbit-two" />
                  <div className="orbit orbit-three" />
                  <div className="art-node art-center">
                    <Bug size={46} />
                  </div>
                  <div className="art-node art-a">
                    <Compass size={24} />
                  </div>
                  <div className="art-node art-b">
                    <Code2 size={24} />
                  </div>
                  <div className="art-node art-c">
                    <ShieldCheck size={24} />
                  </div>
                  <div className="art-node art-d">
                    <Activity size={24} />
                  </div>
                  <div className="art-label">
                    <span /> Agent orchestration
                  </div>
                </div>
              </section>
              <div className="section-label">
                <h2>Run overview</h2>
                {latest && (
                  <button
                    className="link-button"
                    onClick={() => showRun(latest)}
                  >
                    Selected: {displayTarget(latest)} <ChevronRight size={15} />
                  </button>
                )}
              </div>
              {Metrics()}
              <div className="overview-grid">
                {AgentFlow()}
                {Distribution()}
              </div>
              {RecentRuns()}
            </>
          )}
          {view === "Test runs" && (
            <>
              <div className="page-heading">
                <div>
                  <span className="eyebrow">
                    <Activity size={15} /> TEST EXECUTION
                  </span>
                  <h1>Test runs</h1>
                  <p>
                    Inspect results, review proposals and export quality
                    reports.
                  </p>
                </div>
                {latest && (
                  <button className="secondary" onClick={report}>
                    <ArrowDownToLine size={17} /> Export report
                  </button>
                )}
              </div>
              {latest ? (
                <>
                  <div className="panel run-head">
                    <div className="run-top">
                      <div className="run-title">
                        <button
                          className="icon-button"
                          aria-label="Return to overview"
                          onClick={() => navigate("Overview")}
                        >
                          <ArrowLeft size={20} />
                        </button>
                        <div className="target-icon large">
                          {React.createElement(iconFor(latest.kind), {
                            size: 22,
                          })}
                        </div>
                        <div>
                          <h2>{displayTarget(latest)}</h2>
                          <p>
                            Run {latest.id.slice(0, 8)} ·{" "}
                            {date(latest.created_at)}
                          </p>
                        </div>
                      </div>
                      <Status status={latest.status} />
                    </div>
                    <div className="run-progress">
                      <div>
                        <span>{latest.activity.at(-1)?.agent || "Queued"}</span>
                        <strong>{latest.progress}%</strong>
                      </div>
                      <div className="progress-track">
                        <i style={{ width: latest.progress + "%" }} />
                      </div>
                    </div>
                    {latest.error && (
                      <div className="notice inline">
                        <TriangleAlert size={16} />
                        {latest.error}
                      </div>
                    )}
                    {latest.ai_warning && (
                      <p className="muted">{latest.ai_warning}</p>
                    )}
                    <div className="run-meta">
                      <span>
                        <Globe2 size={15} />
                        {latest.pages.length} targets inspected
                      </span>
                      <span>
                        <Bot size={15} />
                        {latest.ai_mode === "model"
                          ? "AI-assisted diagnosis"
                          : "Deterministic diagnosis"}
                      </span>
                      <span>
                        <ShieldCheck size={15} />
                        Read-only scan
                      </span>
                    </div>
                  </div>
                  {Metrics()}
                  <div className="tabs" role="tablist">
                    {(
                      [
                        ["findings", "Findings", allFindings.length],
                        ["tests", "Test cases", latest.tests.length],
                        [
                          "repairs",
                          "Repair proposals",
                          latest.proposals.length,
                        ],
                      ] as const
                    ).map(([key, label, n]) => (
                      <button
                        role="tab"
                        aria-selected={tab === key}
                        key={key}
                        className={tab === key ? "tab active-tab" : "tab"}
                        onClick={() => setTab(key)}
                      >
                        {label}
                        <span>{n}</span>
                      </button>
                    ))}
                  </div>
                  {tab === "findings" && FindingTable()}
                  {tab === "tests" && (
                    <section className="panel">
                      <div className="panel-header">
                        <div>
                          <h2>Executed test cases</h2>
                          <p>Actual observations from the runner.</p>
                        </div>
                      </div>
                      {latest.tests.length ? (
                        <div className="table-scroll">
                          <table>
                            <thead>
                              <tr>
                                <th>Test case</th>
                                <th>Result</th>
                                <th>Evidence</th>
                              </tr>
                            </thead>
                            <tbody>
                              {latest.tests.map((t) => (
                                <tr key={t.id}>
                                  <td>
                                    <strong>{t.title}</strong>
                                    <small className="target-sub">
                                      {t.url.replace(
                                        "https://demo.bughunter.test",
                                        "",
                                      )}
                                    </small>
                                  </td>
                                  <td>
                                    <Status status={t.status} />
                                  </td>
                                  <td className="evidence-cell">{t.detail}</td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      ) : (
                        <Empty
                          icon={ClipboardCheck}
                          title="No tests recorded"
                          detail="Results will appear when the execution agent completes."
                        />
                      )}
                    </section>
                  )}
                  {tab === "repairs" && (
                    <section className="panel">
                      <div className="panel-header">
                        <div>
                          <h2>Repair review queue</h2>
                          <p>
                            No changes are applied without explicit human
                            approval.
                          </p>
                        </div>
                        <ShieldCheck size={21} className="purple-text" />
                      </div>
                      {latest.proposals.length ? (
                        <div className="proposals">
                          {latest.proposals.map((p) => (
                            <article className="proposal" key={p.id}>
                              <div className="proposal-head">
                                <div>
                                  <h3>{p.title}</h3>
                                  <p>
                                    <Code2 size={14} />
                                    {p.path}
                                  </p>
                                </div>
                                <Status status={p.status} />
                              </div>
                              <pre>
                                {p.diff.split("\n").map((line, i) => (
                                  <div
                                    className={
                                      line.startsWith("+")
                                        ? "diff-add"
                                        : line.startsWith("-")
                                          ? "diff-remove"
                                          : ""
                                    }
                                    key={i}
                                  >
                                    {line || " "}
                                  </div>
                                ))}
                              </pre>
                              <p className="review-note">
                                <ShieldCheck size={17} />
                                {p.review}
                              </p>
                              {p.verification && (
                                <p className="verification-note">
                                  <CheckCircle2 size={17} />
                                  {p.verification}
                                </p>
                              )}
                              {p.status === "pending" && (
                                <div className="proposal-actions">
                                  <button
                                    className="secondary"
                                    disabled={
                                      busy ||
                                      latest.proposals.some(
                                        (x) => x.status === "approved",
                                      )
                                    }
                                    onClick={() => decision(p, false)}
                                  >
                                    <X size={16} /> Reject
                                  </button>
                                  <button
                                    className="primary"
                                    disabled={
                                      busy ||
                                      latest.proposals.some(
                                        (x) => x.status === "approved",
                                      )
                                    }
                                    onClick={() => decision(p, true)}
                                  >
                                    <Check size={16} /> Approve & retest
                                  </button>
                                </div>
                              )}
                              {p.status === "unverified" &&
                                latest.kind === "repository" && (
                                  <button
                                    className="primary"
                                    disabled={busy}
                                    onClick={() => publish(p)}
                                  >
                                    <GitBranch size={16} /> Create draft PR
                                  </button>
                                )}
                              {p.pull_request && (
                                <a
                                  href={p.pull_request}
                                  target="_blank"
                                  rel="noreferrer"
                                >
                                  Open draft pull request{" "}
                                  <ArrowUpRight size={15} />
                                </a>
                              )}
                            </article>
                          ))}
                        </div>
                      ) : (
                        <Empty
                          icon={Code2}
                          title="No repair proposals"
                          detail="Supported defects produce focused changes for review; other issues include guidance."
                        />
                      )}
                    </section>
                  )}
                  {ActivityList()}
                  {RecentRuns()}
                </>
              ) : (
                <section className="panel">
                  <Empty
                    title="No test runs yet"
                    detail="Start with an intentionally buggy demo or an approved target."
                  >
                    <button className="primary" onClick={launch}>
                      <Plus size={17} /> New scan
                    </button>
                  </Empty>
                </section>
              )}
            </>
          )}
          {view === "Findings" && (
            <>
              <div className="page-heading">
                <div>
                  <span className="eyebrow">
                    <Bug size={15} /> DEFECT INTELLIGENCE
                  </span>
                  <h1>Findings</h1>
                  <p>Investigate evidence, diagnosis and recommended fixes.</p>
                </div>
                {latest && (
                  <button className="secondary" onClick={report}>
                    <ArrowDownToLine size={17} /> Export report
                  </button>
                )}
              </div>
              {Metrics()}
              {FindingTable()}
            </>
          )}
          {view === "Agent activity" && (
            <>
              <div className="page-heading">
                <div>
                  <span className="eyebrow">
                    <Bot size={15} /> MULTI-AGENT SYSTEM
                  </span>
                  <h1>Agent activity</h1>
                  <p>
                    Observe orchestration and the human-in-the-loop workflow.
                  </p>
                </div>
              </div>
              {AgentFlow()}
              {ActivityList()}
            </>
          )}
          {view === "Settings" && (
            <>
              <div className="page-heading">
                <div>
                  <span className="eyebrow">
                    <Settings2 size={15} /> CONFIGURATION
                  </span>
                  <h1>Workspace settings</h1>
                  <p>
                    Manage access to authorised targets and model capabilities.
                  </p>
                </div>
              </div>
              <section className="panel settings">
                <div className="panel-header">
                  <div>
                    <h2>Engine configuration</h2>
                    <p>
                      Capabilities are controlled by the backend environment.
                    </p>
                  </div>
                </div>
                {[
                  ["Browser demo", health?.public_demo],
                  ["Authorized websites", health?.external_targets],
                  ["GitHub repositories", health?.repositories],
                  ["AI diagnosis provider", health?.ai_configured],
                ].map(([label, value]) => (
                  <div className="setting-row" key={String(label)}>
                    <strong>{label}</strong>
                    <Status status={value ? "enabled" : "disabled"} />
                  </div>
                ))}
                <div className="setting-row">
                  <strong>Task execution</strong>
                  <span>{health?.task_mode || "Unavailable"}</span>
                </div>
                <div className="settings-form">
                  <h3>Operator access</h3>
                  <p>
                    Enter the administrator token configured on your server. It
                    is kept only in this browser tab's memory, never in storage.
                  </p>
                  <label htmlFor="operator">Administrator token</label>
                  <input
                    id="operator"
                    type="password"
                    autoComplete="off"
                    value={tokenDraft}
                    onChange={(e) => setTokenDraft(e.target.value)}
                    placeholder="Enter server operator token"
                  />
                  <div className="proposal-actions">
                    <button
                      className="secondary"
                      onClick={() => {
                        setToken("");
                        setTokenDraft("");
                        setNotice("Operator token cleared.");
                      }}
                    >
                      Clear
                    </button>
                    <button
                      className="primary"
                      onClick={() => {
                        setToken(tokenDraft);
                        setTokenDraft("");
                        setNotice("Operator token updated for this tab.");
                      }}
                    >
                      Set token
                    </button>
                  </div>
                </div>
              </section>
            </>
          )}
          <footer>
            BugHunter AI <span>·</span> Discover. Diagnose. Repair. Verify.
          </footer>
        </div>
      </main>
      {modal && (
        <div className="overlay" onClick={() => !busy && setModal(false)}>
          <section
            className="modal"
            role="dialog"
            aria-modal="true"
            aria-label="New scan"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="modal-top">
              <div>
                <div className="modal-icon">
                  <ScanLine size={25} />
                </div>
                <h2>Start a new scan</h2>
                <p>Choose an approved testing target.</p>
              </div>
              <button
                className="icon-button"
                aria-label="Close dialog"
                onClick={() => setModal(false)}
                disabled={busy}
              >
                <X size={22} />
              </button>
            </div>
            <form onSubmit={start}>
              <div className="kind-picker">
                {(
                  [
                    ["demo", "Live demo", ScanLine],
                    ["website", "Website", Globe2],
                    ["repository", "GitHub", Github],
                  ] as const
                ).map(([k, l, Icon]) => (
                  <button
                    type="button"
                    key={k}
                    disabled={
                      k === "demo"
                        ? health?.public_demo === false && !token
                        : k === "website"
                          ? !health?.external_targets
                          : !health?.repositories
                    }
                    onClick={() => {
                      setKind(k);
                      setTarget("");
                      setConfirmed(false);
                    }}
                    className={kind === k ? "kind selected-kind" : "kind"}
                  >
                    <Icon size={22} />
                    {l}
                  </button>
                ))}
              </div>
              {kind === "demo" ? (
                <div className="info-box">
                  <Sparkles size={20} />
                  <div>
                    <strong>Northstar Supply fixture</strong>
                    <p>
                      Run real browser checks against a built-in store with
                      intentional defects. No external services required.
                    </p>
                  </div>
                </div>
              ) : (
                <>
                  <label htmlFor="target">
                    {kind === "website"
                      ? "Website URL"
                      : "Repository URL or owner/repository"}
                  </label>
                  <input
                    id="target"
                    value={target}
                    onChange={(e) => setTarget(e.target.value)}
                    required
                    placeholder={
                      kind === "website"
                        ? "https://example.com"
                        : "owner/repository"
                    }
                  />
                  <label className="check-label">
                    <input
                      type="checkbox"
                      checked={confirmed}
                      onChange={(e) => setConfirmed(e.target.checked)}
                      required
                    />{" "}
                    I own this target or have explicit permission to test it.
                  </label>
                  {!token && (
                    <p className="warning">
                      Set your operator token in Settings first.
                    </p>
                  )}
                </>
              )}
              {kind !== "repository" && (
                <div className="field-row">
                  <label htmlFor="pages">Maximum pages</label>
                  <select
                    id="pages"
                    value={maxPages}
                    onChange={(e) => setMaxPages(Number(e.target.value))}
                  >
                    {[1, 2, 3, 4, 5].map((n) => (
                      <option key={n}>{n}</option>
                    ))}
                  </select>
                </div>
              )}
              {health?.ai_configured && token && (
                <label className="check-label">
                  <input
                    type="checkbox"
                    checked={ai}
                    onChange={(e) => setAi(e.target.checked)}
                  />{" "}
                  Send limited finding evidence to the configured AI provider
                  for diagnosis.
                </label>
              )}
              <div className="modal-footer">
                <button
                  type="button"
                  className="secondary"
                  onClick={() => setModal(false)}
                  disabled={busy}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="primary"
                  disabled={
                    busy ||
                    (kind !== "demo" && (!token || !confirmed || !target))
                  }
                >
                  {busy ? (
                    <LoaderCircle className="spin" size={17} />
                  ) : (
                    <ScanLine size={18} />
                  )}{" "}
                  Launch scan
                </button>
              </div>
            </form>
          </section>
        </div>
      )}
      {finding && (
        <div
          className="overlay drawer-overlay"
          onClick={() => setFinding(null)}
        >
          <aside
            className="drawer"
            role="dialog"
            aria-modal="true"
            aria-label="Finding details"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="drawer-top">
              <span className="eyebrow">FINDING DETAILS</span>
              <button
                className="icon-button"
                aria-label="Close details"
                onClick={() => setFinding(null)}
              >
                <X size={22} />
              </button>
            </div>
            <Severity severity={finding.severity} />
            <h2>{finding.title}</h2>
            <p className="drawer-url">{finding.url}</p>
            <div className="detail-block">
              <h3>Execution evidence</h3>
              <p>{finding.evidence}</p>
            </div>
            {finding.screenshot && (
              <div className="detail-block">
                <h3>Captured screenshot</h3>
                <img
                  className="screenshot"
                  src={finding.screenshot}
                  alt="Screenshot captured during the browser run"
                />
              </div>
            )}
            <div className="detail-block">
              <h3>Root cause analysis</h3>
              <p>{finding.diagnosis || "Diagnosis pending."}</p>
            </div>
            <div className="detail-block">
              <h3>Recommended repair</h3>
              <p>{finding.recommendation || "Recommendation pending."}</p>
            </div>
            {latest?.proposals.some((p) => p.finding_id === finding.id) && (
              <button
                className="primary"
                onClick={() => {
                  setFinding(null);
                  setView("Test runs");
                  setTab("repairs");
                }}
              >
                View repair proposal <ArrowRight size={17} />
              </button>
            )}
            {latest?.kind === "repository" && token && (
              <button
                className="secondary"
                disabled={busy}
                onClick={() => issue(finding)}
              >
                <Github size={17} /> Create GitHub issue
              </button>
            )}
          </aside>
        </div>
      )}
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<App />);

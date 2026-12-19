import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Activity,
  AlertTriangle,
  BarChart3,
  CheckCircle2,
  ChevronRight,
  FileImage,
  FileText,
  Fingerprint,
  Globe2,
  HeartPulse,
  Image,
  Layers3,
  LockKeyhole,
  Mail,
  Menu,
  MessageSquareText,
  Mic,
  MonitorCog,
  Play,
  QrCode,
  Radio,
  RefreshCw,
  ScanLine,
  Search,
  Settings as SettingsIcon,
  Shield,
  ShieldAlert,
  Smartphone,
  Upload,
  Wifi,
  X,
} from "lucide-react";
import { api } from "./services/api";
import "./style.css";

type Page =
  | "command"
  | "guardian"
  | "scanner"
  | "intelligence"
  | "vault"
  | "simulation"
  | "analytics"
  | "health"
  | "settings";

type Session = {
  id: string;
  caller: string;
  consent: string;
  turn: number;
  risk: number;
  peak: number;
  state: string;
  hint: string | null;
  history: Array<{
    turn: number;
    speaker: string;
    text: string;
    risk: number;
    actions: string[];
    delivered: boolean;
  }>;
  evidence: Record<
    string,
    {
      id: string;
      category: string;
      message: number;
      speaker: string;
      confidence: number;
      explanation: string;
      verification: string;
      language: string;
    }
  >;
  rsi_room: string | null;
  rsi_stage: string;
  rsi_tactics: string[];
  rsi_reason: string;
  rsi_confidence: string;
  rsi_action: string;
  rsi_takeover_status: string;
  rsi_transcript: Array<{ kind: string; answer?: string; status?: string; turn: number }>;
  semantic_consent: boolean;
  semantic_status: string;
};

type Health = {
  engine: string;
  role: string;
  profile: string;
  sessions: number;
  investigations?: { active: number; capacity_per_browser: number; external_verification: string };
  catalog_available: boolean;
  semantic_provider: {
    status: string;
    provider: string;
    model: string | null;
    requests: number;
    failures: number;
  };
  rsi: {
    module: string;
    signaling_rooms: number;
    mode: string;
    live_mobile: boolean;
    live_takeover: boolean;
  };
};

type InvestigationEvent = {
  event_id: number;
  investigation_id: string;
  timestamp: string;
  agent_name: string;
  event_type: string;
  summary: string;
  status: string;
  data: Record<string, string | number | boolean | string[]>;
};

type Investigation = {
  id: string;
  status: string;
  result?: {
    riskScore: number;
    riskLevel: string;
    riskIsHeuristic: boolean;
    evidenceCoverage: string;
    summary: string;
    findings: Array<{ category: string; severity: number; confidence: number; explanation: string }>;
    privacyCategories: string[];
    recommendations: string[];
    externalVerification: string;
    durationMs: number;
    retained: boolean;
  } | null;
  error?: string | null;
  events: InvestigationEvent[];
};

function mergeInvestigationSnapshot(previous: Investigation, snapshot: {
  id: string;
  status: string;
  result?: Investigation["result"] | null;
  error?: string | null;
}): Investigation {
  return {
    ...previous,
    status: snapshot.status,
    result: snapshot.result ?? previous.result,
    error: snapshot.error ?? undefined,
  };
}

type Observation = { kind: "conversation" | "sms" | "email"; text: string; sender?: string; subject?: string };

const NAV: Array<{ id: Page; label: string; icon: typeof Activity }> = [
  { id: "command", label: "Snoop Home", icon: Activity },
  { id: "guardian", label: "Snoop Live", icon: Radio },
  { id: "scanner", label: "Deep Sniff", icon: ScanLine },
  { id: "intelligence", label: "Public Signals", icon: Globe2 },
  { id: "vault", label: "Case Memory", icon: LockKeyhole },
  { id: "simulation", label: "Simulation Arena", icon: Layers3 },
  { id: "analytics", label: "Agent Activity", icon: BarChart3 },
  { id: "health", label: "System Health", icon: HeartPulse },
  { id: "settings", label: "Settings", icon: SettingsIcon },
];

function App() {
  const [page, setPage] = useState<Page>("command");
  const [mobileNav, setMobileNav] = useState(false);
  const [health, setHealth] = useState<Health | null>(null);
  const [sessions, setSessions] = useState<Session[]>([]);
  const [session, setSession] = useState<Session | null>(null);
  const [scenarios, setScenarios] = useState<
    Array<{ name: string; steps: unknown[]; expected_behavior: string }>
  >([]);
  const [intelligence, setIntelligence] = useState<{
    provider_status: string;
    published_count: number;
    request_count: number;
    advisories: Array<{
      advisory_id: string;
      source_name: string;
      source_url: string;
      category: string;
      title: string;
      guidance: string;
      review_status: string;
      retrieved_at: string;
      valid_until: string;
    }>;
  } | null>(null);
  const [analytics, setAnalytics] = useState<Record<string, unknown> | null>(null);
  const [incidents, setIncidents] = useState<Record<string, unknown>[]>([]);
  const [cases, setCases] = useState<Array<{ id: string; created_at: string; risk_score: number; risk_level: string; summary: string }>>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [connected, setConnected] = useState(false);
  const [investigation, setInvestigation] = useState<Investigation | null>(null);

  async function refresh() {
    const h = await api("health");
    setHealth(h);
    setSessions(await api("sessions"));
    setIntelligence(await api("intelligence"));
    setAnalytics(await api("analytics"));
    setIncidents(await api("incidents"));
    setCases(await api("cases"));
    setScenarios(await api("scenarios"));
  }

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await action();
      await refresh();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    void run(async () => {
      const h = await api("health");
      setHealth(h);
      const rows = await api("sessions");
      setSessions(rows);
      setIntelligence(await api("intelligence"));
      setAnalytics(await api("analytics"));
      setIncidents(await api("incidents"));
      setCases(await api("cases"));
      setScenarios(await api("scenarios"));
      if (investigation?.id) {
        const current = await api("investigations/" + investigation.id);
        setInvestigation((previous) => previous ? mergeInvestigationSnapshot(previous, current) : previous);
      }
      if (rows.length) setSession(await api("sessions/" + rows[0].id));
      else {
        const created = await api("sessions", "POST");
        setSession(created);
      }
    });
  }, []);

  useEffect(() => {
    if (!session) return;
    let alive = true;
    let ws: WebSocket;
    let timer = 0;
    function connect() {
      ws = new WebSocket("ws://" + location.host + "/api/ws/" + session!.id);
      ws.onopen = () => alive && setConnected(true);
      ws.onmessage = (event) => alive && setSession(JSON.parse(event.data));
      ws.onclose = () => {
        if (alive) {
          setConnected(false);
          timer = window.setTimeout(connect, 1500);
        }
      };
    }
    connect();
    return () => {
      alive = false;
      clearTimeout(timer);
      ws?.close();
    };
  }, [session?.id]);

  useEffect(() => {
    if (!investigation?.id || ["completed", "failed", "cancelled"].includes(investigation.status)) return;
    const iid = investigation.id;
    let alive = true;
    let terminalReceived = false;
    let ws: WebSocket;
    let timer = 0;
    const connect = () => {
      if (!alive) return;
      const scheme = location.protocol === "https:" ? "wss:" : "ws:";
      ws = new WebSocket(scheme + "//" + location.host + "/api/investigations/ws/" + iid);
      ws.onmessage = (message) => {
        const event = JSON.parse(message.data) as InvestigationEvent;
        if (!alive) return;
        setInvestigation((previous) => {
          if (!previous || previous.id !== iid || previous.events.some((row) => row.event_id === event.event_id)) return previous;
          const terminal = ["investigation.completed", "investigation.failed", "investigation.cancelled"].includes(event.event_type);
          return { ...previous, status: terminal ? event.event_type.split(".")[1] : "running", events: [...previous.events, event] };
        });
        if (event.event_type === "investigation.completed" || event.event_type === "investigation.failed") {
          terminalReceived = true;
          void api("investigations/" + iid).then((row) => alive && setInvestigation((previous) => previous?.id === iid ? mergeInvestigationSnapshot(previous, row) : previous));
          if (event.event_type === "investigation.completed") void api("cases").then((rows) => alive && setCases(rows));
          ws.close();
        }
      };
      ws.onclose = () => {
        if (alive && !terminalReceived) timer = window.setTimeout(connect, 1000);
      };
    };
    connect();
    return () => { alive = false; clearTimeout(timer); ws?.close(); };
  }, [investigation?.id]);

  const path = "sessions/" + session?.id;

  return (
    <div className="aegis-shell snoop-app">
      <aside className={mobileNav ? "sidebar open" : "sidebar"}>
        <div className="brand">
          <span className="brand-mark"><HoundMark /></span>
          <div>
            <strong>SNOOP DOGS</strong>
            <small>SNIFF OUT DECEPTION</small>
          </div>
          <button className="icon-button close-nav" onClick={() => setMobileNav(false)} aria-label="Close navigation">
            <X />
          </button>
        </div>
        <nav>
          {NAV.map((item) => {
            const Icon = item.icon;
            return (
              <button
                key={item.id}
                className={page === item.id ? "active" : ""}
                onClick={() => {
                  setPage(item.id);
                  setMobileNav(false);
                }}
              >
                <Icon />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>
        <div className="sidebar-status">
          <span className={connected ? "status-dot online" : "status-dot"} />
          <div>
            <small>CORE STATUS</small>
            <b>{health?.engine ?? "Connecting"}</b>
          </div>
        </div>
      </aside>

      <main>
        <header className="topbar">
          <button className="icon-button menu-button" onClick={() => setMobileNav(true)} aria-label="Open navigation">
            <Menu />
          </button>
          <div className="topbar-title">
            <span>{NAV.find((item) => item.id === page)?.label}</span>
            <small>Investigate first. Protect what matters.</small>
          </div>
          <div className="topbar-actions">
            <span className="environment"><i /> {health?.profile ?? "offline"}</span>
            <button className="icon-button" disabled={busy} onClick={() => void run(refresh)} aria-label="Refresh data">
              <RefreshCw />
            </button>
          </div>
        </header>

        {error && <div className="global-error" role="alert"><AlertTriangle /> {error}</div>}

        {page === "command" && (
          <CommandCenter
            session={session}
            health={health}
            analytics={analytics}
            incidents={incidents}
            cases={cases}
            investigation={investigation}
            busy={busy}
            onInvestigate={(observation, retain) => void run(async () => {
              const started = await api("investigations", "POST", {
                request: { ...observation, voice_consent: false }, retain,
              });
              setInvestigation({ id: started.id, status: started.status, events: [] });
            })}
            onCancelInvestigation={() => investigation && void run(async () => {
              await api("investigations/" + investigation.id + "/cancel", "POST");
              setInvestigation((previous) => previous ? { ...previous, status: "cancelling" } : previous);
            })}
            onOpenPage={setPage}
          />
        )}
        {page === "guardian" && session && (
          <LiveGuardian
            session={session}
            setSession={setSession}
            busy={busy}
            run={run}
            path={path}
          />
        )}
        {page === "scanner" && (
          <SmartScanner busy={busy} run={run} />
        )}
        {page === "intelligence" && (
          <ThreatIntelligence intelligence={intelligence} />
        )}
        {page === "vault" && (
          <IncidentVault incidents={incidents} cases={cases} refresh={() => void run(refresh)} onDeleteCase={(id) => void run(async () => { await api("cases/" + id, "DELETE"); setCases(await api("cases")); setInvestigation((current) => current?.id === id ? null : current); })} />
        )}
        {page === "simulation" && (
          <SimulationLab
            session={session}
            setSession={setSession}
            scenarios={scenarios}
            busy={busy}
            run={run}
            path={path}
          />
        )}
        {page === "analytics" && (
          <Analytics analytics={analytics} refresh={() => void run(refresh)} />
        )}
        {page === "health" && (
          <SystemHealth health={health} analytics={analytics} refresh={() => void run(refresh)} />
        )}
        {page === "settings" && (
          <Settings health={health} session={session} />
        )}
      </main>
    </div>
  );
}

function PageHeader({
  eyebrow,
  title,
  description,
  action,
}: {
  eyebrow: string;
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="page-header">
      <div>
        <small>{eyebrow}</small>
        <h1>{title}</h1>
        <p>{description}</p>
      </div>
      {action}
    </div>
  );
}

function HoundMark() {
  return (
    <svg className="hound-mark" viewBox="0 0 48 48" aria-hidden="true">
      <path d="M7 8 19 13 24 10 29 13 41 8 38 25Q36 39 24 41 12 39 10 25Z" fill="currentColor" />
      <path d="m10 13 8 3-6 8ZM38 13l-8 3 6 8Z" fill="#101722" opacity=".86" />
      <path d="M16 25q3-4 7 0m2 0q4-4 7 0" fill="none" stroke="#101722" strokeWidth="2.6" strokeLinecap="round" />
      <path d="M21 31q3-3 6 0l-3 3Z" fill="#101722" />
    </svg>
  );
}

type SnoopState = "IDLE" | "LISTENING" | "ANALYZING" | "SEARCHING" | "VERIFYING" | "CORRELATING" | "WARNING" | "PROTECTING" | "COMPLETED" | "OFFLINE" | "ERROR";

function SnoopCompanion({ state, detail }: { state: SnoopState; detail: string }) {
  const [open, setOpen] = useState(false);
  return (
    <section className={`snoop-companion state-${state.toLowerCase()}`} aria-label={`Snoop status: ${state}`}>
      <button className="snoop-dog-button" onClick={() => setOpen((value) => !value)} aria-expanded={open} aria-label="Toggle Snoop status details">
        <span className="snoop-dog-art"><HoundMark /><i className="hound-eye left"/><i className="hound-eye right"/></span>
        <span className="snoop-copy"><small>SNOOP · {state}</small><strong>{detail}</strong><em>Tap to {open ? "close" : "inspect"} Snoop’s current status</em></span>
        <span className="snoop-state-dot" />
      </button>
      {open && <div className="snoop-state-detail"><b>What Snoop is doing</b><p>{detail} The current workflow is local-first; public web verification is not active for this case.</p></div>}
    </section>
  );
}

function InvestigationDesk({
  busy,
  investigation,
  onInvestigate,
  onCancel,
}: {
  busy: boolean;
  investigation: Investigation | null;
  onInvestigate: (observation: Observation, retain: boolean) => void;
  onCancel: () => void;
}) {
  const [kind, setKind] = useState<Observation["kind"]>("conversation");
  const [text, setText] = useState("");
  const [sender, setSender] = useState("");
  const [subject, setSubject] = useState("");
  const [retain, setRetain] = useState(false);
  const result = investigation?.result;
  const working = investigation?.status === "running" || investigation?.status === "cancelling";
  function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!text.trim() || working || busy) return;
    onInvestigate({ kind, text: text.trim(), ...(kind === "email" ? { sender, subject } : kind === "sms" ? { sender } : {}) }, retain);
  }
  return (
    <div className="investigation-layout">
      <article className="panel investigation-input-panel">
        <PanelTitle icon={<Search />} title="Start an investigation" />
        <p className="panel-lede">Paste fictional or user-provided content. Local analysis runs first; the message itself is never sent to public search.</p>
        <form onSubmit={submit}>
          <div className="investigation-kind" role="group" aria-label="Content type">
            {(["conversation", "sms", "email"] as const).map((value) => <button key={value} type="button" className={kind === value ? "active" : ""} onClick={() => setKind(value)}>{value === "conversation" ? "Message" : value.toUpperCase()}</button>)}
          </div>
          {kind === "email" && <div className="investigation-meta-fields"><input aria-label="Sender" value={sender} maxLength={256} onChange={(e) => setSender(e.target.value)} placeholder="Sender (optional)"/><input aria-label="Subject" value={subject} maxLength={256} onChange={(e) => setSubject(e.target.value)} placeholder="Subject (optional)"/></div>}
          {kind === "sms" && <input className="investigation-sender" aria-label="Sender" value={sender} maxLength={256} onChange={(e) => setSender(e.target.value)} placeholder="Sender (optional)"/>}
          <label className="sr-only" htmlFor="investigation-content">Content to inspect</label>
          <textarea id="investigation-content" value={text} maxLength={5000} onChange={(e) => setText(e.target.value)} placeholder="Paste a message, email, or fictional conversation…" />
          <div className="investigation-controls"><label><input type="checkbox" checked={retain} onChange={(e) => setRetain(e.target.checked)} /> Retain redacted findings in Case Memory</label><span>{text.length}/5000</span></div>
          <div className="investigation-actions"><button className="primary" type="submit" disabled={!text.trim() || busy || working}><Search /> Investigate locally</button>{working && <button className="secondary" type="button" onClick={onCancel}>Cancel</button>}</div>
        </form>
        <p className="privacy-footnote">Raw content is processed in memory and not saved in the case report. External verification is not requested by this workflow.</p>
      </article>
      <article className="panel investigation-result-panel">
        <PanelTitle icon={<Activity />} title="Investigation trail" action={investigation && <code>{investigation.id.slice(0, 10)}</code>} />
        {!investigation && <EmptyState icon={<HoundMark />} title="Snoop is ready" description="Start a local investigation to see the actual analysis steps and findings here." />}
        {investigation && <>
          <div className={`investigation-status risk-${result?.riskLevel ?? investigation.status}`}>
            <span>{result ? String(result.riskScore) : "··"}</span><div><small>{result ? `HEURISTIC · ${result.riskLevel.toUpperCase()}` : investigation.status.toUpperCase()}</small><strong>{result?.summary ?? "Local agents are working through the investigation."}</strong></div>
          </div>
          {result && <>
            <div className="investigation-facts"><span>Coverage <b>{result.evidenceCoverage.replaceAll("_", " ")}</b></span><span>Elapsed <b>{result.durationMs} ms</b></span><span>External check <b>{result.externalVerification.replaceAll("_", " ")}</b></span></div>
            {result.findings.length > 0 && <div className="investigation-findings"><h3>Evidence found</h3>{result.findings.map((finding) => <div key={finding.category}><b>{finding.category.replaceAll("_", " ")}</b><p>{finding.explanation}</p><small>Rule strength {Math.round(finding.confidence * 100)}% · heuristic, not calibrated</small></div>)}</div>}
            {result.privacyCategories.length > 0 && <p className="privacy-alert"><ShieldAlert /> Possible sensitive data was detected and excluded from the saved report: {result.privacyCategories.map((item) => item.replaceAll("_", " ")).join(", ")}.</p>}
            <div className="investigation-recommendations">{result.recommendations.map((item) => <p key={item}><CheckCircle2 /> {item}</p>)}</div>
          </>}
          {investigation.error && <p role="alert" className="privacy-alert"><AlertTriangle /> {investigation.error}</p>}
          <div className="agent-event-list" aria-live="polite">{investigation.events.map((event) => <div key={event.event_id}><span className="event-marker"/><div><small>{event.agent_name.replaceAll("_", " ")} · {event.event_type.split(".").pop()}</small><p>{event.summary}</p></div></div>)}</div>
        </>}
      </article>
    </div>
  );
}

function errorState(health: Health | null, investigation: Investigation | null, busy: boolean, session: Session | null): SnoopState {
  if (!health || health.engine.toLowerCase().includes("unavailable")) return "OFFLINE";
  if (investigation?.status === "failed") return "ERROR";
  if (busy || investigation?.status === "running" || investigation?.status === "cancelling") {
    const last = investigation?.events.at(-1)?.agent_name;
    if (last === "privacy_guardian") return "PROTECTING";
    if (last === "evidence_correlator") return "CORRELATING";
    return "ANALYZING";
  }
  if (["critical", "high", "suspicious"].includes(investigation?.result?.riskLevel ?? "")) return "WARNING";
  if (investigation?.status === "completed") return "COMPLETED";
  if (session?.consent === "active") return "LISTENING";
  return "IDLE";
}

function CommandCenter({
  session,
  health,
  analytics,
  incidents,
  cases,
  investigation,
  busy,
  onInvestigate,
  onCancelInvestigation,
  onOpenPage,
}: {
  session: Session | null;
  health: Health | null;
  analytics: Record<string, unknown> | null;
  incidents: Record<string, unknown>[];
  cases: Array<{ id: string; created_at: string; risk_score: number; risk_level: string; summary: string }>;
  investigation: Investigation | null;
  busy: boolean;
  onInvestigate: (observation: Observation, retain: boolean) => void;
  onCancelInvestigation: () => void;
  onOpenPage: (page: Page) => void;
}) {
  const risk = session?.risk ?? 0;
  const latestEvent = investigation?.events.at(-1);
  const snoopState: SnoopState = errorState(health, investigation, busy, session);
  const snoopDetail = snoopState === "IDLE" ? "Ready to inspect a message." : snoopState === "ANALYZING" ? latestEvent?.summary ?? "Running local analysis steps." : snoopState === "CORRELATING" ? "Correlating unique local findings." : snoopState === "PROTECTING" ? "Checking for possible sensitive values." : snoopState === "WARNING" ? "Review the evidence and safer next steps." : snoopState === "COMPLETED" ? "Local analysis is complete; absence of findings is not proof of safety." : snoopState === "ERROR" ? "The investigation could not finish; no safety conclusion is available." : snoopState === "OFFLINE" ? "The local engine is unavailable." : "Monitoring state is shown from the active session.";
  return (
    <div className="page">
      <PageHeader
        eyebrow="SNOOP DOGS · INVESTIGATION DESK"
        title="Find the facts. Protect the person."
        description="Start with a local review. Keep the evidence trail clear and the sensitive details private."
        action={<button className="primary" onClick={() => document.getElementById("investigation-content")?.focus()}><Search /> New investigation</button>}
      />
      <div className="snoop-home-top"><SnoopCompanion state={snoopState} detail={snoopDetail} /><div className="local-engine-tag"><span className="status-dot online"/> Local detector <b>available</b><small>External verification: not configured</small></div></div>
      <InvestigationDesk busy={busy} investigation={investigation} onInvestigate={onInvestigate} onCancel={onCancelInvestigation} />
      <div className="metric-grid">
        <MetricCard label="Current risk" value={String(risk)} suffix="/100" tone={risk >= 60 ? "danger" : risk >= 20 ? "warning" : "safe"} icon={<Shield />} />
        <MetricCard label="Active sessions" value={String((analytics?.active_sessions as number) ?? 0)} tone="cyan" icon={<Radio />} />
        <MetricCard label="Retained incidents" value={String((analytics?.retained_incidents as number) ?? incidents.length)} tone="violet" icon={<FileText />} />
        <MetricCard label="Analysis requests" value={String((analytics?.analysis_request_total as number) ?? 0)} tone="safe" icon={<Fingerprint />} />
      </div>
      <div className="dashboard-grid">
        <article className="panel">
          <PanelTitle icon={<Activity />} title="Live threat state" />
          {session ? (
            <div className="threat-summary">
              <div className={"risk-orbit " + (risk >= 60 ? "critical" : risk >= 20 ? "warning" : "safe")}>
                <strong>{risk}</strong><span>RISK</span>
              </div>
              <div>
                <small>{session.state.replaceAll("_", " ")}</small>
                <h2>{session.rsi_stage}</h2>
                <p>{session.rsi_reason}</p>
                <div className="chips">
                  {session.rsi_tactics.map((item) => <span key={item}>{item}</span>)}
                  {!session.rsi_tactics.length && <span>awaiting evidence</span>}
                </div>
              </div>
            </div>
          ) : <EmptyState icon={<Activity />} title="No active session" description="Create a session in Live Guardian." />}
        </article>
        <article className="panel">
          <PanelTitle icon={<FileText />} title="Recent case activity" />
          {cases.length ? cases.slice(0, 5).map((item) => (
            <button className="list-row" key={item.id} onClick={() => onOpenPage("vault")}>
              <span className="list-icon"><ShieldAlert /></span>
              <div><strong>{item.risk_level.replaceAll("_", " ")}</strong><small>{item.id.slice(0, 12)} · risk {item.risk_score} · {new Date(item.created_at).toLocaleDateString()}</small></div>
              <ChevronRight />
            </button>
          )) : incidents.length ? incidents.slice(0, 5).map((item) => (
            <button className="list-row" key={String(item.incident_id)} onClick={() => onOpenPage("vault")}>
              <span className="list-icon"><ShieldAlert /></span><div><strong>{String(item.classification)}</strong><small>{String(item.incident_id).slice(0, 12)} · peak {String(item.peak_risk)}</small></div><ChevronRight />
            </button>
          )) : <EmptyState icon={<CheckCircle2 />} title="No retained cases" description="Choose retention when an investigation should be saved." />}
        </article>
      </div>
    </div>
  );
}

function SmartScanner({ busy, run }: { busy: boolean; run: (action: () => Promise<void>) => Promise<void> }) {
  const [kind, setKind] = useState("conversation");
  const [text, setText] = useState("");
  const [sender, setSender] = useState("");
  const [subject, setSubject] = useState("");
  const [url, setUrl] = useState("");
  const [consent, setConsent] = useState(false);
  const [asset, setAsset] = useState<{ name: string; mime_type: string; base64: string } | null>(null);
  const [result, setResult] = useState<Record<string, unknown> | null>(null);

  const kinds = [
    ["conversation", "Text", MessageSquareText],
    ["sms", "SMS", Smartphone],
    ["email", "Email", Mail],
    ["url", "URL", Globe2],
    ["qr", "QR", QrCode],
    ["image", "Image", Image],
    ["document", "Document", FileText],
    ["voice", "Voice", Mic],
  ] as const;

  async function scan() {
    await run(async () => {
      const payload: Record<string, unknown> = { kind, text };
      if (kind === "sms") payload.sender = sender;
      if (kind === "email") {
        payload.sender = sender;
        payload.subject = subject;
      }
      if (kind === "url") payload.url = url;
      if (kind === "voice") payload.voice_consent = consent;
      if (kind === "qr") payload.text = text;
      if (["image", "document"].includes(kind) && asset) payload.asset = asset;
      const response = await api("analyze", "POST", payload);
      setResult(response);
    });
  }

  async function chooseAsset(file: File | null) {
    if (!file) {
      setAsset(null);
      return;
    }
    if (file.size > 1_048_576) {
      setAsset(null);
      throw Error("Asset exceeds the 1 MiB limit");
    }
    const data = await file.arrayBuffer();
    const bytes = new Uint8Array(data);
    let binary = "";
    bytes.forEach((byte) => { binary += String.fromCharCode(byte); });
    setAsset({ name: file.name, mime_type: file.type || "application/octet-stream", base64: btoa(binary) });
  }

  const evidence = (result?.evidence as Array<{ category: string; explanation: string; confidence: number }>) ?? [];
  return (
    <div className="page">
      <PageHeader
        eyebrow="Unified observation engine"
        title="Smart Scanner"
        description="Normalize text, messages, links, QR content, voice transcripts and bounded uploads."
      />
      <div className="scanner-tabs">
        {kinds.map(([id, label, Icon]) => (
          <button key={id} className={kind === id ? "active" : ""} onClick={() => { setKind(id); setResult(null); }}>
            <Icon /> {label}
          </button>
        ))}
      </div>
      <div className="scanner-grid">
        <article className="panel scanner-input">
          <PanelTitle icon={<Search />} title="Scan input" />
          {["sms", "email"].includes(kind) && (
            <label>Sender
              <input value={sender} maxLength={256} onChange={(event) => setSender(event.target.value)} placeholder="Sender or caller ID" />
            </label>
          )}
          {kind === "email" && (
            <label>Subject
              <input value={subject} maxLength={256} onChange={(event) => setSubject(event.target.value)} placeholder="Email subject" />
            </label>
          )}
          {kind === "url" ? (
            <label>Destination URL
              <input value={url} maxLength={2048} onChange={(event) => setUrl(event.target.value)} placeholder="https://example.com" />
            </label>
          ) : ["image", "document"].includes(kind) ? (
            <label className="upload-zone">
              <Upload />
              <strong>{asset?.name ?? "Select a bounded file"}</strong>
              <small>{kind === "image" ? "PNG, JPEG or WebP · 1 MiB max" : "Plain text or JSON · 1 MiB max"}</small>
              <input
                type="file"
                accept={kind === "image" ? "image/png,image/jpeg,image/webp" : "text/plain,application/json"}
                onChange={(event) => void chooseAsset(event.target.files?.[0] ?? null)}
              />
            </label>
          ) : (
            <label>{kind === "voice" ? "Consented transcript" : "Content"}
              <textarea
                value={text}
                maxLength={5000}
                onChange={(event) => setText(event.target.value)}
                placeholder={kind === "voice" ? "Paste or type a consented transcript…" : "Enter fictional or supplied content…"}
              />
            </label>
          )}
          {kind === "voice" && (
            <label className="toggle-row">
              <input type="checkbox" checked={consent} onChange={(event) => setConsent(event.target.checked)} />
              I confirm explicit consent for transcript analysis
            </label>
          )}
          {kind === "qr" && <p className="info-note">Decoded QR content is analyzed passively. AEGIS never opens the destination.</p>}
          <button
            className="primary scan-button"
            disabled={busy || (["conversation", "sms", "email", "qr", "voice"].includes(kind) && !text.trim()) || (kind === "url" && !url.trim()) || (["image", "document"].includes(kind) && !asset) || (kind === "voice" && !consent)}
            onClick={() => void scan()}
          >
            <ScanLine /> Analyze safely
          </button>
        </article>

        <article className="panel scanner-result">
          <PanelTitle icon={<ShieldAlert />} title="Analysis result" />
          {!result ? (
            <EmptyState icon={<ScanLine />} title="Ready for analysis" description="Choose an adapter and provide bounded input." />
          ) : (
            <div>
              <div className="result-top">
                <div className={"risk-orbit " + (Number(result.risk) >= 60 ? "critical" : Number(result.risk) >= 20 ? "warning" : "safe")}>
                  <strong>{String(result.risk)}</strong><span>RISK</span>
                </div>
                <div><small>{String(result.state).replaceAll("_", " ")}</small><h2>{String(result.kind)}</h2><p>{String(result.uncertainty)} uncertainty</p></div>
              </div>
              <div className="evidence-list">
                {evidence.map((item) => (
                  <div key={item.category}>
                    <span>{item.category}</span>
                    <p>{item.explanation}</p>
                    <small>{Math.round(item.confidence * 100)}% rule confidence</small>
                  </div>
                ))}
                {!evidence.length && <p>No verified evidence was found in this input.</p>}
              </div>
              <div className="recommendations">
                {(result.recommendations as string[]).map((item) => <p key={item}><CheckCircle2 /> {item}</p>)}
              </div>
            </div>
          )}
        </article>
      </div>
    </div>
  );
}

function MetricCard({
  label,
  value,
  suffix,
  tone,
  icon,
}: {
  label: string;
  value: string;
  suffix?: string;
  tone: "safe" | "warning" | "danger" | "cyan" | "violet";
  icon: React.ReactNode;
}) {
  return (
    <article className={"metric-card " + tone}>
      <div className="metric-icon">{icon}</div>
      <div><small>{label}</small><strong>{value}{suffix && <span>{suffix}</span>}</strong></div>
    </article>
  );
}

function PanelTitle({ icon, title, action }: { icon: React.ReactNode; title: string; action?: React.ReactNode }) {
  return (
    <div className="panel-title">
      <h2>{icon}{title}</h2>
      {action}
    </div>
  );
}

function EmptyState({ icon, title, description }: { icon: React.ReactNode; title: string; description: string }) {
  return (
    <div className="empty-state">
      <span>{icon}</span>
      <strong>{title}</strong>
      <p>{description}</p>
    </div>
  );
}

function LiveGuardian({
  session,
  setSession,
  busy,
  run,
  path,
}: {
  session: Session;
  setSession: React.Dispatch<React.SetStateAction<Session | null>>;
  busy: boolean;
  run: (action: () => Promise<void>) => Promise<void>;
  path: string;
}) {
  const [text, setText] = useState("");
  const [speaker, setSpeaker] = useState("caller");
  const [micStatus, setMicStatus] = useState("Microphone stopped");
  const [transcript, setTranscript] = useState("");
  const streamRef = useRef<MediaStream | null>(null);

  async function consent(state: string) {
    await run(async () => setSession(await api(path + "/consent", "POST", { state })));
  }

  async function send() {
    if (!text.trim()) return;
    await run(async () => {
      setSession(await api(path + "/messages", "POST", {
        number: session.turn + 1,
        speaker,
        text,
      }));
      setText("");
    });
  }

  async function startMic() {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
        video: false,
      });
      streamRef.current = stream;
      setMicStatus("Microphone active · no transcription without configured provider");
    } catch {
      setMicStatus("Permission denied or microphone unavailable");
    }
  }

  function stopMic() {
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    setMicStatus("Microphone stopped");
  }

  async function deferral(answer: "safe" | "scam" | "uncertain") {
    await run(async () => setSession(await api(path + "/rsi/deferral", "POST", { answer })));
  }

  async function takeover() {
    await run(async () => setSession(await api(path + "/rsi/takeover", "POST", { approved: true })));
  }

  async function semantic(enabled: boolean) {
    await run(async () => setSession(await api(path + "/semantic-consent", "POST", { enabled })));
  }

  return (
    <div className="page">
      <PageHeader
        eyebrow="Consent-led live operations"
        title="Live Guardian"
        description="Monitor the active fictional conversation with bounded media controls."
        action={
          <div className="consent-actions">
            {session.consent !== "active" && (
              <button className="primary" disabled={busy} onClick={() => void consent("active")}>Grant consent</button>
            )}
            {session.consent === "active" && (
              <>
                <button disabled={busy} onClick={() => void consent("paused")}>Pause</button>
                <button className="danger" disabled={busy} onClick={() => void consent("withdrawn")}>Withdraw</button>
              </>
            )}
          </div>
        }
      />
      <div className="guardian-grid">
        <article className="panel conversation-panel">
          <PanelTitle icon={<MessageSquareText />} title="Conversation timeline" />
          <div className="chat-window">
            {!session.history.length && <EmptyState icon={<MessageSquareText />} title="No turns yet" description="Grant consent, then enter a fictional caller or user message." />}
            {session.history.map((turn) => (
              <div className={"chat-turn " + turn.speaker} key={turn.turn}>
                <div className="chat-meta"><b>{turn.speaker}</b><span>TURN {turn.turn}</span>{turn.delivered === false && <em>HELD</em>}</div>
                <p>{turn.text}</p>
              </div>
            ))}
          </div>
          <div className="composer">
            <select aria-label="Speaker" value={speaker} onChange={(event) => setSpeaker(event.target.value)}>
              {session && <option value="caller">caller</option>}
              <option value="user">user</option>
            </select>
            <input
              aria-label="Fictional message"
              value={text}
              maxLength={2000}
              onChange={(event) => setText(event.target.value)}
              onKeyDown={(event) => event.key === "Enter" && void send()}
              placeholder="Enter fictional conversation text…"
            />
            <button className="send-button" disabled={busy || session.consent !== "active" || !text.trim()} onClick={() => void send()} aria-label="Send">
              <ChevronRight />
            </button>
          </div>
        </article>

        <article className="panel guardian-agent">
          <PanelTitle icon={<Fingerprint />} title="Manipulation arc" />
          <div className="guardian-risk">
            <div className={"risk-orbit " + (session.risk >= 60 ? "critical" : session.risk >= 20 ? "warning" : "safe")}><strong>{session.risk}</strong><span>RISK</span></div>
            <div>
              <small>{session.rsi_confidence} confidence</small>
              <h2>{session.rsi_stage}</h2>
              <p>{session.rsi_reason}</p>
            </div>
          </div>
          <div className="stage-line">
            {["rapport", "authority", "fear", "isolation", "extraction", "payment"].map((stage, index) => {
              const stages = ["rapport", "authority", "fear", "isolation", "extraction", "payment"];
              const state = stage === session.rsi_stage ? "current" : index < stages.indexOf(session.rsi_stage) ? "complete" : "";
              return <span className={state} key={stage}><i>{index + 1}</i><small>{stage}</small></span>;
            })}
          </div>
          <div className="chips">
            {session.rsi_tactics.map((item) => <span key={item}>{item}</span>)}
            {!session.rsi_tactics.length && <span>awaiting evidence</span>}
          </div>
          <div className="deferral-row">
            <button disabled={busy || session.consent !== "active"} onClick={() => void deferral("safe")}><CheckCircle2 /> Safe</button>
            <button disabled={busy || session.consent !== "active"} onClick={() => void deferral("uncertain")}>Uncertain</button>
            <button className="danger-outline" disabled={busy || session.consent !== "active"} onClick={() => void deferral("scam")}><ShieldAlert /> Scam</button>
          </div>
          <button
            className="takeover-button"
            disabled={busy || !session.semantic_consent || !["URGENT_ALERT", "DEFER_TO_HUMAN"].includes(session.rsi_action)}
            onClick={() => void takeover()}
          >
            Request provider takeover
          </button>
          <small className="status-line">Takeover status: {session.rsi_takeover_status}</small>
        </article>

        <article className="panel media-panel">
          <PanelTitle icon={<Mic />} title="Consent-led voice" />
          <div className="media-status"><span className={streamRef.current ? "pulse" : ""} /><b>{micStatus}</b></div>
          <textarea
            value={transcript}
            onChange={(event) => setTranscript(event.target.value)}
            maxLength={5000}
            placeholder="Optional consented transcript. No microphone audio is sent automatically."
          />
          <div className="media-controls">
            <button disabled={session.consent !== "active" || !!streamRef.current} onClick={() => void startMic()}><Mic /> Start microphone</button>
            <button disabled={!streamRef.current} onClick={stopMic}><X /> Stop</button>
          </div>
          {transcript.trim() && (
            <button
              className="secondary"
              disabled={session.consent !== "active"}
              onClick={() => void run(async () => {
                setSession(await api(path + "/messages", "POST", {
                  number: session.turn + 1,
                  speaker: "caller",
                  text: transcript,
                }));
                setTranscript("");
              })}
            >
              Analyze transcript as caller text
            </button>
          )}
          <label className="toggle-row">
            <input
              type="checkbox"
              checked={session.semantic_consent}
              onChange={(event) => void semantic(event.target.checked)}
              disabled={session.consent !== "active"}
            />
            Enable hosted semantic shadow analysis
          </label>
          <small>Status: {session.semantic_status}</small>
        </article>
      </div>
    </div>
  );
}

function ThreatIntelligence({ intelligence }: { intelligence: any }) {
  const advisories = intelligence?.advisories ?? [];
  return (
    <div className="page">
      <PageHeader
        eyebrow="Public guidance"
        title="Threat Intelligence"
        description="Reviewed advisory cache, source attribution and provider status."
      />
      <div className="metric-grid">
        <MetricCard label="Published advisories" value={String(intelligence?.published_count ?? 0)} tone="safe" icon={<Globe2 />} />
        <MetricCard label="Olostep requests" value={String(intelligence?.request_count ?? 0)} tone="cyan" icon={<Wifi />} />
        <MetricCard label="Olostep provider" value={String(intelligence?.provider_status ?? "Loading")}
          tone={String(intelligence?.provider_status ?? "").toLowerCase().includes("warning") ? "warning" : "violet"} icon={<Activity />} />
      </div>
      <article className="panel">
        <PanelTitle icon={<ShieldAlert />} title="Reviewed public advisories" />
        {advisories.length ? (
          <div className="advisory-grid">
            {advisories.map((item: any) => (
              <article className="advisory-card" key={item.advisory_id}>
                <small>{item.category.replaceAll("_", " ")}</small>
                <h3>{item.title}</h3>
                <p>{item.guidance}</p>
                <small>{item.review_status === "owner_approved" ? "Olostep refresh · owner approved" : "Curated offline seed"}</small>
                <p className="advisory-meta">Retrieved {new Date(item.retrieved_at).toLocaleDateString()} · valid until {new Date(item.valid_until).toLocaleDateString()}</p>
                <a href={item.source_url} target="_blank" rel="noreferrer">{item.source_name}<ChevronRight /></a>
              </article>
            ))}
          </div>
        ) : (
          <EmptyState icon={<Globe2 />} title="No cached advisories" description="Use the reviewed offline seed or complete an authorized owner refresh." />
        )}
      </article>
    </div>
  );
}

function IncidentVault({ incidents, cases, refresh, onDeleteCase }: {
  incidents: Record<string, unknown>[];
  cases: Array<{ id: string; created_at: string; risk_score: number; risk_level: string; summary: string }>;
  refresh: () => void;
  onDeleteCase: (id: string) => void;
}) {
  function download(item: Record<string, unknown>, name: string) {
    const blob = new Blob([JSON.stringify(item, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = name;
    anchor.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  function exportIncident(item: Record<string, unknown>) {
    download(item, "snoop-dogs-incident-" + String(item.incident_id ?? "record") + ".json");
  }
  async function exportCase(id: string) {
    const detail = await api("investigations/" + id);
    download(detail, "snoop-dogs-case-" + id + ".json");
  }
  return (
    <div className="page">
      <PageHeader
        eyebrow="Metadata-only evidence"
        title="Case Memory"
        description="Only cases explicitly retained by you appear here. Saved records contain redacted analysis metadata."
        action={<button disabled={!incidents.length && !cases.length} onClick={refresh}><RefreshCw /> Refresh</button>}
      />
      {cases.length > 0 && <>
        <h2 className="case-section-title">Retained investigations</h2>
        <div className="incident-list">{cases.map((item) => <article className="panel incident-row" key={item.id}>
          <div className="incident-icon"><ShieldAlert /></div>
          <div><small>{new Date(item.created_at).toLocaleString()} · {item.id.slice(0, 12)}</small><h3>{item.risk_level.replaceAll("_", " ")}</h3><p>Heuristic risk {item.risk_score} · {item.summary}</p></div>
          <div className="case-actions"><button onClick={() => void exportCase(item.id)}><FileText /> Export redacted JSON</button><button className="danger" onClick={() => onDeleteCase(item.id)}>Delete</button></div>
        </article>)}</div>
      </>}
      {incidents.length ? (
        <div className="incident-list">
          {incidents.map((item) => (
            <article className="panel incident-row" key={String(item.incident_id)}>
              <div className="incident-icon"><ShieldAlert /></div>
              <div>
                <small>{String(item.timestamp ?? "Local record")}</small>
                <h3>{String(item.classification)}</h3>
                <p>Peak risk {String(item.peak_risk)} · {String(item.first_warning_turn ? "warning turn " + item.first_warning_turn : "no warning")}</p>
              </div>
              <button onClick={() => exportIncident(item)}><FileText /> Export JSON</button>
            </article>
          ))}
        </div>
      ) : (
        <article className="panel"><EmptyState icon={<LockKeyhole />} title="Vault is empty" description="Generate and explicitly retain an incident in Live Guardian or the legacy API workflow." /></article>
      )}
    </div>
  );
}

function SimulationLab({
  session,
  setSession,
  scenarios,
  busy,
  run,
  path,
}: {
  session: Session | null;
  setSession: React.Dispatch<React.SetStateAction<Session | null>>;
  scenarios: Array<{ name: string; steps: unknown[]; expected_behavior: string }>;
  busy: boolean;
  run: (action: () => Promise<void>) => Promise<void>;
  path: string;
}) {
  const [selected, setSelected] = useState(0);
  const [position, setPosition] = useState(0);
  const scenario = scenarios[selected];
  async function step() {
    if (!scenario || !session) return;
    const item = (scenario.steps as any[])[position];
    if (!item) return;
    await run(async () => {
      if (item.new_caller) {
        setSession(await api("sessions", "POST"));
      } else if (item.consent) {
        setSession(await api(path + "/consent", "POST", { state: item.consent }));
      } else {
        setSession(await api(path + "/messages", "POST", {
          number: session.turn + 1,
          speaker: item.speaker,
          text: item.text,
        }));
      }
      setPosition((value) => value + 1);
    });
  }
  return (
    <div className="page">
      <PageHeader eyebrow="Controlled evaluation" title="Simulation Lab" description="Replay reviewed fictional scenarios with explicit consent and no external traffic." />
      <div className="simulation-grid">
        <article className="panel">
          <PanelTitle icon={<Layers3 />} title="Scenario library" />
          {scenarios.length ? (
            <>
              <select aria-label="Scenario" value={selected} onChange={(event) => { setSelected(+event.target.value); setPosition(0); }}>
                {scenarios.map((item, index) => <option value={index} key={item.name}>{item.name}</option>)}
              </select>
              <p>{scenario.expected_behavior}</p>
              <div className="scenario-progress"><span style={{ width: `${Math.min(100, position / Math.max(1, scenario.steps.length) * 100)}%` }} /></div>
              <small>{position}/{scenario.steps.length} steps</small>
              <button className="primary" disabled={busy || position >= scenario.steps.length || !session} onClick={() => void step()}><Play /> Execute next step</button>
            </>
          ) : (
            <EmptyState icon={<Layers3 />} title="Scenario catalog unavailable" description="Manual simulation remains available in Live Guardian." />
          )}
        </article>
        <article className="panel">
          <PanelTitle icon={<Activity />} title="Replay state" />
          {session ? (
            <div className="replay-state">
              <div className={"risk-orbit " + (session.risk >= 60 ? "critical" : session.risk >= 20 ? "warning" : "safe")}><strong>{session.risk}</strong><span>RISK</span></div>
              <div><small>{session.state}</small><h2>Turn {session.turn}</h2><p>{session.hint ?? "No protective hint active."}</p></div>
            </div>
          ) : <EmptyState icon={<Activity />} title="No replay session" description="Create a session to begin." />}
        </article>
      </div>
    </div>
  );
}

function Analytics({ analytics, refresh }: { analytics: Record<string, unknown> | null; refresh: () => void }) {
  const counts = (analytics?.analysis_requests as Record<string, number>) ?? {};
  return (
    <div className="page">
      <PageHeader
        eyebrow="Measured activity"
        title="Analytics"
        description="Live counters and no fabricated detection accuracy."
        action={<button onClick={refresh}><RefreshCw /> Refresh</button>}
      />
      <div className="metric-grid">
        <MetricCard label="Active sessions" value={String(analytics?.active_sessions ?? 0)} tone="cyan" icon={<Radio />} />
        <MetricCard label="Analysis requests" value={String(analytics?.analysis_request_total ?? 0)} tone="safe" icon={<Fingerprint />} />
        <MetricCard label="Semantic requests" value={String(analytics?.semantic_requests ?? 0)} tone="violet" icon={<Activity />} />
        <MetricCard label="Signaling rooms" value={String(analytics?.signaling_rooms ?? 0)} tone="warning" icon={<Wifi />} />
      </div>
      <article className="panel">
        <PanelTitle icon={<BarChart3 />} title="Adapter usage" />
        {Object.keys(counts).length ? (
          <div className="usage-bars">
            {Object.entries(counts).map(([kind, count]) => (
              <div key={kind}><span>{kind}</span><div><i style={{ width: `${Math.min(100, count / Math.max(1, ...Object.values(counts)) * 100)}%` }} /></div><b>{count}</b></div>
            ))}
          </div>
        ) : <EmptyState icon={<BarChart3 />} title="No adapter activity" description="Run a Smart Scanner analysis to populate measured usage." />}
      </article>
    </div>
  );
}

function SystemHealth({
  health,
  analytics,
  refresh,
}: {
  health: Health | null;
  analytics: Record<string, unknown> | null;
  refresh: () => void;
}) {
  return (
    <div className="page">
      <PageHeader
        eyebrow="Runtime services"
        title="System Health"
        description="Provider, session, storage and integration status."
        action={<button onClick={refresh}><RefreshCw /> Recheck</button>}
      />
      <div className="health-grid">
        <article className="panel">
          <PanelTitle icon={<MonitorCog />} title="Backend" />
          <StatusRow label="Engine" value={health?.engine ?? "Unknown"} />
          <StatusRow label="Profile" value={health?.profile ?? "Unknown"} />
          <StatusRow label="Role" value={health?.role ?? "Unknown"} />
          <StatusRow label="Active sessions" value={String(analytics?.active_sessions ?? health?.sessions ?? 0)} />
        </article>
        <article className="panel">
          <PanelTitle icon={<Fingerprint />} title="Semantic provider" />
          <StatusRow label="Status" value={health?.semantic_provider.status ?? "Unavailable"} />
          <StatusRow label="Provider" value={health?.semantic_provider.provider ?? "none"} />
          <StatusRow label="Requests" value={String(health?.semantic_provider.requests ?? 0)} />
          <StatusRow label="Failures" value={String(health?.semantic_provider.failures ?? 0)} />
        </article>
        <article className="panel">
          <PanelTitle icon={<Radio />} title="Reality adapter" />
          <StatusRow label="Module" value={health?.rsi?.module ?? "Unavailable"} />
          <StatusRow label="Mode" value={health?.rsi?.mode ?? "Unavailable"} />
          <StatusRow label="Signaling rooms" value={String(health?.rsi?.signaling_rooms ?? 0)} />
          <StatusRow label="Live takeover" value={health?.rsi?.live_takeover ? "Enabled" : "Disabled"} />
        </article>
      </div>
    </div>
  );
}

function StatusRow({ label, value }: { label: string; value: string }) {
  return <div className="status-row"><span>{label}</span><b>{value}</b></div>;
}

function Settings({ health, session }: { health: Health | null; session: Session | null }) {
  const [reduced, setReduced] = useState(false);
  return (
    <div className="page">
      <PageHeader eyebrow="Local controls" title="Settings" description="Privacy, provider and appearance configuration." />
      <div className="settings-grid">
        <article className="panel">
          <PanelTitle icon={<LockKeyhole />} title="Privacy" />
          <label className="toggle-row"><input type="checkbox" checked={!!session?.consent && session.consent === "active"} readOnly /> Monitoring consent is session-bound</label>
          <label className="toggle-row"><input type="checkbox" checked={!!session?.semantic_consent} readOnly /> Hosted semantic processing is opt-in</label>
          <p>Record retention remains explicit. Free-form history is masked and report export is metadata-only.</p>
        </article>
        <article className="panel">
          <PanelTitle icon={<Activity />} title="Providers" />
          <StatusRow label="Semantic" value={health?.semantic_provider.status ?? "Offline"} />
          <StatusRow label="Olostep" value="Offline/cache only unless owner-authorized" />
          <StatusRow label="Speech-to-text" value="No configured provider" />
          <p>Configure provider credentials outside the repository. Strict evaluation mode blocks external inference.</p>
        </article>
        <article className="panel">
          <PanelTitle icon={<MonitorCog />} title="Appearance" />
          <label className="toggle-row"><input type="checkbox" checked={reduced} onChange={(event) => setReduced(event.target.checked)} /> Reduce animation for this view</label>
          <p>Theme: Midnight navy · Electric cyan · Accessible status colors.</p>
        </article>
      </div>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(<App />);

import { RiskPanel } from "./components/RiskPanel";
import type {
  Session,
  Scenario,
  RecordData,
  SemanticProviderStatus,
  IntelligenceSnapshot,
} from "./types/simulation";
import { api } from "./services/api";
import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Shield,
  Activity,
  Radio,
  Layers,
  Send,
  ChevronRight,
  Play,
  Pause,
  FileText,
} from "lucide-react";
import "./style.css";

function App() {
  const [sessions, list] = useState<Session[]>([]),
    [s, set] = useState<Session | null>(null),
    [cases, library] = useState<Scenario[]>([]);
  const [idx, choose] = useState(0),
    [pos, advance] = useState(0),
    [auto, play] = useState(false),
    [msg, draft] = useState(""),
    [speaker, role] = useState("caller");
  const [rep, report] = useState<RecordData | null>(null),
    [retain, keep] = useState(false),
    [error, err] = useState(""),
    [engine, health] = useState("Connecting"),
    [busy, lock] = useState(false);
  const [evaluator, setEvaluator] = useState(false);
  const [online, connected] = useState(false);
  const [semanticProvider, setSemanticProvider] =
    useState<SemanticProviderStatus | null>(null);
  const [intelligence, setIntelligence] =
    useState<IntelligenceSnapshot | null>(null);
  const [rsiStatus, setRsiStatus] = useState("");
  const [rsiRole, setRsiRole] = useState<"sender" | "receiver">("receiver");
  const rsiSocket = useRef<WebSocket | null>(null);
  const rsiPeer = useRef<RTCPeerConnection | null>(null);
  const rsiStream = useRef<MediaStream | null>(null);
  const remoteAudio = useRef<HTMLAudioElement | null>(null);
  async function run(fn: () => Promise<void>) {
    lock(true);
    err("");
    try {
      await fn();
    } catch (e) {
      err(String(e));
      play(false);
    } finally {
      lock(false);
    }
  }
  function clear() {
    play(false);
    advance(0);
    report(null);
    draft("");
    keep(false);
  }
  async function fresh() {
    clear();
    set(await api("sessions", "POST"));
    list(await api("sessions"));
  }
  useEffect(() => {
    void run(async () => {
      library(await api("scenarios"));
      const status = await api("health");
      health(status.engine);
      setSemanticProvider(status.semantic_provider);
      setIntelligence(await api("intelligence"));
      setRsiStatus(status.rsi?.mode ?? "shadow-adaptation");
      setEvaluator(status.role === "EVALUATOR");
      if(status.role === "USER") role("user");
      if(!status.catalog_available) err("Scenario library unavailable. Manual simulation is available.");
      const rows = await api("sessions");
      list(rows);
      if (rows.length) set(await api("sessions/" + rows[0].id));
      else await fresh();
    });
  }, []);
  useEffect(() => {
    if (!s) return;
    let alive = true,
      timer = 0, attempts = 0,
      ws: WebSocket;
    function connect() {
      ws = new WebSocket("ws://" + location.host + "/api/ws/" + s!.id);
      ws.onopen = () => alive && connected(true);
      ws.onmessage = (e) => {
        if (alive) set(JSON.parse(e.data));
      };
      ws.onclose = (event) => {
        if (alive) {
          connected(false);
          if(event.code === 1008 || attempts >= 5) {
            err("Live updates unavailable. Refresh the console to reconnect.");
            return;
          }
          timer = window.setTimeout(connect, Math.min(8000, 500 * 2 ** attempts++));
        }
      };
    }
    connect();
    return () => {
      alive = false;
      connected(false);
      clearTimeout(timer);
      ws.close();
    };
  }, [s?.id]);
  useEffect(
    () => () => {
      rsiDisconnect();
    },
    [s?.id],
  );
  const path = "sessions/" + s?.id + "/";
  async function consent(state: string) {
    set(await api(path + "consent", "POST", { state }));
    report(null);
    play(false);
  }
  async function semanticConsent(enabled: boolean) {
    set(
      await api(
        path + "semantic-consent",
        "POST",
        { enabled },
      ),
    );
    play(false);
  }
  async function rsiJoin(role: "sender" | "receiver") {
    setRsiRole(role);
    const joined = await api(path + "rsi/join", "POST", { role });
    set(await api(path.slice(0, -1)));
    setRsiStatus("Requesting microphone");
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: {
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
      },
      video: false,
    });
    rsiStream.current = stream;
    const pc = new RTCPeerConnection({
      iceServers: [{ urls: "stun:stun.l.google.com:19302" }],
    });
    rsiPeer.current = pc;
    stream.getTracks().forEach((track) => pc.addTrack(track, stream));
    pc.ontrack = (event) => {
      if (remoteAudio.current) {
        remoteAudio.current.srcObject = event.streams[0];
      }
    };
    pc.oniceconnectionstatechange = () =>
      setRsiStatus(
        pc.iceConnectionState === "connected"
          ? "Peer-to-peer audio connected"
          : pc.iceConnectionState,
      );
    pc.onicecandidate = (event) => {
      if (event.candidate && rsiSocket.current?.readyState === WebSocket.OPEN) {
        rsiSocket.current.send(JSON.stringify({
          type: "ice-candidate",
          candidate: event.candidate.toJSON(),
        }));
      }
    };
    const ws = new WebSocket(
      "ws://" + location.host + "/api/rsi/ws/" + joined.room + "/" + role,
    );
    rsiSocket.current = ws;
    ws.onopen = () => setRsiStatus("Signaling connected");
    ws.onclose = () => setRsiStatus("Signaling disconnected");
    ws.onmessage = async (event) => {
      const message = JSON.parse(event.data);
      if (message.type === "peer-joined") {
        if (role === "sender" && message.role === "receiver") {
          const offer = await pc.createOffer();
          await pc.setLocalDescription(offer);
          ws.send(JSON.stringify({
            type: "offer",
            sdp: offer.sdp,
          }));
        }
        return;
      }
      if (message.type === "offer" && role === "receiver" && message.sdp) {
        await pc.setRemoteDescription({ type: "offer", sdp: message.sdp });
        const answer = await pc.createAnswer();
        await pc.setLocalDescription(answer);
        ws.send(JSON.stringify({
          type: "answer",
          sdp: answer.sdp,
        }));
      } else if (message.type === "answer" && role === "sender" && message.sdp) {
        await pc.setRemoteDescription({ type: "answer", sdp: message.sdp });
      } else if (message.type === "ice-candidate" && message.candidate) {
        await pc.addIceCandidate(message.candidate);
      }
    };
  }
  function rsiDisconnect() {
    rsiSocket.current?.close();
    rsiSocket.current = null;
    rsiPeer.current?.close();
    rsiPeer.current = null;
    rsiStream.current?.getTracks().forEach((track) => track.stop());
    rsiStream.current = null;
    setRsiStatus("Disconnected");
  }
  async function rsiDeferral(answer: "safe" | "scam" | "uncertain") {
    set(await api(path + "rsi/deferral", "POST", { answer }));
  }
  async function rsiTakeover() {
    set(await api(path + "rsi/takeover", "POST", { approved: true }));
  }
  async function send(who: string, text: string) {
    set(
      await api(path + "messages", "POST", {
        number: s!.turn + 1,
        speaker: who,
        text,
      }),
    );
    report(null);
  }
  async function step() {
    const item = cases[idx].steps[pos];
    if ("new_caller" in item) await fresh();
    else if ("consent" in item) await consent(item.consent);
    else await send(item.speaker, item.text);
    advance(pos + 1);
    if (pos + 1 >= cases[idx].steps.length) play(false);
  }
  const active = s?.consent === "active",
    scenario = cases[idx],
    done = !scenario || pos >= scenario.steps.length;
  useEffect(() => {
    if (auto && !busy && active && !done) {
      const t = setTimeout(() => void run(step), 1100);
      return () => clearTimeout(t);
    }
  }, [auto, busy, active, done, pos, s?.turn]);
  function download() {
    const url = URL.createObjectURL(
      new Blob([JSON.stringify(rep, null, 2)], { type: "application/json" }),
    );
    const a = document.createElement("a");
    a.href = url;
    a.download = "aegis-incident.json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  return (
    <main>
      <header>
        <strong>
          <Shield /> AEGIS
        </strong>
        <span>Simulation workspace</span>
        <small>
          <i style={{ background: online ? "#60e1c3" : "#aaa" }} />
          {online ? "Live connection" : "Disconnected"}
        </small>
      </header>
      <section className="intro">
        <div>
          <label>DEFENSIVE OPERATIONS</label>
          <h1>Simulation console</h1>
        </div>
        <div className="engine">
          <Activity size={16} />
          {s?.state === "PROTECTION_UNAVAILABLE" ? "Protection unavailable" : engine}
        </div>
      </section>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {s && (
        <fieldset disabled={busy}>
          <div className="bar">
            <Layers size={17} />
            <select
              aria-label="Caller session"
              value={s.id}
              onChange={(e) =>
                void run(async () => {
                  clear();
                  set(await api("sessions/" + e.target.value));
                })
              }
            >
              {sessions.map((x) => (
                <option key={x.id} value={x.id}>
                  {x.caller}
                </option>
              ))}
            </select>
            <code>{s.order}</code>
            <button onClick={() => void run(fresh)}>New session</button>
            <button
              onClick={() =>
                void run(async () => {
                  await api("sessions/" + s.id, "DELETE");
                  await fresh();
                })
              }
            >
              Reset session
            </button>
            <button
              onClick={() =>
                void run(async () => {
                  await api("sessions/" + s.id, "DELETE");
                  clear();
                  const rows = await api("sessions");
                  list(rows);
                  set(rows.length ? await api("sessions/" + rows[0].id) : null);
                })
              }
            >
              Delete
            </button>
          </div>
          <div className="grid">
            <article>
              <h2>
                <Radio /> Live conversation
              </h2>
              <div className="consent">
                <b>Monitoring · {s.consent}</b>
                {s.consent !== "withdrawn" && (
                  <>
                    <button
                      onClick={() =>
                        void run(() => consent(active ? "paused" : "active"))
                      }
                    >
                      {active
                        ? "Pause"
                        : s.consent === "paused"
                          ? "Resume"
                          : "Grant consent"}
                    </button>
                    <button
                      onClick={() => void run(() => consent("withdrawn"))}
                    >
                      Withdraw
                    </button>
                  </>
                )}
              </div>
              {s.history.at(-1)?.actions.some((a) => a.includes("WARNING")) && (
                <p role="status" className="error">
                  {s.state === "CRITICAL"
                    ? "Consider ending this session. "
                    : ""}
                  Verify the request independently before sharing information or
                  making a payment.
                </p>
              )}
              <div className="chat">
                {!s.history.length && (
                  <p>
                    Grant monitoring consent, then send a fictional message or
                    step through a scenario.
                  </p>
                )}
                {s.history.map((t) => (
                  <div key={t.turn} className={"bubble " + t.speaker}>
                    <label>
                      {t.speaker} · TURN {t.turn}
                      {!t.delivered && " · HELD"}
                    </label>
                    {t.text}
                  </div>
                ))}
              </div>
              {s.history.at(-1)?.delivered === false && (
                <p className="error">
                  Reply held before delivery. Confirm a replacement to continue
                  without disclosing the value.{" "}
                  <button
                    disabled={!active}
                    onClick={() =>
                      void run(() =>
                        send("user", "I will verify independently."),
                      )
                    }
                  >
                    Send “I will verify independently.”
                  </button>
                </p>
              )}
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  void run(async () => {
                    await send(speaker, msg);
                    draft("");
                  });
                }}
              >
                <select
                  aria-label="Speaker"
                  value={speaker}
                  onChange={(e) => role(e.target.value)}
                >
                  {evaluator && <option>caller</option>}
                  <option>user</option>
                </select>
                <input
                  aria-label="Fictional message"
                  placeholder="Fictional message…"
                  maxLength={2000}
                  value={msg}
                  onChange={(e) => draft(e.target.value)}
                />
                <button
                  disabled={!active || !msg.trim() || auto}
                  aria-label="Send"
                >
                  <Send size={16} />
                </button>
              </form>
            </article>
            <RiskPanel session={s} />
            <article>
              <h2>
                <Activity /> Semantic analysis · shadow
              </h2>
              <p>
                Provider: {semanticProvider?.status ?? "Status unavailable"} ·
                mode: shadow (cannot change delivery decisions)
              </p>
              <p>
                Optional analysis sends minimized, redacted fictional turns to
                the configured provider only after separate consent. It is
                disabled in evaluation profile.
              </p>
              <label>
                <input
                  type="checkbox"
                  checked={s.semantic_consent}
                  disabled={
                    !evaluator ||
                    !active ||
                    !semanticProvider?.enabled ||
                    busy
                  }
                  onChange={(event) =>
                    void run(() => semanticConsent(event.target.checked))
                  }
                />{" "}
                Allow optional semantic analysis for this session
              </label>
              <p role="status">{s.semantic_status}</p>
              {s.semantic_assessment && s.semantic_shadow && (
                <div>
                  <p>
                    <b>Intent:</b> {s.semantic_assessment.intent} ·{" "}
                    <b>uncertainty:</b> {s.semantic_assessment.uncertainty}
                  </p>
                  <p>
                    <b>Requested action:</b>{" "}
                    {s.semantic_assessment.requested_action} ·{" "}
                    <b>information:</b>{" "}
                    {s.semantic_assessment.requested_information.join(", ") ||
                      "none identified"}
                  </p>
                  <p>
                    <b>Category:</b> {s.semantic_assessment.risk_category} ·{" "}
                    <b>suggestion:</b>{" "}
                    {s.semantic_shadow.suggested_action}
                  </p>
                  <p>
                    Evidence turns:{" "}
                    {s.semantic_shadow.supporting_turn_ids.join(", ") ||
                      "none"}
                    {s.semantic_shadow.counterevidence_turn_ids.length > 0 &&
                      ` · counterevidence turns: ${s.semantic_shadow.counterevidence_turn_ids.join(", ")}`}
                  </p>
                  <p>
                    Effective action remains deterministic:{" "}
                    {s.semantic_shadow.effective_action}
                  </p>
                </div>
              )}
              {semanticProvider && (
                <small>
                  Provider requests {semanticProvider.requests} · tokens{" "}
                  {semanticProvider.input_tokens}/
                  {semanticProvider.output_tokens} · estimated cost{" "}
                  {semanticProvider.estimated_cost_usd === null
                    ? "unavailable"
                    : `$${semanticProvider.estimated_cost_usd}`}
                </small>
              )}
            </article>
            <article>
              <h2>
                <Layers /> Public advisory intelligence
              </h2>
              <p>
                {intelligence?.provider_status ?? "Advisory status unavailable"}
                {" · "}
                {intelligence?.published_count ?? 0} available ·{" "}
                {intelligence?.request_count ?? 0} Olostep requests recorded
              </p>
              <p>
                Public guidance only. Refresh is owner-controlled; scraped
                suggestions are withheld until reviewed and approved. No
                conversation or incident data is sent to Olostep.
              </p>
              {intelligence?.advisories.map((item) => (
                <section key={item.advisory_id}>
                  <p>
                    <a
                      href={item.source_url}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      {item.source_name}
                    </a>{" "}
                    · {item.category.replaceAll("_", " ")} ·{" "}
                    {item.review_status.replaceAll("_", " ")}
                  </p>
                  <strong>{item.title}</strong>
                  <p>{item.guidance}</p>
                  <small>
                    Retrieved {new Date(item.retrieved_at).toLocaleDateString()}
                    {" · "}Valid through{" "}
                    {new Date(item.valid_until).toLocaleDateString()}
                  </small>
                </section>
              ))}
              {intelligence?.last_refresh_at && (
                <small>
                  Last refresh {new Date(intelligence.last_refresh_at).toLocaleString()}
                  {" · "}estimated {intelligence.estimated_credits} credits ·
                  observed use{" "}
                  {intelligence.observed_credit_use ?? "unavailable"} ·
                  balance {intelligence.credit_balance ?? "unavailable"}
                </small>
              )}
            </article>
            <article className="agent-card">
              <h2>
                <Activity /> Reality agent · shadow lab
              </h2>
              <div className="agent-head">
                <div className={"agent-risk risk-" + s.rsi_action.toLowerCase()}>
                  <strong>{s.risk}</strong>
                  <span>risk</span>
                </div>
                <div>
                  <label>MANIPULATION ARC</label>
                  <div className="stage-stepper">
                    {["rapport", "authority", "fear", "isolation", "extraction", "payment"].map(
                      (stage, index) => (
                        <span
                          key={stage}
                          className={
                            stage === s.rsi_stage
                              ? "current"
                              : index < ["rapport", "authority", "fear", "isolation", "extraction", "payment"].indexOf(s.rsi_stage)
                                ? "complete"
                                : ""
                          }
                        >
                          {index + 1}
                        </span>
                      ),
                    )}
                  </div>
                  <b>{s.rsi_stage}</b>
                </div>
              </div>
              <div className="chips">
                {s.rsi_tactics.map((tactic) => (
                  <span key={tactic}>{tactic}</span>
                ))}
                {!s.rsi_tactics.length && <span>monitoring calmly</span>}
              </div>
              <p className="agent-reason">
                <label>{s.rsi_confidence.toUpperCase()} CONFIDENCE · {s.rsi_action}</label>
                {s.rsi_reason}
              </p>
              <div className="rsi-controls">
                <select
                  aria-label="Reality agent peer role"
                  value={rsiRole}
                  onChange={(event) =>
                    setRsiRole(event.target.value as "sender" | "receiver")
                  }
                >
                  <option value="receiver">Receiver</option>
                  <option value="sender">Sender</option>
                </select>
                <button
                  disabled={!active || busy}
                  onClick={() => void run(() => rsiJoin(rsiRole))}
                >
                  Join peer audio
                </button>
                <button
                  disabled={!rsiSocket.current}
                  onClick={rsiDisconnect}
                >
                  Disconnect
                </button>
              </div>
              <p role="status" className="rsi-status">{rsiStatus}</p>
              <audio ref={remoteAudio} autoPlay controls />
              <div className="deferral-actions">
                <button
                  disabled={!active || busy}
                  onClick={() => void run(() => rsiDeferral("safe"))}
                >
                  Human: safe
                </button>
                <button
                  disabled={!active || busy}
                  onClick={() => void run(() => rsiDeferral("uncertain"))}
                >
                  Human: uncertain
                </button>
                <button
                  disabled={!active || busy}
                  onClick={() => void run(() => rsiDeferral("scam"))}
                >
                  Human: scam
                </button>
              </div>
              <button
                className="takeover"
                disabled={
                  !active ||
                  !s.semantic_consent ||
                  !["URGENT_ALERT", "DEFER_TO_HUMAN"].includes(s.rsi_action)
                }
                onClick={() => void run(rsiTakeover)}
              >
                Request verified cloud takeover
              </button>
              <small>
                Shadow analysis only. Live takeover remains disabled until a
                reviewed provider, explicit competition authorization and
                session consent are configured.
                {s.rsi_takeover_status !== "not_available" &&
                  ` Status: ${s.rsi_takeover_status}`}
              </small>
            </article>
            <article>
              <h2>
                <Layers /> Scenario library
              </h2>
              <select
                aria-label="Scenario"
                value={idx}
                onChange={(e) => {
                  choose(+e.target.value);
                  advance(0);
                  play(false);
                }}
              >
                {cases.map((c, i) => (
                  <option key={c.name} value={i}>
                    {c.name}
                  </option>
                ))}
              </select>
              <p>
                {scenario?.expected_behavior} · {pos}/{scenario?.steps.length}{" "}
                steps
              </p>
              <button
                disabled={
                  done ||
                  (!active &&
                    !(
                      s.consent === "paused" && "consent" in scenario.steps[pos]
                    )) ||
                  auto
                }
                onClick={() => void run(step)}
              >
                <ChevronRight />
                Step
              </button>
              <button disabled={!active || done} onClick={() => play(!auto)}>
                {auto ? <Pause /> : <Play />}
                {auto ? "Stop" : "Auto play"}
              </button>
            </article>
            <article>
              <h2>
                <Shield /> Detected evidence
              </h2>
              {Object.values(s.evidence).map((e) => (
                <p key={e.id}>
                  <label>
                    {e.id} · TURN {e.message} · {e.language.toUpperCase()} ·{" "}
                    {Math.round(e.confidence * 100)}% rule confidence ·{" "}
                    {e.verification}
                  </label>
                  {e.explanation}
                </p>
              ))}
              {!Object.keys(s.evidence).length && <p>No active signals.</p>}
            </article>
            <article>
              <h2>
                <Activity /> Decision timeline
              </h2>
              {s.history
                .slice(-8)
                .reverse()
                .map((t) => (
                  <p key={t.turn}>
                    <code>{t.turn}</code> {t.actions.join(" · ")}
                  </p>
                ))}
              {!s.turn && <p>Awaiting the first turn.</p>}
            </article>
            <article className="incident">
              <h2>
                <FileText /> Incident report
              </h2>
              <label>
                <input
                  type="checkbox"
                  checked={retain}
                  onChange={(e) => keep(e.target.checked)}
                />{" "}
                Retain incident locally
              </label>
              <button
                disabled={
                  !active ||
                  !Object.values(s.evidence).some(
                    (e) => e.verification === "rule_matched",
                  )
                }
                onClick={() =>
                  void run(async () =>
                    report(await api(path + "report?retain=" + retain, "POST")),
                  )
                }
              >
                Generate report
              </button>
              {rep && (
                <>
                  <pre>{JSON.stringify(rep, null, 2)}</pre>
                  <button onClick={download}>Export JSON</button>
                  <button onClick={() => window.print()}>Print</button>
                </>
              )}
            </article>
          </div>
        </fieldset>
      )}
      {!s && !busy && (
        <button onClick={() => void run(fresh)}>Create session</button>
      )}
    </main>
  );
}
createRoot(document.getElementById("root")!).render(<App />);

import { RiskPanel } from "./components/RiskPanel";
import type { Session, Scenario, RecordData } from "./types/simulation";
import { api } from "./services/api";
import React, { useEffect, useState } from "react";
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
  const path = "sessions/" + s?.id + "/";
  async function consent(state: string) {
    set(await api(path + "consent", "POST", { state }));
    report(null);
    play(false);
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

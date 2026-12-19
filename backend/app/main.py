import asyncio
import json
import logging
import os
import sqlite3
import time
import uuid
from collections import deque
from copy import deepcopy
from datetime import datetime, timezone
from . import classifier
from . import access
from .advice import AdvisoryEngine
from .catalog import load_catalog
from contextlib import closing, asynccontextmanager, suppress
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, HTTPException, WebSocket
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError
from typing_extensions import Annotated
from .session import Session, Conflict
from .semantic import (
    ProviderFailure,
    SemanticContext,
    SemanticEngine,
    SemanticRequest,
    Turn,
    build_semantic_engine,
    minimize_text,
    validate_references,
)
from .semantic_policy import shadow_decision
from .intelligence import IntelligenceService
from .rsi import (
    RSIDeferral,
    RSIRoom,
    RSIRoomPeer,
    RSISignal,
    RSITakeover,
    RSI_MAX_ROOM_LENGTH,
    RSI_MAX_SIGNAL_BYTES,
)
from .unified import UnifiedRequest, UnifiedAnalysis, analyze
from .investigations import InvestigationCreate, execute_local

ROOT = Path(__file__).resolve().parents[2]
logger = logging.getLogger("aegis.semantic")
library, catalog_available = load_catalog(ROOT / "scenarios/library.json")
safe_lines = frozenset(s["text"] for case in library for s in case["steps"]
                       if "text" in s and "CANARY" not in s["text"]) | {"I will verify independently."}
@asynccontextmanager
async def lifespan(app):
    async def sweep():
        while True:
            await asyncio.sleep(60)
            cleanup()
    task = asyncio.create_task(sweep())
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
        for investigation_task in tuple(investigation_tasks.values()):
            investigation_task.cancel()
        if investigation_tasks:
            await asyncio.gather(*tuple(investigation_tasks.values()), return_exceptions=True)
        for sid in tuple(sessions):
            discard(sid)


app = FastAPI(lifespan=lifespan, title="AEGIS local simulator", version=(ROOT/"VERSION").read_text().strip(), docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(access.RequestBoundary)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=[
                   "127.0.0.1", "localhost"])
sessions = {}
events = {}
owners = {}
touched = {}
sockets = {}
message_arrivals = {}
MESSAGE_LIMIT = 60
MESSAGE_WINDOW_SECONDS = 60
advisor = AdvisoryEngine()
advice_tasks = {}
semantic_engine = build_semantic_engine(access.PROFILE)
semantic_tasks = {}
semantic_inputs: dict[str, deque[Turn]] = {}
intelligence = IntelligenceService.for_profile(access.PROFILE)
rsi_rooms: dict[str, RSIRoom] = {}
analysis_counts: dict[str, int] = {}
investigation_results: dict[str, dict] = {}
investigation_owners: dict[str, str] = {}
investigation_events: dict[str, list[dict]] = {}
investigation_signals: dict[str, asyncio.Event] = {}
investigation_touched: dict[str, float] = {}
investigation_tasks: dict[str, asyncio.Task] = {}
MAX_INVESTIGATIONS_IN_MEMORY = 256
MAX_ACTIVE_INVESTIGATIONS = 8
MAX_ACTIVE_INVESTIGATIONS_PER_OWNER = 2


def cancel_advice(sid):
    task = advice_tasks.pop(sid, None)
    if task is not None:
        task.cancel()


def cancel_semantic(sid):
    task = semantic_tasks.pop(sid, None)
    if task is not None:
        task.cancel()


def clear_semantic_input(sid):
    cancel_semantic(sid)
    semantic_inputs.pop(sid, None)


def semantic_request(candidate: Session, turns: list[Turn]) -> SemanticRequest:
    context = candidate.context
    return SemanticRequest(
        current_turn=candidate.turn,
        turns=turns,
        context=SemanticContext(
            original_purpose=context.original_purpose[:64],
            current_purpose=context.current_purpose[:64],
            claimed_organization=context.claimed_organization,
            requested_actions=context.requested_actions[-8:],
            requested_information_types=context.requested_information_types[-8:],
            financial_context=context.financial_context,
            urgency=context.urgency,
            coercion=context.coercion,
            secrecy=context.secrecy,
            contradictory_evidence=context.contradictory_evidence,
            contextual_negation=context.contextual_negation,
            previous_requests=context.previous_requests[-8:],
            supporting_message_references=context.supporting_message_references,
        ),
    )


async def optional_semantic(
    sid: str,
    candidate: Session,
    request: SemanticRequest,
    generation: int,
) -> None:
    try:
        assessment = await semantic_engine.analyze(request)
        validate_references(assessment, request)
    except asyncio.CancelledError:
        raise
    except ProviderFailure as error:
        if (
            sessions.get(sid) is candidate
            and candidate.semantic_generation == generation
            and candidate.semantic_consent
        ):
            candidate.semantic_status = f"Unavailable ({error.code})"
            publish(sid)
    except Exception:
        logger.error("Semantic task failed (unexpected_error)")
        if (
            sessions.get(sid) is candidate
            and candidate.semantic_generation == generation
            and candidate.semantic_consent
        ):
            candidate.semantic_status = "Unavailable (unexpected error)"
            publish(sid)
    else:
        if (
            sessions.get(sid) is candidate
            and candidate.turn == request.current_turn
            and candidate.semantic_generation == generation
            and candidate.semantic_consent
            and candidate.consent == "active"
        ):
            candidate.semantic_assessment = assessment.model_dump(mode="json")
            candidate.semantic_shadow = shadow_decision(candidate, assessment)
            candidate.semantic_status = "Shadow result ready"
            publish(sid)
    finally:
        if semantic_tasks.get(sid) is asyncio.current_task():
            semantic_tasks.pop(sid, None)


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Message(Input):
    number: int = Field(ge=1)
    speaker: Literal["caller", "user"]
    text: Annotated[str, StringConstraints(
        strip_whitespace=True, min_length=1, max_length=2000)]


class Consent(Input):
    state: Literal["active", "paused", "withdrawn"]


class SemanticConsent(Input):
    enabled: bool


class RSIJoin(Input):
    role: Literal["sender", "receiver"]


def db():
    conn = sqlite3.connect(os.getenv("AEGIS_DB", str(access.STATE_DIR / "incidents.sqlite3")), timeout=0.15)
    conn.execute("CREATE TABLE IF NOT EXISTS report_turns(owner TEXT, session TEXT, turn INTEGER, incident TEXT, PRIMARY KEY(owner,session,turn))")
    conn.execute("CREATE TABLE IF NOT EXISTS investigation_cases(owner TEXT NOT NULL, id TEXT NOT NULL, created_at TEXT NOT NULL, result TEXT NOT NULL, events TEXT NOT NULL, PRIMARY KEY(owner,id))")
    return conn


def _owned_case(actor: str, investigation_id: str):
    cached = investigation_results.get(investigation_id)
    if cached is not None and investigation_owners.get(investigation_id) == actor:
        return {
            "id": investigation_id,
            "status": cached["status"],
            "result": cached.get("result"),
            "error": cached.get("error"),
            "events": investigation_events.get(investigation_id, []),
        }
    with closing(db()) as conn:
        row = conn.execute(
            "SELECT result,events FROM investigation_cases WHERE owner=? AND id=?",
            (actor, investigation_id),
        ).fetchone()
    if row is None:
        return None
    result = json.loads(row[0])
    return {"id": investigation_id, "result": result, "events": json.loads(row[1]),
            "status": "completed", "error": None}


def _prune_investigations():
    cutoff = time.monotonic() - 3600
    for iid, touched_at in tuple(investigation_touched.items()):
        if touched_at < cutoff and iid not in investigation_tasks:
            investigation_results.pop(iid, None)
            investigation_owners.pop(iid, None)
            investigation_events.pop(iid, None)
            investigation_signals.pop(iid, None)
            investigation_touched.pop(iid, None)
    while len(investigation_results) >= MAX_INVESTIGATIONS_IN_MEMORY:
        finished = next((iid for iid in investigation_results if iid not in investigation_tasks), None)
        if finished is None:
            break
        for mapping in (investigation_results, investigation_owners, investigation_events,
                        investigation_signals, investigation_touched):
            mapping.pop(finished, None)


def _append_investigation_event(iid: str, actor: str, event_type: str, agent: str,
                                summary: str, data: dict):
    rows = investigation_events[iid]
    row = {
        "event_id": len(rows) + 1,
        "investigation_id": iid,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "agent_name": agent,
        "event_type": event_type,
        "summary": summary,
        "status": "completed" if event_type.endswith(("completed", "updated")) else "running",
        "data": data,
    }
    rows.append(row)
    del rows[:-128]
    investigation_touched[iid] = time.monotonic()
    previous = investigation_signals[iid]
    investigation_signals[iid] = asyncio.Event()
    previous.set()
    return row


async def _run_investigation(iid: str, actor: str, body: InvestigationCreate):
    result_box = investigation_results[iid]
    emit = lambda kind, agent, summary, data: _append_investigation_event(
        iid, actor, kind, agent, summary, data
    )
    try:
        analysis_counts[body.request.kind] = analysis_counts.get(body.request.kind, 0) + 1
        output = await execute_local(iid, body.request, emit)
        output["retained"] = body.retain
        result_box["result"] = output
        result_box["status"] = "completed"
        emit("investigation.completed", "orchestrator", "Investigation completed using local analysis only.", {
            "external_verification": "not_requested",
            "duration_ms": output["durationMs"],
        })
        if body.retain:
            with closing(db()) as conn:
                conn.execute(
                    "INSERT INTO investigation_cases(owner,id,created_at,result,events) VALUES(?,?,?,?,?)",
                    (actor, iid, datetime.now(timezone.utc).isoformat(),
                     json.dumps(output, separators=(",", ":")),
                     json.dumps(investigation_events[iid], separators=(",", ":"))),
                )
                conn.commit()
    except asyncio.CancelledError:
        result_box["status"] = "cancelled"
        emit("investigation.cancelled", "orchestrator", "Investigation cancelled by the user.", {})
        raise
    except Exception:
        logger.error("Investigation failed (local_pipeline_error)")
        result_box["status"] = "failed"
        result_box["error"] = "Local investigation failed; no safety conclusion is available."
        emit("investigation.failed", "orchestrator", "Local investigation failed; no safety conclusion is available.", {})
    finally:
        investigation_tasks.pop(iid, None)
        investigation_touched[iid] = time.monotonic()


def publish(sid):
    events[sid].set()
    events[sid] = asyncio.Event()


def discard(sid):
    cancel_advice(sid)
    clear_semantic_input(sid)
    publish(sid)
    for mapping in (events, sessions, owners, touched, message_arrivals):
        mapping.pop(sid, None)


def cleanup():
    _prune_investigations()
    cutoff = time.monotonic() - 3600
    for sid in tuple(touched):
        if touched[sid] < cutoff:
            discard(sid)


def session(sid):
    cleanup()
    if owners.get(sid) != access.principal.get():
        raise HTTPException(404, "Session unavailable")
    touched[sid] = time.monotonic()
    return sessions[sid]


@app.exception_handler(sqlite3.Error)
async def storage_unavailable(request, error):
    return JSONResponse({"detail":"Incident storage unavailable"}, status_code=503)


@app.exception_handler(RequestValidationError)
async def invalid(request, error):
    return JSONResponse({"detail": "Invalid simulation input"}, status_code=422)


@app.exception_handler(Conflict)
async def conflict(request, error):
    return JSONResponse({"detail": str(error)}, status_code=409)


@app.get("/api/health")
async def health():
    cleanup()
    own = [s for sid,s in sessions.items() if owners[sid] == access.principal.get()]
    degraded = any(s.state == "PROTECTION_UNAVAILABLE" for s in own)
    provider = semantic_engine.provider
    return {"engine":"Protection unavailable" if degraded else "Deterministic rules",
            "classifier":classifier.STATUS, "provider":advisor.status, "llm_calls":advisor.calls, "estimated_tokens":0 if not advisor.calls else None, "role":access.ROLE,
            "profile":access.PROFILE, "catalog_available":catalog_available, "sessions":len(own),
            "investigations": {
                "active": sum(1 for iid, task in investigation_tasks.items()
                              if not task.done() and investigation_owners.get(iid) == access.principal.get()),
                "capacity_per_browser": MAX_ACTIVE_INVESTIGATIONS_PER_OWNER,
                "external_verification": "not configured for arbitrary claims",
            },
            "semantic_provider": {
                "status": semantic_engine.status,
                "provider": provider.name if provider else "none",
                "model": provider.model if provider else None,
                "enabled": provider is not None and access.PROFILE != "evaluation",
                "mode": "shadow",
                "requests": semantic_engine.calls,
                "failures": semantic_engine.failures,
                "input_tokens": semantic_engine.input_tokens,
                "output_tokens": semantic_engine.output_tokens,
                "estimated_cost_usd": semantic_engine.estimated_cost_usd,
            },
            "rsi": {
                "module": "Reality-Scam-Intercept",
                "reference_commit": "7f206b1",
                "signaling_rooms": len(rsi_rooms),
                "mode": "shadow-adaptation",
                "live_mobile": False,
                "live_takeover": False,
            }}


@app.post("/api/analyze", response_model=UnifiedAnalysis)
async def unified_analyze(body: UnifiedRequest):
    try:
        result = analyze(body)
    except ValueError as error:
        raise HTTPException(422, str(error)) from None
    analysis_counts[body.kind] = analysis_counts.get(body.kind, 0) + 1
    return result


@app.get("/api/analytics")
async def analytics():
    cleanup()
    actor = access.principal.get()
    own_sessions = [
        sid for sid, owner in owners.items()
        if owner == actor
    ]
    incident_count = 0
    with closing(db()) as conn:
        incident_count = conn.execute(
            "SELECT count(*) FROM report_turns WHERE owner=?",
            (actor,),
        ).fetchone()[0]
    return {
        "active_sessions": len(own_sessions),
        "retained_incidents": incident_count,
        "signaling_rooms": len(rsi_rooms),
        "analysis_requests": dict(sorted(analysis_counts.items())),
        "analysis_request_total": sum(analysis_counts.values()),
        "semantic_requests": semantic_engine.calls,
        "semantic_failures": semantic_engine.failures,
        "backend_profile": access.PROFILE,
        "provider_status": semantic_engine.status,
        "olostep_status": intelligence.status.provider_status,
    }


@app.get("/api/incidents")
async def incidents():
    actor = access.principal.get()
    with closing(db()) as conn:
        return [
            json.loads(row[0])
            for row in conn.execute(
                "SELECT incident FROM report_turns WHERE owner=? ORDER BY rowid DESC LIMIT 64",
                (actor,),
            )
        ]


@app.get("/api/scenarios")
async def scenarios():
    if access.ROLE != "EVALUATOR":
        return []
    return library


@app.get("/api/intelligence")
async def public_intelligence():
    return intelligence.snapshot()


@app.post("/api/investigations", status_code=202)
async def create_investigation(body: InvestigationCreate):
    cleanup()
    actor = access.principal.get()
    owner_active = sum(
        1 for iid, task in investigation_tasks.items()
        if not task.done() and investigation_owners.get(iid) == actor
    )
    if owner_active >= MAX_ACTIVE_INVESTIGATIONS_PER_OWNER or len(investigation_tasks) >= MAX_ACTIVE_INVESTIGATIONS:
        raise HTTPException(429, "Investigation capacity reached; wait for an active case to finish")
    if body.retain:
        # Validate storage availability before accepting a request that asks to retain results.
        with closing(db()) as conn:
            conn.execute("SELECT 1").fetchone()
    _prune_investigations()
    iid = uuid.uuid4().hex
    investigation_results[iid] = {"status": "running", "result": None}
    investigation_owners[iid] = actor
    investigation_events[iid] = []
    investigation_signals[iid] = asyncio.Event()
    investigation_touched[iid] = time.monotonic()
    investigation_tasks[iid] = asyncio.create_task(_run_investigation(iid, actor, body))
    return {"id": iid, "status": "running", "retention_requested": body.retain}


@app.get("/api/investigations/{investigation_id}")
async def get_investigation(investigation_id: str):
    cleanup()
    case = _owned_case(access.principal.get(), investigation_id)
    if case is None:
        raise HTTPException(404, "Investigation unavailable")
    return {key: value for key, value in case.items() if key != "events"}


@app.get("/api/investigations/{investigation_id}/events")
async def get_investigation_events(investigation_id: str):
    cleanup()
    case = _owned_case(access.principal.get(), investigation_id)
    if case is None:
        raise HTTPException(404, "Investigation unavailable")
    return case["events"]


@app.post("/api/investigations/{investigation_id}/cancel")
async def cancel_investigation(investigation_id: str):
    task = investigation_tasks.get(investigation_id)
    if task is None or investigation_owners.get(investigation_id) != access.principal.get():
        raise HTTPException(404, "Active investigation unavailable")
    task.cancel()
    return {"id": investigation_id, "status": "cancelling"}


@app.get("/api/cases")
async def retained_cases():
    actor = access.principal.get()
    with closing(db()) as conn:
        rows = conn.execute(
            "SELECT id,created_at,result FROM investigation_cases WHERE owner=? ORDER BY created_at DESC LIMIT 64",
            (actor,),
        ).fetchall()
    result = []
    for iid, created_at, raw in rows:
        stored = json.loads(raw)
        result.append({"id": iid, "created_at": created_at,
                       "risk_score": stored["riskScore"], "risk_level": stored["riskLevel"],
                       "summary": stored["summary"]})
    return result


@app.delete("/api/cases/{investigation_id}")
async def delete_case(investigation_id: str):
    actor = access.principal.get()
    with closing(db()) as conn:
        cursor = conn.execute("DELETE FROM investigation_cases WHERE owner=? AND id=?",
                              (actor, investigation_id))
        conn.commit()
    if not cursor.rowcount:
        raise HTTPException(404, "Case unavailable")
    if investigation_owners.get(investigation_id) == actor:
        for mapping in (investigation_results, investigation_owners, investigation_events,
                        investigation_signals, investigation_touched):
            mapping.pop(investigation_id, None)
    return {"id": investigation_id, "deleted": True}


@app.websocket("/api/investigations/ws/{investigation_id}")
async def investigation_stream(ws: WebSocket, investigation_id: str):
    actor = access.identity(ws.cookies.get(access.COOKIE))
    if (not actor or ws.headers.get("origin") not in access.ORIGINS
        or sockets.get(actor, 0) >= 4 or sum(sockets.values()) >= 32):
        await ws.close(code=1008)
        return
    case = _owned_case(actor, investigation_id)
    if case is None:
        await ws.close(code=1008)
        return
    sockets[actor] = sockets.get(actor, 0) + 1
    try:
        await ws.accept()
        cursor = 0
        while True:
            current = _owned_case(actor, investigation_id)
            if current is None:
                await ws.close(code=1008)
                return
            rows = current["events"]
            for event in rows[cursor:]:
                await ws.send_json(event)
            cursor = len(rows)
            if current["status"] in {"completed", "failed", "cancelled"}:
                await ws.close()
                return
            signal = investigation_signals.get(investigation_id)
            if signal is None:
                await ws.close()
                return
            try:
                await asyncio.wait_for(signal.wait(), 10)
            except TimeoutError:
                pass
    except Exception:
        pass
    finally:
        sockets[actor] -= 1
        if not sockets[actor]:
            del sockets[actor]


@app.get("/api/sessions")
async def index():
    cleanup()
    return [{"id": s.id, "caller": s.caller} for s in sessions.values() if owners[s.id] == access.principal.get()]


@app.post("/api/sessions")
async def create():
    cleanup()
    if len(sessions) >= 32:
        raise HTTPException(409, "Delete a session to free a slot")
    s = Session()
    owners[s.id] = access.principal.get()
    touched[s.id] = time.monotonic()
    sessions[s.id] = s
    events[s.id] = asyncio.Event()
    message_arrivals[s.id] = deque(maxlen=MESSAGE_LIMIT)
    return s.snapshot()


@app.get("/api/sessions/{sid}")
async def snapshot(sid: str):
    return session(sid).snapshot()


@app.post("/api/sessions/{sid}/consent")
async def consent(sid: str, body: Consent):
    s = session(sid)
    s.transition(body.state)
    cancel_advice(sid)
    if body.state != "active":
        clear_semantic_input(sid)
    else:
        cancel_semantic(sid)
    publish(sid)
    return s.snapshot()


@app.post("/api/sessions/{sid}/semantic-consent")
async def semantic_consent(sid: str, body: SemanticConsent):
    s = session(sid)
    if access.ROLE != "EVALUATOR":
        raise HTTPException(403, "Semantic analysis is evaluator-only")
    if s.consent != "active":
        raise Conflict("Active monitoring consent is required")
    if access.PROFILE == "evaluation" or semantic_engine.provider is None:
        raise HTTPException(409, "Semantic provider is unavailable in this profile")
    cancel_semantic(sid)
    s.semantic_generation += 1
    s.semantic_consent = body.enabled
    s.semantic_assessment = None
    s.semantic_shadow = None
    s.semantic_status = "Waiting for next caller turn" if body.enabled else "disabled"
    if body.enabled:
        semantic_inputs[sid] = deque(maxlen=8)
    else:
        semantic_inputs.pop(sid, None)
    publish(sid)
    return s.snapshot()


@app.post("/api/sessions/{sid}/rsi/join")
async def rsi_join(sid: str, body: RSIJoin):
    s = session(sid)
    if s.consent != "active":
        raise Conflict("Active monitoring consent is required")
    s.rsi_room = f"rsi-{sid}"
    publish(sid)
    return {
        "room": s.rsi_room,
        "role": body.role,
        "signaling": "self-hosted",
        "status": "ready",
    }


@app.post("/api/sessions/{sid}/rsi/deferral")
async def rsi_deferral(sid: str, body: RSIDeferral):
    s = session(sid)
    if s.consent != "active":
        raise Conflict("Active monitoring consent is required")
    s.rsi_transcript = (s.rsi_transcript + [{
        "kind": "deferral",
        "answer": body.answer,
        "turn": s.turn,
    }])[-16:]
    if body.answer == "safe":
        s.rsi_action = "CONTINUE_MONITORING"
        s.rsi_confidence = "medium"
        s.rsi_reason = "Human review marked the current situation as safe."
    elif body.answer == "scam":
        s.rsi_action = "URGENT_ALERT"
        s.rsi_confidence = "high"
        s.rsi_reason = "Human review corroborated the manipulation indicators."
    else:
        s.rsi_action = "DEFER_TO_HUMAN"
        s.rsi_confidence = "uncertain"
        s.rsi_reason = "Human review retained uncertainty."
    publish(sid)
    return s.snapshot()


@app.post("/api/sessions/{sid}/rsi/takeover")
async def rsi_takeover(sid: str, body: RSITakeover):
    s = session(sid)
    if s.consent != "active":
        raise Conflict("Active monitoring consent is required")
    if not body.approved:
        s.rsi_takeover_status = "cancelled"
    elif s.rsi_action not in {"URGENT_ALERT", "DEFER_TO_HUMAN"}:
        s.rsi_takeover_status = "not_eligible"
    elif not s.semantic_consent:
        s.rsi_takeover_status = "requires-semantic-consent"
    else:
        s.rsi_takeover_status = "disabled-live-provider"
    s.rsi_transcript = (s.rsi_transcript + [{
        "kind": "takeover",
        "status": s.rsi_takeover_status,
        "turn": s.turn,
    }])[-16:]
    publish(sid)
    return s.snapshot()


@app.post("/api/sessions/{sid}/messages")
async def message(sid: str, body: Message):
    s = session(sid)
    if access.ROLE == "USER" and body.speaker != "user":
        raise HTTPException(403, "Caller simulation requires evaluator permission")
    arrivals = message_arrivals[sid]
    now = time.monotonic()
    while arrivals and arrivals[0] <= now - MESSAGE_WINDOW_SECONDS:
        arrivals.popleft()
    if len(arrivals) >= MESSAGE_LIMIT:
        raise HTTPException(429, "Session message limit reached")
    if s.consent != "active" or body.number != s.turn + 1:
        raise Conflict("Active consent and the next turn number required")
    if s.state == "PROTECTION_UNAVAILABLE" and body.speaker == "user":
        raise HTTPException(503, "Protection unavailable")
    arrivals.append(now)
    candidate = deepcopy(s)
    try:
        candidate.process(body.number, body.speaker, body.text, safe_lines)
    except Exception:
        s.state = "PROTECTION_UNAVAILABLE"
        s.hint = "Protection unavailable. Delivery is paused until a caller turn is evaluated."
        publish(sid)
        raise HTTPException(503, "Protection unavailable. Message was not delivered.") from None
    sessions[sid] = candidate
    publish(sid)
    cancel_advice(sid)
    cancel_semantic(sid)
    if candidate.semantic_consent and access.PROFILE != "evaluation":
        candidate.semantic_generation += 1
        candidate.semantic_assessment = None
        candidate.semantic_shadow = None
        inputs = semantic_inputs.setdefault(sid, deque(maxlen=8))
        inputs.append(Turn(
            turn_id=body.number,
            speaker=body.speaker,
            text=minimize_text(body.text),
        ))
        if body.speaker == "caller":
            candidate.semantic_status = "Analysis pending"
            request = semantic_request(candidate, list(inputs))
            generation = candidate.semantic_generation
            semantic_tasks[sid] = asyncio.create_task(
                optional_semantic(sid, candidate, request, generation)
            )
        else:
            candidate.semantic_status = "Waiting for next caller turn"
    if advisor.provider is not None and not advisor.busy:
        async def optional_advice():
            await advisor.advise(candidate, lambda: sessions.get(sid))
            if sessions.get(sid) is candidate:
                publish(sid)
        advice_tasks[sid] = asyncio.create_task(optional_advice())
    return session(sid).snapshot()


@app.post("/api/sessions/{sid}/report")
async def report(sid: str, retain: bool=False):
    record = session(sid).report()
    if retain:
        with closing(db()) as conn, conn:
            actor = access.principal.get()
            turn = sessions[sid].turn
            existing = conn.execute("SELECT incident FROM report_turns WHERE owner=? AND session=? AND turn=?",
                                    (actor,sid,turn)).fetchone()
            if existing:
                return json.loads(existing[0])
            if conn.execute("SELECT count(*) FROM report_turns").fetchone()[0] >= 2048:
                raise HTTPException(409, "Local report capacity reached")
            count = conn.execute("SELECT count(*) FROM report_turns WHERE owner=?", (actor,)).fetchone()[0]
            if count >= 64:
                raise HTTPException(409, "Retained report limit reached")
            conn.execute("INSERT INTO report_turns VALUES (?,?,?,?)",(actor,sid,turn,json.dumps(record)))
    return record


@app.get("/api/sessions/{sid}/reports")
async def reports(sid: str):
    with closing(db()) as conn:
        return [json.loads(row[0]) for row in conn.execute("SELECT incident FROM report_turns WHERE owner=? AND session=?", (access.principal.get(),sid))]


@app.delete("/api/sessions/{sid}")
async def delete(sid: str):
    if sid in sessions:
        session(sid)
    with closing(db()) as conn, conn:
        conn.execute("DELETE FROM report_turns WHERE owner=? AND session=?", (access.principal.get(),sid))
    if sid in sessions:
        discard(sid)
    return {"deleted": True}


@app.websocket("/api/rsi/ws/{room}/{role}")
async def rsi_stream(ws: WebSocket, room: str, role: Literal["sender", "receiver"]):
    from starlette.websockets import WebSocketDisconnect

    actor = access.identity(ws.cookies.get(access.COOKIE))
    if (
        not actor
        or len(room) > RSI_MAX_ROOM_LENGTH
        or ws.headers.get("origin") not in access.ORIGINS
    ):
        await ws.close(code=1008)
        return
    owned = next(
        (
            s
            for sid, s in sessions.items()
            if s.rsi_room == room
            and owners.get(sid) == actor
            and s.consent == "active"
        ),
        None,
    )
    if owned is None:
        await ws.close(code=1008)
        return
    rsi_room = rsi_rooms.setdefault(room, RSIRoom(room))
    if role in rsi_room.peers:
        await ws.close(code=1008)
        return
    await ws.accept()
    peer = RSIRoomPeer(websocket=ws, actor=actor, role=role)
    rsi_room.peers[role] = peer
    try:
        for existing in rsi_room.peers.values():
            if existing.websocket is not ws:
                await existing.websocket.send_json({"type": "peer-joined", "role": role})
        await ws.send_json({"type": "peer-joined", "role": "sender" if role == "receiver" else "receiver"})
        while True:
            text = await ws.receive_text()
            if len(text.encode()) > RSI_MAX_SIGNAL_BYTES:
                await ws.close(code=1009)
                return
            try:
                signal = RSISignal.model_validate_json(text)
            except ValidationError:
                await ws.close(code=1007)
                return
            rsi_room.messages.append(
                {"role": role, "type": signal.type}
            )
            payload = signal.model_dump(mode="json", exclude_none=True)
            for peer_role, other in tuple(rsi_room.peers.items()):
                if peer_role != role:
                    await other.websocket.send_json(payload)
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        if rsi_room.peers.get(role) is peer:
            rsi_room.peers.pop(role, None)
        if not rsi_room.peers:
            rsi_rooms.pop(room, None)


@app.websocket("/api/ws/{sid}")
async def stream(ws: WebSocket, sid: str):
    from starlette.websockets import WebSocketDisconnect
    actor = access.identity(ws.cookies.get(access.COOKIE))
    cleanup()
    if (not actor or owners.get(sid) != actor or ws.headers.get("origin") not in access.ORIGINS
        or sockets.get(actor, 0) >= 4 or sum(sockets.values()) >= 32):
        await ws.close(code=1008)
        return
    sockets[actor] = sockets.get(actor,0) + 1
    try:
        await ws.accept()
        while sid in sessions:
            cleanup()
            if sid not in sessions:
                break
            event = events[sid]
            async with asyncio.timeout(4):
                await ws.send_json(sessions[sid].snapshot())
            try:
                await asyncio.wait_for(event.wait(), 5)
            except TimeoutError:
                pass
        await ws.close()
    except (WebSocketDisconnect, TimeoutError):
        pass
    finally:
        sockets[actor] -= 1
        if not sockets[actor]:
            del sockets[actor]


if access.PROFILE == "evaluation":
    from fastapi.staticfiles import StaticFiles
    app.mount("/", StaticFiles(directory=ROOT/"frontend/dist", html=True), name="dashboard")

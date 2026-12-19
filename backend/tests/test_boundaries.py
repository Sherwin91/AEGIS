import asyncio
import socket
import hashlib
import json
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from hypothesis import given, settings, strategies as st
from starlette.websockets import WebSocketDisconnect

from backend.app import main
from backend.app import catalog as catalog_module
from backend.app.advice import AdvisoryEngine, HINTS
from backend.app.catalog import load_catalog
from backend.app.policy import CONFIG, validate_configuration
from backend.app.session import Session

ORIGIN = {"origin":next(iter(main.access.ORIGINS))}


@pytest.fixture
def local(tmp_path, monkeypatch):
    monkeypatch.setenv("AEGIS_DB",str(tmp_path/"test.sqlite3"))
    with TestClient(main.app, base_url="http://localhost") as client:
        yield client


def begin(client):
    path = "/api/sessions/" + client.post("/api/sessions").json()["id"]
    assert client.post(path+"/consent",json={"state":"active"}).is_success
    return path


def turn(client, path, text="Send your OTP", number=1, speaker="caller"):
    return client.post(path+"/messages",json={"number":number,"speaker":speaker,"text":text})


def test_separate_browser_ownership(local):
    path = begin(local)
    turn(local,path)
    first = local.post(path+"/report?retain=true").json()
    assert local.post(path+"/report?retain=true").json()==first
    other=TestClient(main.app, base_url="http://localhost")
    assert other.get("/api/sessions").json()==[]
    assert other.get(path).status_code==404
    assert other.get(path+"/reports").json()==[]
    assert other.delete(path).status_code==404
    assert turn(other,path).status_code==404
    sid=path.split("/")[-1]
    with pytest.raises(WebSocketDisconnect):
        with other.websocket_connect("ws://localhost/api/ws/"+sid, headers=ORIGIN): pass
    assert local.get(path+"/reports").json()==[first]


@pytest.mark.parametrize("origin",[None,"null","http://localhost:7777","https://example.invalid"])
def test_ws_origin(local,origin):
    path=begin(local)
    with pytest.raises(WebSocketDisconnect):
        with local.websocket_connect("ws://localhost"+path.replace("sessions","ws"),headers={"origin":origin} if origin else {}): pass


def test_limits_and_cookie(local):
    response=local.post("/api/sessions")
    assert "HttpOnly" in response.headers["set-cookie"] and "SameSite=Strict" in response.headers["set-cookie"]
    assert local.post("/api/sessions",content=b"x"*16385).status_code==413
    assert local.post("/api/sessions",json={"role":"OWNER"}).status_code==422


def test_user_role(local,monkeypatch):
    monkeypatch.setattr(main.access,"ROLE","USER")
    path=begin(local)
    assert local.get("/api/scenarios").json()==[]
    assert turn(local,path).status_code==403
    assert turn(local,path,text="Hello",speaker="user").is_success


def test_offline_and_failure_recovery(local):
    path=begin(local)
    with patch.object(socket.socket,"connect",side_effect=AssertionError("unexpected transport")):
        assert turn(local,path).is_success
    with patch("backend.app.session.detect",side_effect=RuntimeError("private-canary")):
        result=turn(local,path,"Hello",2)
        assert result.status_code==503 and "private-canary" not in result.text
    prior=local.get(path).json()
    assert prior["state"]=="PROTECTION_UNAVAILABLE" and prior["turn"]==1 and prior["peak"]==80
    assert turn(local,path,"reply",2,"user").status_code==503
    assert turn(local,path,"Hello",2).json()["state"]=="CRITICAL"


def test_withdrawn_state(local):
    path=begin(local)
    local.post(path+"/consent",json={"state":"withdrawn"})
    with patch("backend.app.session.detect") as detector:
        assert turn(local,path).status_code==409
        detector.assert_not_called()


def test_catalog_and_policy(tmp_path):
    path=tmp_path/"library.json"
    path.write_text('[{"text":"synthetic unapproved data"}]')
    assert load_catalog(path)==([],False)
    malformed = b'[{"name":"bad","steps":[{"speaker":"agent","text":"bad"}],"expected_state":"SAFE","first_warning_range":[0,0],"expected_behavior":"bad"}]'
    path.write_bytes(malformed)
    with patch.object(catalog_module, "APPROVED_DIGEST", hashlib.sha256(malformed).hexdigest()):
        assert load_catalog(path)==([],False)
    with pytest.raises(ValueError):
        validate_configuration({**CONFIG,"thresholds":{**CONFIG["thresholds"],"CRITICAL":1}})


@settings(max_examples=60,deadline=None)
@given(st.text(min_size=1,max_size=150))
def test_free_form_metadata_and_dedup(text):
    s=Session(consent="active")
    s.process(1,"caller",text,set())
    risk=s.risk
    s.process(2,"caller",text,set())
    assert s.risk==risk
    assert all(m["text"]=="[Free-form text masked]" for m in s.history)
    assert all(e["message"]==1 for e in s.evidence.values())


@pytest.mark.parametrize("change",[{"session_id":"0"*32},{"message":8},{"speaker":"user"},{"category":"unknown"},
                                  {"confidence":1.1},{"confidence":"1"},{"action":"ALLOW"},{"extra":True}])
def test_reject_unverified_advice(change):
    s=Session(consent="active")
    s.process(1,"caller","Share your OTP",set())
    engine=AdvisoryEngine()
    class Provider:
        async def suggest(self, data):
            return dict({"session_id":s.id,"message":1,"speaker":"caller","category":"bank_otp","action":"DISPLAY_HINT",
                         "confidence":0.9,"hint":"review"},**change)
    engine.provider=Provider()
    asyncio.run(engine.advise(s,lambda:s))
    assert s.hint==HINTS["verify"] and engine.failures==1 and s.state=="CRITICAL"


def test_valid_advice_and_timeout_circuit():
    s=Session(consent="active")
    s.process(1,"caller","Share your OTP",set())
    engine=AdvisoryEngine()
    class Provider:
        async def suggest(self,data):
            assert set(data)=={"session_id","state","evidence"}
            return {"session_id":s.id,"message":1,"speaker":"caller","category":"bank_otp","action":"DISPLAY_HINT",
                    "confidence":0.1,"hint":"review"}
    engine.provider=Provider()
    asyncio.run(engine.advise(s,lambda:s))
    assert s.hint==HINTS["review"] and s.risk==80
    class Slow:
        async def suggest(self,data):
            await asyncio.sleep(1)
    engine.provider=Slow()
    engine.timeout=0.01
    for _ in range(4): asyncio.run(engine.advise(s,lambda:s))
    assert engine.status=="Circuit open" and engine.calls==4


def test_static_paths_do_not_rotate_identity(local):
    path=begin(local)
    response=local.get("/")
    assert "set-cookie" not in response.headers
    assert local.get(path).status_code==200


def test_limits_expire_and_preserve_state(local):
    import time
    path=begin(local)
    sid=path.split("/")[-1]
    main.touched[sid]=time.monotonic()-3601
    assert local.get(path).status_code==404
    assert sid not in main.events and sid not in main.owners


def test_socket_capacity(local):
    path=begin(local)
    actor=main.access.identity(local.cookies[main.access.COOKIE])
    main.sockets[actor]=4
    try:
        with pytest.raises(WebSocketDisconnect):
            with local.websocket_connect("ws://localhost"+path.replace("sessions","ws"), headers=ORIGIN): pass
    finally:
        main.sockets.pop(actor)


def test_rate_limit():
    from time import monotonic
    from starlette.responses import Response
    boundary=main.access.RequestBoundary(Response("accepted"))
    boundary.arrivals.extend([monotonic()]*main.access.REQUEST_LIMIT_GLOBAL)
    c=TestClient(boundary)
    try:
        assert c.get("/").status_code==429
        boundary.arrivals.clear()
        assert c.get("/").is_success
    finally:
        c.close()


def test_per_session_message_limit(local):
    path=begin(local)
    for number in range(1,main.MESSAGE_LIMIT+1):
        response=turn(local,path,text="Good afternoon.",number=number)
        assert response.status_code==200
    rejected=turn(local,path,text="Good afternoon.",number=main.MESSAGE_LIMIT+1)
    assert rejected.status_code==429
    assert local.get(path).json()["turn"]==main.MESSAGE_LIMIT
    sid=path.rsplit("/",1)[-1]
    assert len(main.message_arrivals[sid])==main.MESSAGE_LIMIT
    assert local.delete(path).is_success
    assert sid not in main.message_arrivals


def test_risk_stays_stable_repeating_mixed_purpose():
    s=Session(consent="active")
    for n in (1,2):
        s.process(n,"caller","Please pay a delivery fee",set())
        assert "purpose_change" not in s.evidence


def test_retry_race_has_one_commit(local):
    from concurrent.futures import ThreadPoolExecutor
    path=begin(local)
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses=list(pool.map(lambda _:turn(local,path),range(2)))
    assert sorted(r.status_code for r in responses)==[200,409]
    assert len(local.get(path).json()["history"])==1


def test_advice_after_withdrawal_is_discarded():
    session=Session(consent="active")
    session.process(1,"caller","Share your OTP",set())
    engine=AdvisoryEngine()
    class Provider:
        async def suggest(self,data):
            session.transition("withdrawn")
            return {"session_id":session.id,"message":1,"speaker":"caller","category":"bank_otp",
                    "action":"DISPLAY_HINT","hint":"review","confidence":1.0}
    engine.provider=Provider()
    asyncio.run(engine.advise(session, lambda:session))
    assert session.hint==HINTS["verify"]
    asyncio.run(engine.advise(session, lambda:session))
    assert engine.calls==1


def test_log_formatter_masks_fields_and_exception():
    import logging
    import sys
    from backend.app.logging import ServiceFormatter
    try:
        raise ValueError("synthetic-private-value")
    except ValueError:
        record=logging.LogRecord("synthetic-private-value", logging.ERROR, __file__, 1,
                                 "rejected %s", ("synthetic-private-value",), sys.exc_info())
    formatted=ServiceFormatter().format(record)
    assert json.loads(formatted)=={
        "service":"AEGIS","event":"service_event","level":"ERROR"}
    assert "synthetic-private-value" not in formatted


def test_http_limiter_isolated_per_signed_browser():
    from time import monotonic
    from fastapi.responses import Response
    boundary=main.access.RequestBoundary(Response("accepted"))
    now=monotonic()
    first="browser-one"
    boundary.by_actor[first]=__import__("collections").deque([now]*main.access.REQUEST_LIMIT_PER_ACTOR)
    client=TestClient(boundary,base_url="http://localhost")
    try:
        client.cookies.set(main.access.COOKIE,main.access.signer.dumps(first))
        assert client.get("/").status_code==429
        client.cookies.set(main.access.COOKIE,main.access.signer.dumps("browser-two"))
        assert client.get("/").status_code==200
    finally:
        client.close()


def test_http_limiter_discards_expired_global_arrivals():
    from time import monotonic
    from collections import deque
    from fastapi.responses import Response
    boundary=main.access.RequestBoundary(Response("accepted"))
    boundary.arrivals=deque([monotonic()-120])
    client=TestClient(boundary,base_url="http://localhost")
    try:
        assert client.get("/").status_code==200
        assert len(boundary.arrivals)==1
    finally:
        client.close()


def test_local_investigation_stream_is_redacted_and_owner_bound(local):
    body={"request":{"kind":"conversation","text":"Caller asked me to share this code: 482913 and reply fast."},"retain":False}
    started=local.post("/api/investigations",json=body)
    assert started.status_code==202
    iid=started.json()["id"]
    events=[]
    with local.websocket_connect("ws://localhost/api/investigations/ws/"+iid,headers=ORIGIN) as ws:
        while True:
            event=ws.receive_json()
            events.append(event)
            if event["event_type"] in {"investigation.completed","investigation.failed","investigation.cancelled"}:
                break
    result=local.get("/api/investigations/"+iid).json()
    assert result["status"]=="completed"
    assert result["result"]["riskIsHeuristic"] is True
    assert "possible_authentication_code" in result["result"]["privacyCategories"]
    assert [event["event_type"] for event in events][0]=="investigation.started"
    assert events[-1]["event_type"]=="investigation.completed"
    assert "482913" not in json.dumps(events)
    other=TestClient(main.app,base_url="http://localhost")
    try:
        assert other.get("/api/investigations/"+iid).status_code==404
    finally:
        other.close()


def test_investigation_retention_is_explicit_redacted_and_deletable(local):
    raw="demo.user@example.invalid asked to share OTP 318642"
    started=local.post("/api/investigations",json={
        "request":{"kind":"sms","text":raw},"retain":True,
    }).json()
    iid=started["id"]
    for _ in range(100):
        response=local.get("/api/investigations/"+iid)
        if response.json()["status"]!="running": break
        import time; time.sleep(.005)
    assert response.json()["status"]=="completed"
    stored=local.get("/api/cases").json()
    assert [item["id"] for item in stored]==[iid]
    assert raw not in json.dumps(stored)
    assert "318642" not in json.dumps(local.get("/api/investigations/"+iid+"/events").json())
    assert local.delete("/api/cases/"+iid).json()["deleted"] is True
    assert local.get("/api/cases").json()==[]


def test_investigation_cancel_is_owner_bound(local,monkeypatch):
    async def slow_pipeline(*args,**kwargs):
        await asyncio.sleep(30)
    monkeypatch.setattr(main,"execute_local",slow_pipeline)
    iid=local.post("/api/investigations",json={
        "request":{"kind":"conversation","text":"A fictional message"},
    }).json()["id"]
    other=TestClient(main.app,base_url="http://localhost")
    try:
        assert other.post("/api/investigations/"+iid+"/cancel").status_code==404
        assert local.post("/api/investigations/"+iid+"/cancel").status_code==200
        for _ in range(100):
            result=local.get("/api/investigations/"+iid).json()
            if result["status"]!="running": break
            import time; time.sleep(.005)
        assert result["status"]=="cancelled"
        events=local.get("/api/investigations/"+iid+"/events").json()
        assert events[-1]["event_type"]=="investigation.cancelled"
    finally:
        other.close()

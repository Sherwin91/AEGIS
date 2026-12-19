import json
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from backend.app import main
from backend.app.session import Session


ORIGIN = {"origin": next(iter(main.access.ORIGINS))}


@pytest.fixture
def local(tmp_path, monkeypatch):
    monkeypatch.setenv("AEGIS_DB", str(tmp_path / "test.sqlite3"))
    with TestClient(main.app, base_url="http://localhost") as client:
        yield client


def begin(client):
    path = "/api/sessions/" + client.post("/api/sessions").json()["id"]
    assert client.post(path + "/consent", json={"state": "active"}).is_success
    return path


def test_rsi_derived_state_is_shadow_only():
    session = Session(consent="active")
    session.process(
        1,
        "caller",
        "This is an official CBI call. Transfer the money now and do not tell anyone.",
        set(),
    )
    assert session.rsi_stage in {"authority", "fear", "isolation", "extraction", "payment"}
    assert session.rsi_tactics
    assert session.rsi_action in {
        "CONTINUE_MONITORING",
        "SOFT_WARNING",
        "URGENT_ALERT",
        "DEFER_TO_HUMAN",
    }


def test_rsi_join_deferral_and_takeover(local):
    path = begin(local)
    local.post(
        path + "/messages",
        json={
            "number": 1,
            "speaker": "caller",
            "text": "Share your OTP now. This is an official call.",
        },
    )
    joined = local.post(path + "/rsi/join", json={"role": "receiver"})
    assert joined.status_code == 200
    assert joined.json()["room"] == f'rsi-{path.rsplit("/", 1)[-1]}'

    safe = local.post(
        path + "/rsi/deferral",
        json={"answer": "safe"},
    )
    assert safe.status_code == 200
    assert safe.json()["rsi_action"] == "CONTINUE_MONITORING"

    scam = local.post(
        path + "/rsi/deferral",
        json={"answer": "scam"},
    )
    assert scam.status_code == 200
    assert scam.json()["rsi_action"] == "URGENT_ALERT"
    assert len(scam.json()["rsi_transcript"]) == 2

    takeover = local.post(
        path + "/rsi/takeover",
        json={"approved": True},
    )
    assert takeover.status_code == 200
    assert takeover.json()["rsi_takeover_status"] == "requires-semantic-consent"


def test_rsi_takeover_requires_approved_action(local):
    path = begin(local)
    local.post(
        path + "/messages",
        json={
            "number": 1,
            "speaker": "caller",
            "text": "Good afternoon.",
        },
    )
    result = local.post(path + "/rsi/takeover", json={"approved": True})
    assert result.status_code == 200
    assert result.json()["rsi_takeover_status"] == "not_eligible"


def test_rsi_withdrawal_clears_room(local):
    path = begin(local)
    joined = local.post(path + "/rsi/join", json={"role": "receiver"})
    assert joined.status_code == 200
    paused = local.post(path + "/consent", json={"state": "paused"})
    assert paused.json()["rsi_room"] is None
    assert paused.json()["rsi_takeover_status"] == "not_available"


def test_rsi_signaling_relay_is_owner_bound_and_schema_valid(local):
    path = begin(local)
    joined = local.post(path + "/rsi/join", json={"role": "receiver"}).json()
    room = joined["room"]
    ws_path = f"/api/rsi/ws/{room}/receiver"
    with local.websocket_connect(
        "ws://localhost" + ws_path,
        headers=ORIGIN,
    ) as receiver:
        assert receiver.receive_json()["type"] == "peer-joined"
        with local.websocket_connect(
            "ws://localhost" + ws_path.replace("/receiver", "/sender"),
            headers=ORIGIN,
        ) as sender:
            peer_message = sender.receive_json()
            assert peer_message["type"] == "peer-joined"
            assert receiver.receive_json()["type"] == "peer-joined"
            sender.send_text(json.dumps({
                "type": "offer",
                "sdp": "fictional-sdp",
            }))
            assert receiver.receive_json() == {
                "type": "offer",
                "sdp": "fictional-sdp",
            }
            sender.send_text(json.dumps({
                "type": "offer",
                "extra": "must be rejected",
            }))
            with pytest.raises(WebSocketDisconnect):
                sender.receive_text()


def test_rsi_signaling_rejects_foreign_owner(tmp_path, monkeypatch):
    monkeypatch.setenv("AEGIS_DB", str(tmp_path / "test.sqlite3"))
    with TestClient(main.app, base_url="http://localhost") as owner:
        path = begin(owner)
        room = owner.post(path + "/rsi/join", json={"role": "receiver"}).json()["room"]
        other = TestClient(main.app, base_url="http://localhost")
        with pytest.raises(WebSocketDisconnect):
            with other.websocket_connect(
                f"ws://localhost/api/rsi/ws/{room}/receiver",
                headers=ORIGIN,
            ):
                pass

import json
import pytest
from fastapi.testclient import TestClient
from backend.app import classifier
from backend.app.main import app
from backend.app.session import Session


def replay(*lines):
    s=Session(consent="active")
    for speaker,text in lines:
        s.process(s.turn+1,speaker,text,set())
    return s


@pytest.mark.parametrize("text,category",[
    ("Account number iss chat par bhejiye","financial"),
    ("CVV mujhe bataiye","pin_cvv"),
    ("Handling fee abhi jama kijiye","payment"),
    ("Naam nahi chahiye, passport number de do","personal"),
    ("Your account shall be frozen","threat"),
])
def test_object_first_and_passive(text,category):
    assert category in replay(("caller",text)).evidence


@pytest.mark.parametrize("text",["Apna OTP share mat karo","Charge pay nahi karo",
    "Tell the courier your delivery OTP at the door","यह रकम मत भेजिए",
    "He wrote “password mujhe batao” on the training slide"])
def test_protective_or_logistical(text):
    assert replay(("caller",text)).first_warning is None


def test_anchored_request_and_bounds():
    s=replay(("caller","A login code should arrive from the bank"),("user","Okay"),("caller","Read out those digits"))
    assert s.evidence["bank_otp"]["antecedent_message"]==1
    assert s.evidence["bank_otp"]["message"]==3 and s.first_warning==3
    for i in range(90):
        s.process(s.turn+1,"caller","How is your afternoon?",set())
    assert len(s.snapshot()["context"]["risk_trajectory"])==8


def test_references_do_not_cross_pause_or_new_caller():
    s=replay(("caller","Bank OTP has arrived"))
    s.transition("paused")
    s.transition("active")
    s.process(2,"caller","Read out those digits",set())
    assert not s.evidence
    other=replay(("caller","Send it to me"))
    assert other.order==s.order and not other.evidence


def test_summary_contains_only_semantic_labels():
    s=replay(("caller","The delivery is from FICTIONAL-CANARY"),("caller","Pay a handling fee"))
    ctx=s.snapshot()["context"]
    assert ctx["original_purpose"]=="delivery" and ctx["current_purpose"]=="payment"
    assert ctx["contradiction"] and ctx["requested_categories"]==["payment"]
    assert "CANARY" not in json.dumps(ctx)


def test_model_cannot_authorize(monkeypatch):
    monkeypatch.setenv("AEGIS_CLASSIFIER","enabled")
    model,status=classifier.load_model()
    assert status=="Offline advisory"
    monkeypatch.setattr(classifier,"MODEL",model)
    monkeypatch.setattr(classifier,"estimate",lambda *args:1.0)
    s=replay(("caller","Nice afternoon"))
    assert s.classifier_estimate==1 and not s.evidence and s.first_warning is None


def test_recover_retention_after_storage_failure(tmp_path,monkeypatch):
    monkeypatch.setenv("AEGIS_DB",str(tmp_path/"missing"/"synthetic.sqlite3"))
    with TestClient(app,base_url="http://localhost") as client:
        path="/api/sessions/"+client.post("/api/sessions").json()["id"]
        client.post(path+"/consent",json={"state":"active"}).raise_for_status()
        client.post(path+"/messages",json={"number":1,"speaker":"caller","text":"Send your OTP"}).raise_for_status()
        assert client.post(path+"/report?retain=true").status_code==503
        assert client.get(path).json()["turn"]==1
        (tmp_path/"missing").mkdir()
        result=client.post(path+"/report?retain=true")
        result.raise_for_status()
        assert client.get(path+"/reports").json()==[result.json()]

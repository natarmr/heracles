"""Control server tests — mock source/LLM, localhost only."""
import pytest
fastapi = pytest.importorskip("fastapi")
TestClient = pytest.importorskip("fastapi.testclient").TestClient
from repcoach.server import create_app
import os, time

def client():
    return TestClient(create_app())

def test_start_status_summary_mock():
    c = client()
    r = c.post("/start", json={"exercise": "squat", "strictness": "normal", "source": "mock"})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "started"
    # busy should 409
    r2 = c.post("/start", json={"exercise": "squat", "strictness": "normal", "source": "mock"})
    assert r2.status_code == 409
    # status while running or soon after
    time.sleep(0.3)
    s = c.get("/status")
    assert s.status_code == 200
    j = s.json()
    assert "state" in j
    # stop
    st = c.post("/stop")
    assert st.status_code in (200, 409)  # may already be stopped if mock finished quickly
    # summary after
    time.sleep(0.2)
    summ = c.get("/summary")
    # if still running, summary may be 404; retry
    if summ.status_code == 404:
        time.sleep(0.5)
        summ = c.get("/summary")
    assert summ.status_code == 200
    assert "recap" in summ.json()

def test_auth_when_token_set():
    os.environ["REPCOACH_SERVER_TOKEN"] = "secret123"
    c = client()
    r = c.post("/start", json={"exercise": "squat", "strictness": "easy", "source": "mock"})
    assert r.status_code == 401
    r2 = c.post("/start", json={"exercise": "squat", "strictness": "easy", "source": "mock"}, headers={"Authorization": "Bearer secret123"})
    assert r2.status_code in (200, 409)
    # cleanup
    c.post("/stop", headers={"Authorization": "Bearer secret123"})
    # clear token for other tests
    del os.environ["REPCOACH_SERVER_TOKEN"]
    time.sleep(0.3)

def test_strictness_mapping():
    c = client()
    for strict in ["easy", "normal", "strict"]:
        r = c.post("/start", json={"exercise": "squat", "strictness": strict, "source": "mock"})
        if r.status_code == 200:
            assert r.json()["thresholds"]["down_deg"] in (120,125,130)
            c.post("/stop")
            time.sleep(0.2)
        elif r.status_code == 409:
            c.post("/stop")
            time.sleep(0.3)
            r = c.post("/start", json={"exercise": "squat", "strictness": strict, "source": "mock"})
            assert r.status_code == 200
            c.post("/stop")
            time.sleep(0.2)
    # bad strictness
    r = c.post("/start", json={"exercise": "squat", "strictness": "hard", "source": "mock"})
    assert r.status_code == 400

"""Demo service tests: real HTTP calls against a real local uvicorn instance.

The fixture starts ``uvicorn main:app`` as a subprocess on 127.0.0.1:8001,
waits for /health, yields an httpx client, then terminates the server.
No mocks of the app itself — these are end-to-end checks of the documented
behaviour in demo/README.md.
"""

import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

BASE_URL = "http://127.0.0.1:8001"
DEMO_DIR = str(Path(__file__).resolve().parent.parent)


@pytest.fixture(scope="module")
def client():
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "main:app",
         "--host", "127.0.0.1", "--port", "8001"],
        cwd=DEMO_DIR,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        with httpx.Client(base_url=BASE_URL, timeout=10.0, trust_env=False) as c:
            deadline = time.time() + 20
            while time.time() < deadline:
                try:
                    if c.get("/health").status_code == 200:
                        break
                except httpx.HTTPError:
                    pass
                time.sleep(0.25)
            else:
                pytest.fail("demo uvicorn instance did not become healthy in 20s")
            # Ensure a clean starting state for the toggle tests.
            c.post("/admin/toggle-down", json={"down": False})
            yield c
            c.post("/admin/toggle-down", json={"down": False})
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "service": "sentinelops-demo"}


def test_ok_is_fast_and_200(client):
    start = time.monotonic()
    r = client.get("/ok")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}
    assert time.monotonic() - start < 1.0


def test_slow_takes_about_two_seconds(client):
    start = time.monotonic()
    r = client.get("/slow")
    elapsed = time.monotonic() - start
    assert r.status_code == 200
    assert r.json()["delay_seconds"] == 2
    assert elapsed >= 1.9, f"/slow returned too fast: {elapsed:.2f}s"


def test_error_is_500(client):
    r = client.get("/error")
    assert r.status_code == 500
    assert r.json()["detail"] == "simulated error"


def test_flaky_is_deterministic(client):
    assert client.get("/flaky").status_code == 200
    assert client.get("/flaky?fail=0").status_code == 200
    assert client.get("/flaky?fail=1").status_code == 500
    # Back to 200 — no randomness, no stuck state.
    assert client.get("/flaky").status_code == 200


def test_down_toggle_round_trip(client):
    assert client.get("/down").status_code == 200
    r = client.post("/admin/toggle-down", json={"down": True})
    assert r.status_code == 200 and r.json() == {"down": True}
    assert client.get("/down").status_code == 503
    r = client.post("/admin/toggle-down", json={"down": False})
    assert r.status_code == 200 and r.json() == {"down": False}
    assert client.get("/down").status_code == 200


def test_toggle_down_rejects_bad_body(client):
    r = client.post("/admin/toggle-down", json={"down": "yes"})
    assert r.status_code == 422

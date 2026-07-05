from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health_endpoint():
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert "status" in data


def test_root_html():
    resp = client.get("/")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]


def test_query_no_text():
    resp = client.post("/query", json={"question": ""})
    assert resp.status_code == 400


def test_ingest_no_file():
    resp = client.post("/ingest")
    assert resp.status_code == 422

from pathlib import Path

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


def test_ingest_txt():
    path = Path("tests/test_doc.txt")
    path.write_text("Hello world. This is a test document.", encoding="utf-8")
    try:
        resp = client.post("/ingest", files={"file": ("test_doc.txt", path.read_bytes(), "text/plain")})
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "indexed"
        assert data["chunks"] >= 1
        assert "id" in data
    finally:
        path.unlink(missing_ok=True)


def test_list_documents():
    resp = client.get("/documents")
    assert resp.status_code == 200
    data = resp.json()
    assert "documents" in data
    assert "count" in data


def test_delete_nonexistent():
    resp = client.delete("/documents/nonexistent-id")
    assert resp.status_code == 404

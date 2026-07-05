"""Full pipeline test using FastAPI TestClient (avoids httpx multipart issues)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["LLM_MODEL"] = "qwen2.5-coder:1.5b"

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

# 1. Health
r = client.get("/health")
print("Health:", r.json())

# 2. Upload
doc_content = """
Perusahaan: PT Teknologi Cerdas Indonesia

Profil Perusahaan
PT Teknologi Cerdas Indonesia adalah perusahaan teknologi yang berfokus pada pengembangan solusi kecerdasan buatan untuk bisnis UKM di Indonesia. Perusahaan didirikan pada tahun 2020 oleh Andi Pratama.

Produk Utama
Produk utama mereka adalah platform analitik AI untuk bisnis UKM yang bernama SmartBiz. Platform ini membantu UKM menganalisis data penjualan, memprediksi tren pasar, dan memberikan rekomendasi bisnis secara otomatis.

Visi dan Misi
Visi perusahaan adalah menjadi platform AI nomor satu untuk UKM di Asia Tenggara. Misi mereka adalah mendemokratisasi akses teknologi AI untuk semua bisnis kecil dan menengah.
"""

r = client.post("/ingest", files={"file": ("company-profile.txt", doc_content.encode(), "text/plain")})
print("\nUpload:", r.json())
assert r.json()["filename"] == "company-profile.txt", f"Filename mismatch: {r.json()['filename']}"
doc_id = r.json()["id"]
print(f"Doc ID: {doc_id}")

# 3. List documents
r = client.get("/documents")
print("\nDocuments:", r.json())
assert len(r.json()["documents"]) > 0

# 4. Get chunks
r = client.get(f"/documents/{doc_id}/chunks")
print(f"\nChunks for {doc_id}:", r.json()["total_chunks"], "chunks")

# 5. Query
r = client.post("/query", json={"question": "Apa produk utama PT Teknologi Cerdas Indonesia?", "top_k": 3})
data = r.json()
print(f"\nQuery:")
print(f"  Question: Apa produk utama PT Teknologi Cerdas Indonesia?")
print(f"  Answer: {data['answer'][:400]}")
print(f"  Sources: {[(s['filename'], round(s['score'], 3)) for s in data['sources']]}")
print(f"  Tokens: {data['tokens_used']}")

# 6. Chat with streaming
print(f"\nChat streaming test:")
r = client.post("/chat/stream", json={"message": "Siapa pendiri perusahaan ini?", "top_k": 3})
# Collect all SSE events
full_text = ""
for line in r.text.split("\n"):
    if line.startswith("data: "):
        import json
        event = json.loads(line[6:])
        if event["type"] == "token":
            full_text += event["content"]
        elif event["type"] == "sources":
            print(f"  Sources: {[s['filename'] for s in event['sources']]}")
        elif event["type"] == "done":
            pass
print(f"  Streaming answer: {full_text[:300]}")

# 7. Delete document
r = client.delete(f"/documents/{doc_id}")
print(f"\nDelete:", r.json())

print("\n=== ALL TESTS PASSED ===")

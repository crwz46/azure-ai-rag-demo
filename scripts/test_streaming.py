import httpx, json

r = httpx.post("http://127.0.0.1:8000/chat/stream",
    json={"message": "Apa produk utama PT Teknologi Cerdas Indonesia?", "top_k": 3},
    timeout=120)

lines = r.text.split("\n")
events = [json.loads(l[6:]) for l in lines if l.startswith("data: ")]

for e in events:
    t = e["type"]
    if t == "token":
        print(e["content"], end="", flush=True)
    elif t == "sources":
        filenames = [s["filename"] for s in e["sources"]]
        print(f"\n[Sources: {filenames}]")
    elif t == "done":
        print(f"\n[DONE - {len(e['full'])} chars]")
    elif t == "error":
        print(f"\n[ERROR: {e['content']}]")

import copy
import hashlib
import json
import threading
import urllib.request
from collections import Counter
from pathlib import Path

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "qwen3:8b"
CACHE = Path("data/llm_cache.jsonl")

# answers are cached so re-running the evaluation doesn't repeat the same calls
_lock = threading.Lock()
_cache = {}
if CACHE.exists():
    for line in CACHE.read_text().splitlines():
        r = json.loads(line)
        _cache[r["key"]] = r["answer"]

calls = 0  # real (uncached) calls, for the cost numbers
asked = Counter()  # every request, cached or not, by kind: what a run costs without the cache


def ask(prompt, schema, model=MODEL, think=False):
    """Sends one prompt and returns the JSON answer as a dict, shaped by `schema`.

    think=True lets the model reason before answering: better on hard cases, roughly 20x slower.
    """
    global calls
    with _lock:
        asked["think" if think else "fast"] += 1
    # think only joins the key when on, so answers cached before it existed stay valid
    key = hashlib.sha256(json.dumps([model, prompt, schema] + ([True] if think else [])).encode()).hexdigest()
    if key in _cache:
        return copy.deepcopy(_cache[key])  # callers may change the answer; the cache must not change with it
    body = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "format": schema,
        "think": think,
        "stream": False,
        "options": {"temperature": 0},
    }
    req = urllib.request.Request(OLLAMA_URL, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    answer = json.loads(json.loads(urllib.request.urlopen(req, timeout=600).read())["message"]["content"])
    with _lock:
        calls += 1
        _cache[key] = answer
        with CACHE.open("a") as f:
            f.write(json.dumps({"key": key, "answer": answer}, ensure_ascii=False) + "\n")
    return copy.deepcopy(answer)

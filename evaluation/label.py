"""Local labeling page. Run: python -m evaluation.label, then open http://127.0.0.1:8766

Labels go to evaluation/labels.jsonl (committed, the evaluation needs them).
Notes go to notes/label_notes.jsonl (gitignored, my own reasoning).
Both files are append-only; the latest line for a (query, company) pair wins.
"""
import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from evaluation.pool import load_or_build_pool
from qualifier.data import load_companies

LABELS = Path("evaluation/labels.jsonl")
NOTES = Path("notes/label_notes.jsonl")
QUERIES = Path("evaluation/queries.json")
VALID = {"match", "partial", "no"}


def _read(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line] if path.exists() else []


def read_labels():
    labels = {}
    for r in _read(LABELS):
        labels.setdefault(r["query_id"], {})[r["company_id"]] = {"label": r["label"], "note": ""}
    for r in _read(NOTES):
        if r["company_id"] in labels.get(r["query_id"], {}):
            labels[r["query_id"]][r["company_id"]]["note"] = r["note"]
    return labels


def _append(path, record):
    path.parent.mkdir(exist_ok=True)
    with path.open("a") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def make_handler(queries, pool, companies):
    page = Path("evaluation/label.html").read_bytes()

    class Handler(BaseHTTPRequestHandler):
        def _send(self, body, ctype):
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.end_headers()
            self.wfile.write(body if isinstance(body, bytes) else body.encode())

        def do_GET(self):
            if self.path == "/":
                self._send(page, "text/html; charset=utf-8")
            elif self.path == "/card.js":
                self._send(Path("analysis/card.js").read_bytes(), "text/javascript")
            elif self.path == "/api/data":
                data = {"queries": queries, "pool": pool, "companies": companies, "labels": read_labels()}
                self._send(json.dumps(data), "application/json")
            else:
                self.send_error(404)

        def do_POST(self):
            if self.path != "/api/label":
                return self.send_error(404)
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            qid, cid, label = body.get("query_id"), body.get("company_id"), body.get("label")
            if label not in VALID or cid not in pool.get(qid, []):
                return self.send_error(400)
            old_note = read_labels().get(qid, {}).get(cid, {}).get("note", "")
            note = str(body.get("note") or "").strip()[:500]
            now = time.strftime("%Y-%m-%dT%H:%M:%S")
            _append(LABELS, {"query_id": qid, "company_id": cid, "label": label, "time": now})
            if note != old_note:  # also records a cleared note
                _append(NOTES, {"query_id": qid, "company_id": cid, "note": note, "time": now})
            self._send('{"ok": true}', "application/json")

        def log_message(self, *args):
            pass

    return Handler


def main(port=8766):
    df = load_companies()
    queries = json.loads(QUERIES.read_text())
    pool = load_or_build_pool(df, queries)
    in_pool = df[df.id.isin({cid for ids in pool.values() for cid in ids})]
    companies = {r["id"]: r for r in json.loads(in_pool.to_json(orient="records"))}
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(queries, pool, companies))
    print(f"labeling page: http://127.0.0.1:{port}")
    server.serve_forever()


if __name__ == "__main__":
    main()

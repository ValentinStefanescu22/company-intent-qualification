"""Compares the system with two baselines on the hand labels.

Baseline A: the LLM reads each company with a plain prompt. No parser, no field checks, no ranking.
Baseline B: embeddings only. A company matches if its similarity to the query is above a threshold picked on the
tune queries.

    python -m evaluation.compare run [query ids...]   # runs the system and baseline A, saves to data/runs.json
    python -m evaluation.compare report [tune|test]
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from evaluation.label import read_labels
from evaluation.pool import load_or_build_pool
from qualifier import llm
from qualifier.data import load_companies
from qualifier.embeddings import company_vectors, embed
from qualifier.judge import profile
from qualifier.pipeline import qualify

RUNS = Path("data/runs.json")
# wall-clock seconds per call, measured on this Mac (qwen3:8b, 2 calls in parallel)
FAST_S, THINK_S = 4.9, 40

PLAIN_PROMPT = """Does this company match the search query?
Answer "match" if it clearly does, "partial" if it only partly does or the profile can't confirm part of the query,
"no" otherwise.

Query: "{query}"

Company profile:
{profile}
"""
PLAIN_SCHEMA = {"type": "object", "properties": {"label": {"enum": ["match", "partial", "no"]}}, "required": ["label"]}


def baseline_a(query, rows):
    ask = lambda r: llm.ask(PLAIN_PROMPT.format(query=query, profile=profile(r)), PLAIN_SCHEMA)["label"]
    with ThreadPoolExecutor(2) as pool:
        return list(pool.map(ask, rows))


def run(qids):
    df = load_companies()
    vecs = company_vectors(df)
    by_id = df.set_index("id", drop=False)
    queries = json.load(open("evaluation/queries.json"))
    pool, labels = load_or_build_pool(df, queries), read_labels()
    runs = json.loads(RUNS.read_text()) if RUNS.exists() else {}
    for q in queries:
        if qids and q["id"] not in qids:
            continue
        before = llm.asked.copy()
        results, _, _ = qualify(q["query"], df, vecs)
        used = llm.asked - before
        runs.setdefault("system", {})[q["id"]] = {
            "pred": {r["id"]: r["label"] for r in results}, "fast": used["fast"], "think": used["think"]}

        # baseline A only needs to read the companies that are (or will be) labeled
        ids = list(dict.fromkeys(pool[q["id"]] + list(labels.get(q["id"], {}))))
        preds = baseline_a(q["query"], [by_id.loc[c] for c in ids])
        # in real use it reads every company, so that's its cost
        runs.setdefault("baseline_a", {})[q["id"]] = {"pred": dict(zip(ids, preds)), "fast": len(df), "think": 0}
        RUNS.write_text(json.dumps(runs, indent=1))
        print(q["id"], "done", dict(used), flush=True)


def prf(pairs):
    """pairs of (is it really a hit, did the method say hit) -> precision, recall, F1"""
    tp = sum(t and p for t, p in pairs)
    fp = sum(p and not t for t, p in pairs)
    fn = sum(t and not p for t, p in pairs)
    precision = tp / (tp + fp) if tp + fp else 0
    recall = tp / (tp + fn) if tp + fn else 0
    return precision, recall, 2 * precision * recall / (precision + recall) if precision + recall else 0


def report(split):
    df = load_companies()
    vecs = company_vectors(df)
    queries = json.load(open("evaluation/queries.json"))
    labels, runs = read_labels(), json.loads(RUNS.read_text())
    sims = {q["id"]: dict(zip(df.id, vecs @ embed([q["query"]], "search_query: ")[0])) for q in queries}

    def pairs(qs, pred, positive):
        return [(t["label"] in positive, pred(q["id"], cid) in positive) for q in qs for cid, t in labels[q["id"]].items()]

    # baseline B's threshold is picked on the tune queries only, then reused unchanged
    tune = [q for q in queries if q["split"] == "tune" and q["id"] in labels]
    b_pred = lambda t: lambda qid, cid: "match" if sims[qid][cid] >= t else "no"
    threshold = max(np.arange(0.40, 0.85, 0.01), key=lambda t: prf(pairs(tune, b_pred(t), {"match", "partial"}))[2])

    qs = [q for q in queries if q["split"] == split and q["id"] in labels and q["id"] in runs["system"]]
    methods = {
        "system": lambda qid, cid: runs["system"][qid]["pred"].get(cid, "no"),
        "baseline A (LLM on all)": lambda qid, cid: runs["baseline_a"][qid]["pred"].get(cid, "no"),
        f"baseline B (embeddings, >= {threshold:.2f})": b_pred(threshold),
    }
    costs = {"system": "system", "baseline A (LLM on all)": "baseline_a"}
    print(f"{split}: {len(qs)} queries, {sum(len(labels[q['id']]) for q in qs)} labeled companies\n")
    print(f"{'':38} {'match only (P / R / F1)':>24} {'match+partial (P / R / F1)':>28} {'LLM calls/query':>16} {'est. time':>10}")
    for name, pred in methods.items():
        strict = prf(pairs(qs, pred, {"match"}))
        lenient = prf(pairs(qs, pred, {"match", "partial"}))
        if name in costs:
            r = [runs[costs[name]][q["id"]] for q in qs]
            fast, think = np.mean([x["fast"] for x in r]), np.mean([x["think"] for x in r])
            calls, secs = f"{fast:.0f} + {think:.0f} think", f"{(fast * FAST_S + think * THINK_S) / 60:.0f} min"
        else:
            calls, secs = "0", "< 1 s"
        fmt = lambda m: " / ".join(f"{x:.2f}" for x in m)
        print(f"{name:38} {fmt(strict):>24} {fmt(lenient):>28} {calls:>16} {secs:>10}")

    print("\naccepted but not labeled yet (to label for a fair comparison):")
    for q in qs:
        sys_new = [c for c in runs["system"][q["id"]]["pred"] if c not in labels[q["id"]]]
        b_new = [c for c, s in sims[q["id"]].items() if s >= threshold and c not in labels[q["id"]]]
        print(f"  {q['id']}: system {len(sys_new)}, baseline B {len(b_new)}")


if __name__ == "__main__":
    {"run": lambda: run(sys.argv[2:]), "report": lambda: report(sys.argv[2] if len(sys.argv) > 2 else "tune")}[sys.argv[1]]()

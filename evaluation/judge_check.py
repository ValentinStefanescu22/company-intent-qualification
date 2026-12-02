"""Runs the LLM judge on every labeled company and compares it with the hand labels.

The field gate is applied as in the pipeline, but not the ranking, so every labeled company that passes the gate is judged.
    python -m evaluation.judge_check [query ids...]
"""
import json
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from evaluation.label import read_labels
from qualifier import llm
from qualifier.data import load_companies
from qualifier.judge import judge
from qualifier.parser import parse_query
from qualifier.pipeline import final_label, gate


def main(qids):
    df = load_companies().set_index("id", drop=False)
    queries = {q["id"]: q["query"] for q in json.load(open("evaluation/queries.json"))}
    labels = read_labels()
    confusion, wrong, rechecked = Counter(), [], [0]
    start = time.time()
    for qid in qids or sorted(labels):
        query, spec = queries[qid], parse_query(queries[qid])
        items = list(labels[qid].items())
        gates = [gate(df.loc[cid], spec) for cid, _ in items]

        def verdict(i):
            fails, missing = gates[i]
            if fails:
                return "no", "fails " + ", ".join(fails)
            v = judge(query, spec, df.loc[items[i][0]])
            rechecked[0] += v["rechecked"]
            return final_label(missing, v["label"]), v["reason"]

        with ThreadPoolExecutor(2) as pool:
            verdicts = list(pool.map(verdict, range(len(items))))
        for (cid, truth), (label, reason) in zip(items, verdicts):
            confusion[truth["label"], label] += 1
            if truth["label"] != label:
                wrong.append((qid, df.loc[cid].operational_name, truth["label"], label, reason))

    total = sum(confusion.values())
    agree = sum(n for (t, p), n in confusion.items() if t == p)
    print(f"agreement: {agree}/{total} = {agree / total:.0%}   llm calls: {llm.calls}   rechecked: {rechecked[0]}   {time.time() - start:.0f}s\n")
    print("hand label -> judge:  " + "   ".join(f"{t}->{p}: {n}" for (t, p), n in sorted(confusion.items())))
    print()
    for w in wrong:
        print(" | ".join(map(str, w)))


if __name__ == "__main__":
    main(sys.argv[1:])

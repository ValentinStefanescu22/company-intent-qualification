"""Finds the companies that match a natural-language query.

    python solution.py "Pharmaceutical companies in Switzerland"
    python solution.py "..." --json
"""
import argparse
import json
import time

from qualifier import llm
from qualifier.data import load_companies
from qualifier.embeddings import company_vectors
from qualifier.pipeline import qualify


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("query")
    ap.add_argument("--data", default="data/companies.jsonl")
    ap.add_argument("--max-judged", type=int, default=50, help="most companies sent to the LLM judge")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    start = time.time()
    df = load_companies(args.data)
    results, spec, stats = qualify(args.query, df, company_vectors(df), args.max_judged)
    stats.update(llm_calls=llm.calls, seconds=round(time.time() - start, 1))

    if args.json:
        print(json.dumps({"query": args.query, "spec": spec, "stats": stats, "results": results}, indent=2, ensure_ascii=False))
        return
    print(f"{args.query}\n{stats}\n")
    if spec["unverifiable"]:
        print(f"Can't be checked from company profiles: {', '.join(spec['unverifiable'])}\n")
    if spec["unchecked_regions"]:
        print(f"Location not filtered, region not known: {', '.join(spec['unchecked_regions'])}\n")
    for r in results:
        missing = f" (missing: {', '.join(r['missing'])})" if r["missing"] else ""
        print(f"{r['label']:7}  {r['name']}  [{r['id']}]{missing}\n         {r['reason']}")


if __name__ == "__main__":
    main()

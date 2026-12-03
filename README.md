# company-intent-qualification

Decides which companies truly match a user's query (Veridion Intent Qualification assignment).
Design, results and failure modes are in WRITEUP.md.

## How it works

1. **Parser**: turns the query into hard conditions (countries, regions, employees, revenue, founding year,
   public or not), gives one sentence as description of the wanted company, and the parts no profile can show.
2. **Field gate**: drops companies that fail a hard condition. A missing field is not a fail.
3. **Ranking** (embeddings): sorts what's left by similarity to the description.
4. **Judge** (LLM, top 50 only): says what the company mainly does and how that relates to the query.
   Code maps the relation to match / partial / no.
5. **Re-check** (LLM in thinking mode): "match" verdicts for companies in sectors that usually sell *to* other
   industries (consulting, software, payments, machinery) are judged again.

## Layout

- `solution.py`: the entry point, runs one query or all of them.
- `results/`: the output for all 18 queries (the 12 from the brief and 6 held-out ones), one JSON file per query.
- `qualifier/`: the system, one file per step (`parser.py`, `pipeline.py` with the field gate, `embeddings.py`,
  `judge.py`), plus `llm.py` (Ollama calls and cache) and `data.py` (loading and cleaning).
- `evaluation/`: hand labels, test queries, the labeling page and the comparison with the baselines.
- `analysis/`: data exploration done before building.
- `tests/`: small checks for loading, the gate, regions and number parsing.

## Setup

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

Install [Ollama](https://ollama.com), then:

```bash
ollama pull qwen3:8b
ollama pull nomic-embed-text
OLLAMA_NUM_PARALLEL=2 OLLAMA_CONTEXT_LENGTH=4096 ollama serve
```

Put the provided `companies.jsonl` in `data/` (not committed).

## Run

```bash
.venv/bin/python solution.py "Pharmaceutical companies in Switzerland"
.venv/bin/python solution.py "..." --json
.venv/bin/python solution.py            # every query in evaluation/queries.json, saved to results/
```

The first run embeds all companies (cached in `data/company_emb.npz`). LLM answers are cached in `data/llm_cache.jsonl`,
so repeating a query is fast.

Each file in `results/` has the parsed query (`spec`), counters (`stats`: how many companies passed the gate, how
many were judged, LLM requests) and the accepted companies with their label, the reason and any missing field.

## Evaluation

Hand labels are in `evaluation/labels.jsonl`; queries in `evaluation/queries.json` (`tune`: the 12 queries from the
brief, used while building; `test`: 6 queries written afterwards, as a held-out check).

```bash
.venv/bin/python -m evaluation.judge_check            # judge vs hand labels
.venv/bin/python -m evaluation.compare run            # system and baseline A on every query (slow)
.venv/bin/python -m evaluation.compare report test    # precision / recall / cost table
.venv/bin/python -m evaluation.label                  # labeling page at http://127.0.0.1:8766
.venv/bin/python -m pytest
```

## Data exploration

```bash
.venv/bin/python analysis/explore.py
```

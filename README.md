# company-intent-qualification

Decides which companies truly match a user's query (Veridion Intent Qualification assignment).
Design, results and failure modes are in WRITEUP.md.

## How it works

1. **Parser** (1 LLM call): turns the query into hard conditions (countries, regions, employees, revenue, founding year,
   public or not), a one-sentence description of the wanted company, and the parts no profile can show.
2. **Field gate** (code): drops companies that fail a hard condition. A missing field is not a fail.
3. **Ranking** (embeddings): sorts what's left by similarity to the description.
4. **Judge** (LLM, top 50 only): says what the company mainly does and how that relates to the query.
   Code maps the relation to match / partial / no.
5. **Re-check** (LLM in thinking mode): "match" verdicts for companies in sectors that usually sell *to* other
   industries (consulting, software, payments, machinery) are judged again.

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
```

The first run embeds all companies (cached in `data/company_emb.npz`). LLM answers are cached in `data/llm_cache.jsonl`,
so repeating a query is fast.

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

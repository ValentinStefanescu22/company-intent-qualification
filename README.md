# company-intent-qualification

Decides which companies truly match a user's query (Veridion Intent Qualification assignment).

## Setup
```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```
Put the provided `companies.jsonl` in `data/` (not committed).

## Data exploration
```bash
.venv/bin/python analysis/explore.py
```

## Labeling
```bash
.venv/bin/python -m evaluation.label
```
Then open http://127.0.0.1:8766. Needs Ollama running with `nomic-embed-text` the first time (to pick which companies to label).

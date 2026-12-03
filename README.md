# company-intent-qualification

Decides which companies truly match a user's query (Veridion Intent Qualification assignment).
Design, results and failure modes are in WRITEUP.md.

**To see results without installing anything:** open `results/`. There is one file per query (the 12 from the brief
and 6 held-out ones), with every company the system accepted, its label (match or partial) and the reason.

## Usage

You need Python 3.10+ and about 6 GB of disk space for the two local models. Nothing is paid, and no API key is needed.

**1. Get the code and install the Python packages**

```bash
git clone https://github.com/ValentinStefanescu22/company-intent-qualification.git
cd company-intent-qualification
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

**2. Add the data.** Put the provided `companies.jsonl` in the `data/` folder (it isn't committed).

**3. Install [Ollama](https://ollama.com) and download the two models**

```bash
ollama pull qwen3:8b
ollama pull nomic-embed-text
```

**4. Start Ollama** in a separate terminal and leave it open:

```bash
OLLAMA_NUM_PARALLEL=2 OLLAMA_CONTEXT_LENGTH=4096 ollama serve
```

(If the Ollama desktop app is already running, quit it first, or skip this step and accept its default settings.)

**5. Run a query** from the project folder:

```bash
.venv/bin/python solution.py "Pharmaceutical companies in Switzerland"
```

Output looks like this:

```
Pharmaceutical companies in Switzerland
{'companies': 457, 'passed_gate': 43, 'judged': 43, 'rechecked': 1, 'llm_requests': {'fast': 44, 'think': 1}, ...}

match    MSD  [msd.ch]
         Mainly: Develops, manufactures, and commercializes pharmaceutical products and vaccines (core, from core_offerings)
match    IBSA  [ibsagroup.com]
         Mainly: Pharmaceutical product development and distribution (core, from core_offerings)
...
```

Each line is a company the system accepted: `match` or `partial`, its name and website, what it mainly does, and the
profile field the decision came from. Companies judged `no` are not shown. Above the list it also says when part of the
query can't be checked from a profile (like "generally-loved CEO"), or when a region isn't known and location wasn't filtered.

**Other ways to run it**

```bash
.venv/bin/python solution.py "..." --json   # the same result as JSON
.venv/bin/python solution.py                # every query in evaluation/queries.json, saved to results/
```

**How long it takes.** On a laptop a new query takes about 5–10 minutes: the local model judges up to 50 companies.
The first run also embeds all companies once (a few minutes). Both are cached in `data/`, so repeating a query is instant.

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
- `results/`: the output for all 18 queries, one JSON file per query: the parsed query (`spec`), counters (`stats`:
  how many companies passed the gate, how many were judged, LLM requests) and the accepted companies.
- `qualifier/`: the system, one file per step (`parser.py`, `pipeline.py` with the field gate, `embeddings.py`,
  `judge.py`), plus `llm.py` (Ollama calls and cache) and `data.py` (loading and cleaning).
- `evaluation/`: hand labels, test queries, the labeling page and the comparison with the baselines.
- `analysis/`: data exploration done before building.
- `tests/`: small checks for loading, the gate, regions and number parsing.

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

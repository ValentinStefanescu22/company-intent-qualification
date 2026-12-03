# Writeup

## Approach

The approach I went for combines the two Baseline solutions and the result is an efficient and fast system with pretty good results.
In the code there are 5 main components, they are independent and are used sequentially:

1. **Parser**. The parser is just one LLM call and its role is to transform the query into structured conditions, like countries and regions, revenue, and all the other deterministic fields. It also gives one sentence describing the wanted company, and lists the parts of the query that cannot be verified just from the company profile (like the "fast-growing" example you gave, or the "generally loved CEO" that I used myself).
2. **Field gate**. Its role is to get rid of the bulk of the companies that clearly fail a hard condition. For example, if the query wants companies founded after 2015 (among other things), then all companies founded before that are removed from the pool, even if they meet all the other conditions. But when the field is missing, dropping the company would not be fair, so it is just flagged.
3. **Embedding ranking**. The companies that are left are sorted by similarity between the company's own text and the description given in Step 1 (by the Parser). The companies that miss important fields are ranked slightly lower.
4. **Judge**. An LLM judges the top 50. It says what the company mainly does and picks how that relates to the query: core, secondary, generic, serves, unrelated. Then the code maps that to a match/partial/no. Initially I asked it for the verdict directly, but asking for the relation instead raised agreement with my labels from 77% to 88%. Also, the judge uses only the company profile from the dataset, so every decision can be traced back to a field.
5. **Re-checker for hard cases**. The same LLM, but this time in "thinking" mode. If the judge gives a core verdict to a company in a sector that usually sells to other industries (software, consulting, payments, machinery, read from its industry code), the company is judged again with reasoning on. The fast judge confuses these more often. For example, in the query you gave about pharma companies in Switzerland, serving pharma companies and being a pharma company are completely different things. This raised agreement to 89%.

A match with a missing relevant field is lowered to partial, since it can't be a clear match if a condition couldn't be checked.

Everything runs locally (qwen3:8b and nomic-embed-text in Ollama), so it's free.

The output for all 18 queries (the 12 from the brief and my 6) is in `results/`, one file per query: each accepted
company with its label (match or partial), the reason, and any hard field that was missing.

I designed it like this because each step is cheaper than the next one, and each one makes the list shorter before the next one sees it. The cheap steps (code and embeddings) can't tell "is a logistics company" from "sells forklifts to logistics companies", but they are good at throwing away the obvious no's. The LLM can tell the difference, but it's slow and expensive, so it only sees the 50 companies where its judgement actually changes the answer.

## How I measured it

- **Labels.** I wrote down what counts as a match for each of the 12 queries in the brief, then labeled 280 companies
  (about 23 per query: the most similar ones, some from the middle, some random). The judging rules I wrote down
  while labeling became the judge prompt, phrased in a way to be applicable to any query, not just to these 12.
- **Held-out test.** After the system was built, I wrote 6 new queries and labeled 120 more companies without looking
  at the system's answers:
  t01 "Security companies in Western Europe", t02 "Companies with a generally-loved CEO and above 10,000 employees in the US",
  t03 "Only B2C companies with at least 1B revenue", t04 "Oil and gas companies in Eastern Europe",
  t05 "Public companies founded before 2005 that use green energy", t06 "Companies that could supply car parts for a D2C brand".
  The code was frozen before running them, apart from two parser fixes described below. Later I also labeled the 31
  companies the system accepted as a match that weren't labeled yet (151 total).
- **Baselines.** A: the plain LLM prompt on every company (457 calls per query). B: embeddings only, with the
  similarity threshold that scored best on the tune queries.

| | Tune, match P / R / F1 | Test, match P / R / F1 | Test, match+partial F1 | LLM calls / query | Time / query |
|---|---|---|---|---|---|
| **System** | 0.88 / 0.93 / 0.90 | 0.95 / 0.87 / 0.91 | 0.85 | ~47 | 5–11 min |
| A: LLM on every company | 0.87 / 0.77 / 0.82 | 0.94 / 0.38 / 0.54 | 0.66 | 457 | ~37 min |
| B: embeddings only | 0.62 / 0.93 / 0.74 | 0.27 / 0.40 / 0.32 | 0.41 | 0 | < 1 s |

Of course, all of this was run on my personal laptop, so the times are slow in absolute terms. But the ratio still matters, as my system makes about a tenth of the calls that Baseline A makes while keeping the accuracy.

Besides the 12 queries given by you, I also tested with the 6 queries I wrote myself. In practice this was not as good as I thought, because the company dataset is pretty small and didn't cover the industries some of my queries had. But anyway, this is what I discovered:
- On new queries the system finds more than twice as many real matches as asking the LLM about every company,
  at a tenth of the cost, with about the same precision.
- Baseline A's weakness is the parts of a query no profile can show. t02 contains "generally loved CEO", which no profile can confirm, and Baseline A found 0 of the 9 matches: it called 7 of them partial and 2 no. The system's parser flags that part as uncheckable and judges the rest. Baseline A also calls many wrong companies partial.
- Baseline B's threshold doesn't carry over to new queries. The same threshold that worked on tune accepted over 100 companies for
  t05. A similarity score means "close in topic", and how close is close enough changes with every query.
- The system's test recall is probably too high. The 31 companies I labeled later were all ones the system had called a match,
  so the real matches it missed outside the labeled companies are still unknown. On only the first 120 labels its recall was 0.63.
  The comparison with Baseline A is still fair, because A judged all 151 labeled companies too.
- The data is small. Before the region fix the system missed all 6 t04 matches, and that one query pulled total test
  recall down to 0.38. Per-query results matter more than the totals.

## Tradeoffs

My goal was precision first (when the system says match, it should be right), then a fixed and low cost per query. Recall comes after that: a company the system returns wrongly costs the user trust, a company it misses they may still find some other way.

- **Hard gate vs soft scoring.** The gate (2nd step) is fast and exact, but a wrong condition is final and silent: a company
  dropped there never reaches the judge. For one of my test queries I asked for companies in Eastern Europe, and all the companies based in Romania were excluded, which is definitely wrong. So I made the gate's inputs safer (region tables, numbers read from the query text, etc).
- **Judging only the top 50.** This keeps the cost fixed per query, no matter the size of the dataset. But for a larger dataset, there could be more than 50 matches.
- **Re-checking only some verdicts.** Thinking mode is about 8x slower per call. Re-checking every verdict would make a query take about 30 minutes. How many companies are double checked depends on the query: from 0 on most queries up to 49 on a software query (q07), where almost every candidate is a software company.
- **Profile only.** The judge ignores what the model knows about a company from outside the dataset. It loses some real matches with poor profiles, but every answer can be explained from the data, and my labels were made the same way.
- **A local model.** Free and private, but slow and weaker than a hosted model. A bigger model would likely fix
  some judge errors; I didn't test that.
- **Three labels, not two.** The "Partial" label carries real information (secondary activity, missing field), but it is the
  least reliable output (see below).

## Error analysis

**The parser made the gate drop every real answer (t04, "Oil and gas companies in Eastern Europe").**
The first parser let the model list the countries of a region. Its list for Eastern Europe left out Romania, and all
the real answers in the data were Romanian. The gate removed them, and the system returned nothing correct, with nothing
in the output showing why. I fixed it by adding a regions table in code, drawn wide on purpose (a company kept wrongly
still has to pass the judge, one dropped wrongly is lost), and a region not in the table turns the location filter off
and says so in the output. t04 went from 13/20 to 17/20 correct. Because I fixed this after seeing a test query, t04 (and
t01, also a region query) are not really clean test queries anymore.

**Units were dropped ("revenue over $50 million" read as 50).** The model returned the number without "million", so
q05's revenue filter accepted every company with revenue above $50. Same family: "at least 1B" read as "more than".
I fixed it by making the number and the bound come from the query's own words. I found it by checking the parsed conditions for
every query, not from the metrics.

**Serving an industry vs being in it.** The most common judge error. Examples still wrong after the re-check:
STILL (makes forklifts) as a logistics company, Siegfried (contract manufacturer for pharma companies) as a pharma company.
The re-check fixed others (EasyKassa, a payment provider for e-shops, was called an e-commerce company).
Before choosing the industry-code flag I tried asking the same fast model a second, narrower question as the flag. It
caught 1 of 7 errors: the same model has the same blind spots. The flag has to come from outside the model.

**Flagged, but still judged (t05, "public companies founded before 2005 that use green energy").** I wrote this
query as a trap: no profile says what energy a company uses. I labeled it with the same rule as t02: the green-energy
part is reported as uncheckable, and every public company founded before 2005 is a match. Every company the system
returned passed both checks, and the parser did flag "use green energy". But the judge still leaned on the topic: it
gave a "match" to the energy-related ones (Vestas, Quanta, Romgaz) and only partial to Home Depot, Leidos and Walmart.
Flagging a part as uncheckable told the judge not to hold it against a company, but not to stop rewarding it.
While labeling I made the same mistake at first: I marked Vestas match and Tutor Perini no, then fixed my labels to follow the rule I'd written before. If a person mixes up "sells" and "uses" this easily, the model will too.

**Junk partials when nothing matches (t01, "Security companies in Western Europe").** The data has almost no physical
security companies. Instead of returning almost nothing, the system returned ~30 HR and IT companies as partial,
because "security" appears among their offerings (`secondary`). Matches are trustworthy, but partials are not, and they
are worst exactly when there's nothing to find. I documented this instead of fixing it to keep the test honest. The
fix I'd try: the judge has to quote the profile words that name the wanted thing, and no quote means no.

**The first labels missed most of the real answers.** Each test query started with 20 labeled companies. The system
also called 30 unlabeled companies a match, so I labeled those afterwards: 29 were real matches (all 14 on t03, all 7
on t02). Labels drawn from a small pool undercount the real answers, and they undercount them most for the method that
finds things outside the pool.

## Scaling to 100,000 companies

What grows with the dataset and what doesn't:

- **Gate:** a pandas filter, milliseconds even at 100k.
- **Embeddings:** each company is embedded once and cached. 100k companies is about 300 MB of vectors, and comparing
  the query against all of them is still a fraction of a second.
- **Judge:** fixed at 50 calls per query whatever the dataset size. Baseline A would need 100k calls per query, which would probably take a week on a normal laptop.

What would break:

- **The fixed top 50.** At 100k a query like "construction companies in the US" can have thousands of real answers.
  I'd judge in batches down the ranked list and stop after a run of consecutive "no" verdicts, instead of at 50.
- **The judge does the same work again for every query.** "What does this company mainly do" doesn't depend on the
  query. I'd compute it once per company offline and store it, so the per-query judge only compares.
- **Speed.** Locally a query takes minutes. A hosted model with 20–50 parallel calls brings 50 calls to a few seconds.

At millions of companies the same plan holds, with two more changes: the embeddings move to a vector index (FAISS or a
database) instead of one big matrix, and the gate becomes a database query instead of a scan.

## Failure modes and monitoring

The system is confidently wrong in three situations:
- **The parser misreads a condition.** The gate then drops the right companies, and the output looks perfectly normal
  (t04 before the fix: no error, just the wrong answers).
- **A company serves the industry instead of being in it**, and its profile is full of the industry's words. The judge says
  "core" and it's a clean-looking match (STILL for logistics).
- **The query asks for something the data can't show.** The judge rewards the closest topic (Vestas for "uses green energy").

| What can go wrong | How it would show | What I'd watch |
|---|---|---|
| Parser reads a condition wrong | Gate passes 0 or very few companies, or almost all | Log every parsed query; alert when the gate keeps < 1% or > 90% |
| Query names a region or term the code doesn't know | Location not filtered | Count `unchecked_regions` per day; add the common ones to the table |
| Nothing really matches | Many partials, no matches | Partial/match ratio per query, flag queries with 0 matches and many partials |
| Supplier-vs-member confusion | Wrong matches in software/consulting | Re-check rate per query, sample re-checked verdicts for review |
| Bad data | Wrong gate decisions | Range checks on fields, so suspicious values get reported instead of trusted silently |
| Model or prompt change | Agreement silently drops | Re-run the labeled set before any change ships |

The labeled set doubles as a regression test: one command re-runs it and prints the table above.

## Critical thinking

- **Where it works well.** Queries that are an industry plus hard conditions: "Oil and gas companies in Eastern Europe"
  and "Only B2C companies with at least 1B revenue" have no wrong matches, and every real match in the labels was found.
  The gate does the exact part, and the judge only has to answer one clear question.
- **Where it fails.** Supplier-vs-member confusion, queries about things no profile can show, and queries where almost nothing
  in the data matches (lots of weak partials). All three are in the error analysis above.
- **Assumptions I made.** The profile is accurate and describes the company itself (not a parent or a subsidiary).
  The country in the address is where the company is. "Public" means listed on a stock exchange. Queries are in English
  and about one kind of company. When the brief's wording was open, my reading of it is the right one (see labels below).
- **Missing data.** A missing field never removes a company. It only ranks it slightly lower, and caps it at partial
  (for example, about 40% of companies have no employee count, so "more than 1,000 employees" can't be confirmed for them).
  A company with a thin description is the weak spot: the embedding ranks it low and the judge has little to go on.
- **Signals the system relies on most, and when they mislead.**
  - The embedding ranking decides who even reaches the judge. A real match ranked 51st is lost, and a company that
    describes itself with unusual words ranks low.
  - The profile text decides the judge's verdict. A profile with another company's data in it gets judged as the other company.
  - The industry code decides what gets re-checked. A wrong code means a confusing case skips the re-check.
  - The structured fields decide the gate. Bad values (a 2-employee company with $9.9B revenue) are trusted as they are.
- **The labels are mine.** Some calls are arguable (is a carmaker a car-parts supplier? I said partial). A second labeler would help.
- **The tune numbers are optimistic.** The judging rules and the re-check sectors were chosen while looking at the
  tune errors. The test numbers are the honest check, and recall there is lower.
- **Small data.** 6 test queries, 151 labels. Differences of a few points are noise.
- **Possible next steps:** quote-or-no for partials (fixes t01), adaptive judging depth instead of a fixed 50,
  precomputed "main business" per company, and a stronger model for the re-check only.
- **The system can be adapted to what it's meant to be used for.** It leans to precision now (few wrong matches, some missed).
  For lead generation, a person reviews the list anyway, so a missed company costs more than a wrong one, and the
  filters can be loosened for better recall. That's the first thing I'd ask the user of this system.
- I used AI only as a coding assistant and to generate the labeling pages. But the labels, decision about architecture, rules, improvements, test queries are all mine. 

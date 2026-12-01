"""Chooses which companies get hand-labeled for each query, and saves the choice to evaluation/pool.json."""
import json
import os
import random

import numpy as np

from qualifier.embeddings import company_vectors, embed

POOL_FILE = "evaluation/pool.json"


def build_pool(df, queries, seed=0):
    # Mix of likely matches (top by similarity), the uncertain middle, and random companies.
    # The random part is there so we also find matches that similarity search misses.
    vecs = company_vectors(df)
    rng = random.Random(seed)
    pool = {}
    for q in queries:
        sims = vecs @ embed([q["query"]], "search_query: ")[0]
        order = [int(i) for i in np.argsort(-sims)]
        picked = order[:10] + rng.sample(order[10:60], 5) + rng.sample(order[60:], 5)
        rng.shuffle(picked)  # so the labeling order doesn't hint at the similarity ranking
        pool[q["id"]] = [df.id.iloc[i] for i in picked]
    return pool


def load_or_build_pool(df, queries):
    pool = json.load(open(POOL_FILE)) if os.path.exists(POOL_FILE) else {}
    missing = [q for q in queries if q["id"] not in pool]
    if missing:
        pool.update(build_pool(df, missing))
        with open(POOL_FILE, "w") as f:
            json.dump(pool, f, indent=1)
    return pool

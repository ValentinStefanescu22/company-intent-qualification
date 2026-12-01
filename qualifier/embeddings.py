import json
import os
import urllib.request

import numpy as np

OLLAMA_URL = "http://localhost:11434/api/embed"
MODEL = "nomic-embed-text"


def embed(texts, prefix):
    # nomic-embed-text expects "search_query: " or "search_document: " in front of the text
    body = json.dumps({"model": MODEL, "input": [prefix + t for t in texts]}).encode()
    req = urllib.request.Request(OLLAMA_URL, data=body, headers={"Content-Type": "application/json"})
    vecs = np.array(json.loads(urllib.request.urlopen(req).read())["embeddings"])
    return vecs / np.linalg.norm(vecs, axis=1, keepdims=True)


def company_text(row):
    naics = (row.primary_naics or {}).get("label", "") if isinstance(row.primary_naics, dict) else ""
    offers = ", ".join(row.core_offerings or [])
    return f"{row.operational_name}. {naics}. Offers: {offers}. {row.description or ''}"


def company_vectors(df, cache="data/company_emb.npz"):
    if os.path.exists(cache):
        saved = np.load(cache, allow_pickle=False)
        if list(saved["ids"]) == list(df.id):
            return saved["vecs"]
    vecs = np.vstack([embed([company_text(r) for r in df.iloc[i:i + 64].itertuples()], "search_document: ")
                      for i in range(0, len(df), 64)])
    np.savez(cache, ids=np.array(df.id, dtype=str), vecs=vecs)
    return vecs

# text representation + clustering
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans

from src.analysis.text import chunks, item_text
from src.db import connect

# e5    - bigger model, understands text better than minilm
# chunks - reads the whole transcript in pieces, not only its start
# meta  - adds the channel name and youtube's category to the text
# drop  - removes generic words (vlog, subscribe...)
FEATURES = {"e5", "chunks", "meta", "drop"}

# the only columns the algorithm sees. the labels are used only to score the result
TEXT_COLS = ["title", "description", "tags", "channel", "yt_category", "transcript"]


def embed(pieces, e5=False):
    # pieces: for every item a list of texts. the item vector is their average
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer("intfloat/multilingual-e5-base" if e5
                                else "paraphrase-multilingual-MiniLM-L12-v2")
    flat = [t for p in pieces for t in p]
    owner = np.repeat(np.arange(len(pieces)), [len(p) for p in pieces])
    if e5:
        flat = ["passage: " + t for t in flat]
    V = model.encode(flat, normalize_embeddings=True)
    X = np.array([V[owner == i].mean(axis=0) for i in range(len(pieces))])
    return X / np.linalg.norm(X, axis=1, keepdims=True)


def tfidf(texts):
    from sklearn.feature_extraction.text import TfidfVectorizer
    return TfidfVectorizer(sublinear_tf=True, stop_words="english",
                           max_df=0.8).fit_transform(texts).toarray()


def represent(rows, method, features):
    drop, meta = "drop" in features, "meta" in features
    texts = [item_text(r, drop, meta) for r in rows]
    if "chunks" in features:
        pieces = [[item_text(r, drop, meta, transcript=False)] + chunks(r, drop=drop)
                  for r in rows]
    else:
        pieces = [[t] for t in texts]
    if method == "embed":
        return embed(pieces, "e5" in features)
    if method == "tfidf":
        return tfidf(texts)
    if method == "hybrid":
        return np.hstack([embed(pieces, "e5" in features), tfidf(texts)])
    raise ValueError("method must be embed, tfidf or hybrid")


# below this score the groups are not really separate, so the group stays as one
MIN_SILHOUETTE = 0.1


def best_k(X, biggest=5):
    # no k given: try 2..biggest groups and keep the one whose groups are the cleanest.
    # if even the best one is not clean enough, do not split (1 group)
    from sklearn.metrics import silhouette_score
    if len(X) < 3:
        return 1
    best, best_score = 1, MIN_SILHOUETTE
    for k in range(2, min(biggest, len(X) - 1) + 1):
        labels = KMeans(n_clusters=k, n_init=10, random_state=0).fit_predict(X)
        score = silhouette_score(X, labels)
        if score > best_score:
            best, best_score = k, score
    return best


def run(k=3, method="embed", features=(), ids=None, out="data/clusters_all.csv"):
    # ids: cluster only these videos (the second step works inside a group)
    if k is not None and k < 1:
        raise ValueError("k must be at least 1")
    features = set(features)
    if features - FEATURES:
        raise ValueError(f"unknown features: {features - FEATURES}")

    con = connect()
    try:
        df = pd.read_sql("SELECT * FROM items", con)
        if ids is not None:
            df = df[df.id.isin(ids)]
    finally:
        con.close()

    if df.empty:
        raise ValueError("No items found")
    if k is not None and k > len(df):
        raise ValueError(f"k={k} exceeds the number of items ({len(df)})")
    if "meta" in features and df.channel.isna().all():
        raise ValueError("no channel info in the db. run: python -m src.fixed")

    X = represent(df[TEXT_COLS].to_dict("records"), method, features)
    if k is None:
        k = best_k(X)
        print(f"found {k} groups")
    df["cluster"] = KMeans(n_clusters=k, n_init=10, random_state=0).fit_predict(X)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    df[["id", "title", "cluster"]].to_csv(out, index=False)
    print(f"wrote {out}")
    return out


def parse_features(s):
    return [f for f in s.split(",") if f]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=int, default=3)
    ap.add_argument("--method", default="embed", choices=["embed", "tfidf", "hybrid"])
    ap.add_argument("--features", default="", help="comma separated: e5,chunks,meta,drop")
    a = ap.parse_args()
    run(a.k, a.method, parse_features(a.features))

# text representation + clustering
import argparse
from pathlib import Path

import pandas as pd
from sklearn.cluster import KMeans

from src.analysis.text import item_text
from src.db import connect


def embed(texts):
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
    return model.encode(texts, normalize_embeddings=True)


def run(k=3, category=None):
    if k < 1:
        raise ValueError("k must be at least 1")

    con = connect()
    try:
        df = pd.read_sql("SELECT * FROM items", con)
        if category:
            df = df[df.label_category == category]
    finally:
        con.close()

    if df.empty:
        raise ValueError("No items found" + (f" for category {category}" if category else ""))
    if k > len(df):
        raise ValueError(f"k={k} exceeds the number of items ({len(df)})")

    texts = [item_text(r) for r in df.to_dict("records")]
    X = embed(texts)
    df["cluster"] = KMeans(n_clusters=k, n_init=10, random_state=0).fit_predict(X)
    out = f"data/clusters_{category or 'all'}.csv"
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    df[["id", "title", "label_category", "label_subgroup", "cluster"]].to_csv(out, index=False)
    print(f"wrote {out}")
    return df


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=int, default=3)
    ap.add_argument("--category", help="cluster only inside one category")
    a = ap.parse_args()
    run(a.k, a.category)

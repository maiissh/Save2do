# compare the clusters with our manual labels
import argparse

import pandas as pd
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score


def purity(labels, clusters):
    ct = pd.crosstab(clusters, labels)
    return ct.max(axis=1).sum() / ct.values.sum()


def run(path, label_col):
    df = pd.read_csv(path)
    if label_col not in df.columns:
        raise ValueError(f"CSV must contain a '{label_col}' column")
    if "cluster" not in df.columns:
        raise ValueError("CSV must contain a 'cluster' column")
    df = df.dropna(subset=[label_col])
    df = df.dropna(subset=["cluster"])
    if df.empty:
        raise ValueError(f"No rows found with labels in '{label_col}'")
    y, c = df[label_col], df["cluster"]
    print(f"items:  {len(df)}")
    print(f"ARI:    {adjusted_rand_score(y, c):.3f}")
    print(f"NMI:    {normalized_mutual_info_score(y, c):.3f}")
    print(f"purity: {purity(y, c):.3f}")
    print(pd.crosstab(c, y))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default="data/clusters_all.csv")
    ap.add_argument("--label", default="label_category",
                    help="label_category or label_subgroup")
    a = ap.parse_args()
    run(a.file, a.label)

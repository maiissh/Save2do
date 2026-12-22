# start from scratch on a fixed set of 20 videos: load, cluster, evaluate
# the algorithm gets only the videos' text and the number of groups, never the labels.
# step 1: all videos into groups (categories). step 2: inside every group found in step 1,
# split again (subgroups), and the number of subgroups is found by the algorithm itself. with --gemini: gemini does the same on the same videos
import argparse
from pathlib import Path

import pandas as pd

from src.db import DB_PATH
from src.fixed import SET_PATH, load_set
from src.analysis.cluster import parse_features, run as cluster
from src.evaluate import ANSWERS, load
from src.llm_baseline import ask_apify, run as gemini, scores


def clear(db=True):
    # every run starts clean: delete the old results (and the old db)
    for f in Path("data").glob("*.csv"):
        f.unlink()
    if db and DB_PATH.exists():
        DB_PATH.unlink()


def two_steps(tag, runner, n_groups):
    # runner(k, ids, out) writes a result file and returns its path
    first = runner(n_groups, None, f"data/{tag}_all.csv")
    groups = pd.read_csv(first)
    parts = []
    for g in sorted(groups.cluster.unique()):
        ids = list(groups[groups.cluster == g].id)
        if len(ids) < 2:
            part = pd.DataFrame({"id": ids, "cluster": 0})
        else:
            path = runner(None, ids, f"data/{tag}_in{g}.csv")
            part = pd.read_csv(path)[["id", "cluster"]]
        part["cluster"] = f"{g}-" + part.cluster.astype(str)
        parts.append(part)
    second = f"data/{tag}_2steps.csv"
    pd.concat(parts).to_csv(second, index=False)
    return first, second


def describe(df, group, label):
    # for every group: how many videos, and what they really are (our labels, only to read it)
    right = 0
    for g in sorted(df[group].unique(), key=str):
        part = df[df[group] == g]
        counts = part[label].value_counts()
        right += counts.iloc[0]
        what = ", ".join(f"{n} {name}" for name, n in counts.items())
        print(f"   group {g}: {len(part)} videos -> {what}   (right: {counts.iloc[0]} of {len(part)})")
    return right


def summary(tag, first, second):
    one = load(first, "label_category")
    print(f"\n=== {tag}: step 1, the big categories ===")
    right = describe(one, "cluster", "label_category")
    s = scores(first, "label_category")
    print(f"accuracy: {right} of {len(one)} = {right / len(one):.0%}   ARI {s['ARI']:.2f}   NMI {s['NMI']:.2f}")

    two = load(second, "label_subgroup")
    two["parent"] = two.cluster.astype(str).str.split("-").str[0]
    print(f"\n=== {tag}: step 2, subgroups inside each group ===")
    for g in sorted(two.parent.unique()):
        part = two[two.parent == g]
        top = part.label_category.value_counts().index[0]
        print(f" inside group {g} (mostly {top}, {len(part)} videos):")
        describe(part, "cluster", "label_subgroup")
    s = scores(second, "label_subgroup")
    right = sum(two[two.cluster == c].label_subgroup.value_counts().iloc[0] for c in two.cluster.unique())
    print(f"accuracy: {right} of {len(two)} = {right / len(two):.0%}   ARI {s['ARI']:.2f}   NMI {s['NMI']:.2f}")


def main(set_file, use_gemini=False, method="embed", offline=False, features=(), use_apify=False):
    if not offline and not Path(set_file).exists():
        # check before reset, so we don't delete the db for nothing
        raise SystemExit(f"{set_file} not found")
    clear(db=not offline)
    if not offline:
        if load_set(Path(set_file)) == 0:
            raise SystemExit("no videos were loaded, check YOUTUBE_API_KEY")

    # the only thing we tell the algorithm: how many groups in step 1
    n_cat = pd.read_csv(ANSWERS).label_category.nunique()

    methods = [("ours", lambda k, ids, out: cluster(k, method, features, ids, out))]
    if use_gemini:
        methods.append(("gemini", lambda k, ids, out: gemini(k, features, ids, out)))
    if use_apify:
        methods.append(("gemini_apify", lambda k, ids, out: gemini(k, features, ids, out, ask_apify)))

    table = []
    for tag, runner in methods:
        print(f"\n######## {tag} ########")
        try:
            first, second = two_steps(tag, runner, n_cat)
        except Exception as e:
            if tag == "ours":
                raise
            print(f"{tag} failed, going on without it: {str(e)[:300]}")
            continue
        summary(tag, first, second)
        table.append((tag, scores(first, "label_category"), scores(second, "label_subgroup")))

    if len(table) > 1:
        print("\n== ours vs gemini ==")
        print(f"{'test':<14}{'':14}{'purity':>8}{'ARI':>8}{'NMI':>8}")
        for i, name in enumerate(("categories", "subgroups")):
            for tag, *res in table:
                s = res[i]
                print(f"{name:<14}{tag:<14}{s['purity']:>8.3f}{s['ARI']:>8.3f}{s['NMI']:>8.3f}")
                name = ""


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default=str(SET_PATH), help="fixed set file")
    ap.add_argument("--gemini", action="store_true",
                    help="also run gemini on the same videos and compare")
    ap.add_argument("--gemini-apify", action="store_true",
                    help="like --gemini, but through apify (uses apify credit)")
    ap.add_argument("--method", default="embed", choices=["embed", "tfidf", "hybrid"])
    ap.add_argument("--offline", action="store_true",
                    help="use the db as it is, no youtube")
    ap.add_argument("--features", default="", help="comma separated: e5,chunks,meta,drop")
    a = ap.parse_args()
    main(a.file, a.gemini, a.method, a.offline, parse_features(a.features), a.gemini_apify)

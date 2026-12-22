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


def two_steps(tag, runner, n_groups, features1, features2):
    # runner(k, ids, out, features) writes a result file and returns its path.
    # every step can have its own features
    first = runner(n_groups, None, f"data/{tag}_all.csv", features1)
    groups = pd.read_csv(first)
    parts = []
    for g in sorted(groups.cluster.unique()):
        ids = list(groups[groups.cluster == g].id)
        if len(ids) < 2:
            part = pd.DataFrame({"id": ids, "cluster": 0})
        else:
            path = runner(None, ids, f"data/{tag}_in{g}.csv", features2)
            part = pd.read_csv(path)[["id", "cluster"]]
        part["cluster"] = f"{g}-" + part.cluster.astype(str)
        parts.append(part)
    second = f"data/{tag}_2steps.csv"
    pd.concat(parts).to_csv(second, index=False)
    return first, second


def table(headers, rows):
    # a plain text table, columns lined up
    rows = [[str(c) for c in r] for r in rows]
    w = [max(len(h), *(len(r[i]) for r in rows)) for i, h in enumerate(headers)]
    line = lambda r: "| " + " | ".join(c.ljust(w[i]) for i, c in enumerate(r)) + " |"
    print(line(headers))
    print("|" + "|".join("-" * (n + 2) for n in w) + "|")
    for r in rows:
        print(line(r))


def group_rows(df, group, label, prefix=()):
    # a row per group: how many videos, what they really are (our labels, only to read it), how many right
    rows, right = [], 0
    for g in sorted(df[group].unique(), key=str):
        part = df[df[group] == g]
        counts = part[label].value_counts()
        right += counts.iloc[0]
        what = ", ".join(f"{n} {name}" for name, n in counts.items())
        rows.append([*prefix, g, len(part), what, f"{counts.iloc[0]} of {len(part)}"])
    return rows, right


def summary(tag, first, second):
    one = load(first, "label_category")
    rows, right1 = group_rows(one, "cluster", "label_category")
    rows.append(["total", len(one), "", f"{right1} of {len(one)} ({right1 / len(one):.0%})"])
    print(f"\n=== {tag}: step 1, the big categories ===")
    table(["group", "videos", "what is inside", "right"], rows)

    two = load(second, "label_subgroup")
    two["parent"] = two.cluster.astype(str).str.split("-").str[0]
    rows, right2 = [], 0
    for g in sorted(two.parent.unique()):
        part = two[two.parent == g]
        top = part.label_category.value_counts().index[0]
        r, right = group_rows(part, "cluster", "label_subgroup", prefix=(f"{g} (mostly {top})",))
        rows += r
        right2 += right
    rows.append(["total", "", len(two), "", f"{right2} of {len(two)} ({right2 / len(two):.0%})"])
    print(f"\n=== {tag}: step 2, subgroups inside each group ===")
    table(["step 1 group", "subgroup", "videos", "what is inside", "right"], rows)

    s1, s2 = scores(first, "label_category"), scores(second, "label_subgroup")
    print(f"\n=== {tag}: scores ===")
    table(["step", "accuracy", "ARI", "NMI"],
          [["1 categories", f"{right1 / len(one):.0%}", f"{s1['ARI']:.2f}", f"{s1['NMI']:.2f}"],
           ["2 subgroups", f"{right2 / len(two):.0%}", f"{s2['ARI']:.2f}", f"{s2['NMI']:.2f}"]])


def main(set_file, use_gemini=False, method="embed", offline=False, features=(),
         features1=None, features2=None, use_apify=False):
    if not offline and not Path(set_file).exists():
        # check before reset, so we don't delete the db for nothing
        raise SystemExit(f"{set_file} not found")
    clear(db=not offline)
    if not offline:
        if load_set(Path(set_file)) == 0:
            raise SystemExit("no videos were loaded, check YOUTUBE_API_KEY")

    # the only thing we tell the algorithm: how many groups in step 1
    n_cat = pd.read_csv(ANSWERS).label_category.nunique()

    # --features1 is for step 1, --features2 for step 2, --features for both
    # nothing given: the best we found. meta for step 1, agglo for step 2
    f1 = features if features1 is None else features1
    f2 = features if features2 is None else features2
    if not features:
        f1 = ["meta"] if features1 is None else features1
        f2 = ["agglo"] if features2 is None else features2
    print(f"step 1 features: {','.join(f1) or '-'}   step 2 features: {','.join(f2) or '-'}")

    methods = [("ours", lambda k, ids, out, f: cluster(k, method, f, ids, out))]
    if use_gemini:
        methods.append(("gemini", lambda k, ids, out, f: gemini(k, f, ids, out)))
    if use_apify:
        methods.append(("gemini_apify", lambda k, ids, out, f: gemini(k, f, ids, out, ask_apify)))

    table = []
    for tag, runner in methods:
        print(f"\n######## {tag} ########")
        try:
            first, second = two_steps(tag, runner, n_cat, f1, f2)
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
    ap.add_argument("--features", default="", help="comma separated: e5,chunks,meta,drop,large,bge,mpnet,agglo")
    ap.add_argument("--features1", help="features for step 1 only")
    ap.add_argument("--features2", help="features for step 2 only")
    a = ap.parse_args()
    main(a.file, a.gemini, a.method, a.offline, parse_features(a.features),
         None if a.features1 is None else parse_features(a.features1),
         None if a.features2 is None else parse_features(a.features2),
         a.gemini_apify)

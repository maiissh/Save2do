# start from scratch on a fixed set of 20 videos: load, cluster, evaluate
# the algorithm gets only the videos' text and the number of groups, never the labels.
# step 1: all videos into groups (categories). step 2: inside every group found in step 1,
# split again (subgroups), and the number of subgroups is found by the algorithm itself. with --gemini: gemini does the same on the same videos
import argparse
import contextlib
import io
from pathlib import Path

import pandas as pd

from src.db import DB_PATH
from src.fixed import SET_PATH, load_set
from src.analysis.cluster import parse_features, run as cluster
from src.evaluate import ANSWERS, run as evaluate
from src.llm_baseline import APIFY_MODEL, ask_apify, run as gemini, scores


# the names we print. the keys are also the start of the result file names
NAMES = {"ours": "ours", "gemini": "gemini", "gemini_apify": f"Gemini (via Apify) {APIFY_MODEL}"}


def clear(db=True):
    # every run starts clean: delete the old results (and the old db)
    for f in Path("data").glob("*.csv"):
        f.unlink()
    if db and DB_PATH.exists():
        DB_PATH.unlink()


def two_steps(tag, run_one, n_groups):
    # run_one(k, ids, out) writes a result file and returns its path
    def runner(k, ids, out):
        if tag != "ours":  # an answer can take a few minutes, so show where we are
            print(f"{NAMES[tag]}: waiting for an answer, "
                  f"{'all videos' if ids is None else f'{len(ids)} videos of one group'} ...", flush=True)
        with contextlib.redirect_stdout(io.StringIO()):  # keep the results readable
            return run_one(k, ids, out)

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


def summary(tag, first, second, k):
    # the scores and the table of groups against our labels, for the two steps
    print(f"=== {NAMES[tag]}: category level (k={k})")
    evaluate(first, "label_category")
    print(f"\n=== {NAMES[tag]}: subgroup level (inside each group from the category level)")
    evaluate(second, "label_subgroup")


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
        print()
        try:
            first, second = two_steps(tag, runner, n_cat)
        except Exception as e:
            if tag == "ours":
                raise
            print(f"{NAMES[tag]} failed, going on without it: {str(e)[:300]}")
            continue
        summary(tag, first, second, n_cat)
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

# start from scratch on a fixed set of 20 videos: load, cluster, evaluate
# with --gemini: run gemini on the same videos and print both results
import argparse
from pathlib import Path

from src.db import DB_PATH, connect
from src.fixed import SET_PATH, load_set
from src.platforms.youtube import collect
from src.analysis.cluster import run as cluster
from src.evaluate import run as evaluate
from src.llm_baseline import run as gemini, scores

# only used with --search, to build a new set
# (search, category, subgroup, how many)
QUERIES = [
    ("tokyo travel vlog", "travel", "tokyo", 4),
    ("osaka travel vlog", "travel", "osaka", 3),
    ("street food tour", "food", "street food", 4),
    ("easy pasta recipe", "food", "recipe", 3),
    ("skincare routine", "beauty", "skincare", 3),
    ("makeup tutorial", "beauty", "makeup", 3),
]


def reset():
    # delete the old db and results
    if DB_PATH.exists():
        DB_PATH.unlink()
    for f in Path("data").glob("clusters_*.csv"):
        f.unlink()


def search():
    con = connect()
    for q, cat, sub, n in QUERIES:
        saved = collect(q, cat, n)
        con.execute("UPDATE items SET label_subgroup=? WHERE query=?", (sub, q))
        con.commit()
        print(f"{q}: {saved}")
    con.close()


def main(use_search, set_file, use_gemini=False):
    if not use_search and not Path(set_file).exists():
        # check before reset, so we don't delete the db for nothing
        raise SystemExit(f"{set_file} not found. run first: python -m src.fixed save")
    reset()
    if use_search:
        search()
    else:
        load_set(Path(set_file))

    # (name, k, category, our file, label)
    tests = [("categories", 3, None, "data/clusters_all.csv", "label_category")]
    con = connect()
    cats = [c for (c,) in con.execute("SELECT DISTINCT label_category FROM items")]
    con.close()
    for cat in cats:
        tests.append((f"inside {cat}", 2, cat, f"data/clusters_{cat}.csv", "label_subgroup"))

    table = []
    for name, k, cat, path, label in tests:
        print(f"\n== {name} ==")
        cluster(k=k, category=cat)
        evaluate(path, label)
        if use_gemini:
            gpath = gemini(k=k, category=cat)
            print("gemini:")
            evaluate(gpath, label)
            table.append((name, scores(path, label), scores(gpath, label)))

    if use_gemini:
        print("\n== ours vs gemini ==")
        print(f"{'test':<16}{'':8}{'purity':>8}{'ARI':>8}{'NMI':>8}")
        for name, ours, gem in table:
            for who, s in (("ours", ours), ("gemini", gem)):
                print(f"{name:<16}{who:<8}{s['purity']:>8.3f}{s['ARI']:>8.3f}{s['NMI']:>8.3f}")
                name = ""


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--search", action="store_true",
                    help="search youtube again instead of the fixed set")
    ap.add_argument("--file", default=str(SET_PATH), help="fixed set file")
    ap.add_argument("--gemini", action="store_true",
                    help="also run gemini on the same videos and compare")
    a = ap.parse_args()
    main(a.search, a.file, a.gemini)

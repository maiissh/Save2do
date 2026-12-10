# start from scratch on a fixed set of 20 videos: load, cluster, evaluate
import argparse
from pathlib import Path

from src.db import DB_PATH, connect
from src.fixed import SET_PATH, load_set
from src.platforms.youtube import collect
from src.analysis.cluster import run as cluster
from src.evaluate import run as evaluate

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


def main(use_search, set_file):
    if not use_search and not Path(set_file).exists():
        # check before reset, so we don't delete the db for nothing
        raise SystemExit(f"{set_file} not found. run first: python -m src.fixed save")
    reset()
    if use_search:
        search()
    else:
        load_set(Path(set_file))

    print("\n== level 1: categories ==")
    cluster(k=3)
    evaluate("data/clusters_all.csv", "label_category")

    con = connect()
    cats = [c for (c,) in con.execute("SELECT DISTINCT label_category FROM items")]
    con.close()
    for cat in cats:
        print(f"\n== level 2: inside {cat} ==")
        cluster(k=2, category=cat)
        evaluate(f"data/clusters_{cat}.csv", "label_subgroup")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--search", action="store_true",
                    help="search youtube again instead of the fixed set")
    ap.add_argument("--file", default=str(SET_PATH), help="fixed set file")
    a = ap.parse_args()
    main(a.search, a.file)

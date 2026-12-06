# start from scratch: collect a small mixed set of videos, cluster, evaluate
import argparse
from pathlib import Path

from src.db import DB_PATH, connect
from src.platforms.youtube import collect
from src.analysis.cluster import run as cluster
from src.evaluate import run as evaluate

# (search, category, subgroup, how many) -> 20 videos in total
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


def main(keep):
    if not keep:
        reset()
    con = connect()
    for q, cat, sub, n in QUERIES:
        saved = collect(q, cat, n)
        # subgroup comes from the search we used
        con.execute("UPDATE items SET label_subgroup=? WHERE query=?", (sub, q))
        con.commit()
        print(f"{q}: {saved}")
    total = con.execute("SELECT COUNT(*) FROM items").fetchone()[0]
    con.close()
    print(f"total videos: {total}\n")

    cluster(k=3)
    evaluate("data/clusters_all.csv", "label_category")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", action="store_true", help="don't delete old data")
    main(ap.parse_args().keep)

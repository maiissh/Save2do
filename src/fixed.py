# a fixed set of videos, so every run is measured on the same data
import argparse
import csv
import os
from pathlib import Path

from dotenv import load_dotenv
from googleapiclient.discovery import build

from src.db import connect, save_item
from src.platforms.youtube import get_transcript, iso_duration_to_sec

load_dotenv()

SET_PATH = Path("sets/fixed20.csv")
COLS = ["id", "title", "label_category", "label_subgroup"]


def save_set(path=SET_PATH):
    # take the videos that are in the db now and write them to the set file
    con = connect()
    rows = con.execute("SELECT id, title, label_category, label_subgroup "
                       "FROM items ORDER BY label_category, label_subgroup").fetchall()
    con.close()
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(COLS)
        w.writerows(rows)
    print(f"saved {len(rows)} videos to {path}")


def load_set(path=SET_PATH):
    # read the set file and get the same videos again from youtube
    with open(path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    labels = {r["id"].split(":", 1)[1]: r for r in rows}

    api_key = os.environ.get("YOUTUBE_API_KEY")
    if not api_key:
        raise RuntimeError("YOUTUBE_API_KEY is not set")
    yt = build("youtube", "v3", developerKey=api_key)

    ids = list(labels)
    con = connect()
    found = 0
    try:
        for i in range(0, len(ids), 50):  # the api takes up to 50 ids at once
            res = yt.videos().list(id=",".join(ids[i:i + 50]),
                                   part="snippet,contentDetails").execute()
            for v in res.get("items", []):
                sn, cd = v["snippet"], v["contentDetails"]
                dur = iso_duration_to_sec(cd.get("duration"))
                lab = labels[v["id"]]
                save_item(con, {
                    "id": f"youtube:{v['id']}",
                    "platform": "youtube",
                    "url": f"https://www.youtube.com/watch?v={v['id']}",
                    "title": sn.get("title"),
                    "description": sn.get("description"),
                    "tags": ",".join(sn.get("tags") or []),
                    "transcript": get_transcript(v["id"]),
                    "published_at": sn.get("publishedAt"),
                    "duration_sec": dur,
                    "is_short": int(dur is not None and dur <= 180),
                    "query": "fixed set",
                    "label_category": lab["label_category"],
                    "label_subgroup": lab["label_subgroup"],
                })
                found += 1
    finally:
        con.close()
    missing = len(ids) - found
    print(f"loaded {found} videos from {path}" + (f" ({missing} not found)" if missing else ""))
    return found


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["save", "load"])
    ap.add_argument("--file", default=str(SET_PATH))
    a = ap.parse_args()
    if a.action == "save":
        save_set(Path(a.file))
    else:
        load_set(Path(a.file))

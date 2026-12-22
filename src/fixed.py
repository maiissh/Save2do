# a fixed set of videos, so every run is measured on the same data
# sets/videos.txt has only the links. the labels are in sets/answers.csv, used only to score
import json
import os
import re
from pathlib import Path

from dotenv import load_dotenv
from googleapiclient.discovery import build

from src.db import connect, save_item
from src.platforms.youtube import YT_CATEGORIES, gemini_transcript, get_transcripts, iso_duration_to_sec

load_dotenv()

SET_PATH = Path("sets/videos.txt")
# what we already got from youtube and apify, so every video is asked for once.
# delete this file to get everything again
CACHE_PATH = Path("data/cache.json")


def read_links(path):
    ids = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        m = re.search(r"(?:v=|youtu\.be/|shorts/)([\w-]{11})", line)
        if not m:
            raise ValueError(f"no video id in: {line}")
        ids.append(m.group(1))
    return ids


def fetch_videos(ids):
    # details of videos we don't have yet, from youtube
    api_key = os.environ.get("YOUTUBE_API_KEY")
    if not api_key:
        raise RuntimeError("YOUTUBE_API_KEY is not set")
    yt = build("youtube", "v3", developerKey=api_key)

    items = {}
    for i in range(0, len(ids), 50):  # the api takes up to 50 ids at once
        res = yt.videos().list(id=",".join(ids[i:i + 50]),
                               part="snippet,contentDetails").execute()
        for v in res.get("items", []):
            sn, cd = v["snippet"], v["contentDetails"]
            dur = iso_duration_to_sec(cd.get("duration"))
            items[v["id"]] = {
                "id": f"youtube:{v['id']}",
                "platform": "youtube",
                "url": f"https://www.youtube.com/watch?v={v['id']}",
                "title": sn.get("title"),
                "description": sn.get("description"),
                "tags": ",".join(sn.get("tags") or []),
                "channel": sn.get("channelTitle"),
                "yt_category": YT_CATEGORIES.get(sn.get("categoryId")),
                "transcript": None,
                "published_at": sn.get("publishedAt"),
                "duration_sec": dur,
                "is_short": int(dur is not None and dur <= 180),
                "query": "fixed set",
            }
    return items


def load_set(path=SET_PATH):
    # read the links, take what we have from the cache and ask only for the rest
    ids = read_links(path)
    cache = json.loads(CACHE_PATH.read_text(encoding="utf-8")) if CACHE_PATH.exists() else {}

    new = [v for v in ids if v not in cache]
    if new:
        cache.update(fetch_videos(new))
    # also retry videos that have no transcript yet (apify does not charge for no captions)
    no_text = [v for v in ids if v in cache and not cache[v]["transcript"]]
    if no_text:
        for vid, text in get_transcripts(no_text).items():
            cache[vid]["transcript"] = text
    CACHE_PATH.parent.mkdir(exist_ok=True)
    CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    print(f"from youtube now: {len(new)} videos, from cache: {len(ids) - len(new)}")

    con = connect()
    found = 0
    try:
        for vid in ids:
            if vid in cache:
                save_item(con, cache[vid])
                found += 1
    finally:
        con.close()
    missing = len(ids) - found
    print(f"loaded {found} videos from {path}" + (f" ({missing} not found)" if missing else ""))
    return found


def fill_with_gemini(path=SET_PATH):
    # only for videos that still have no transcript. saved after every video
    ids = read_links(path)
    cache = json.loads(CACHE_PATH.read_text(encoding="utf-8")) if CACHE_PATH.exists() else {}
    todo = [v for v in ids if v in cache and not cache[v]["transcript"]]
    print(f"{len(todo)} videos without a transcript")
    for n, vid in enumerate(todo, 1):
        try:
            text = gemini_transcript(vid)
        except Exception as e:
            print(f"{n}/{len(todo)} {vid}: failed, {str(e)[:100]}")
            continue
        cache[vid]["transcript"] = text
        cache[vid]["transcript_by"] = "gemini"
        CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
        print(f"{n}/{len(todo)} {vid}: {len(text or '')} characters")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--gemini-transcripts", action="store_true",
                    help="write the missing transcripts with gemini, from the video links")
    a = ap.parse_args()
    if a.gemini_transcripts:
        fill_with_gemini()
    else:
        load_set()

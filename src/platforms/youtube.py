"""Collect YouTube videos (incl. Shorts) into the unified DB."""
import argparse
import os
import re

from dotenv import load_dotenv
from googleapiclient.discovery import build
from youtube_transcript_api import YouTubeTranscriptApi

from src.db import connect, save_item

load_dotenv()


def iso_duration_to_sec(d):
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", d or "")
    if not m:
        return None
    h, mi, s = (int(x or 0) for x in m.groups())
    return h * 3600 + mi * 60 + s


def get_transcript(video_id):
    try:
        parts = YouTubeTranscriptApi().fetch(video_id, languages=["he", "en", "ar"])
        return " ".join(p.text for p in parts)
    except Exception:
        return None  # no captions / blocked


def collect(query, category=None, max_results=20):
    yt = build("youtube", "v3", developerKey=os.environ["YOUTUBE_API_KEY"])
    res = yt.search().list(q=query, part="id", type="video",
                           maxResults=max_results).execute()
    ids = [r["id"]["videoId"] for r in res.get("items", [])]
    if not ids:
        return 0
    details = yt.videos().list(id=",".join(ids),
                               part="snippet,contentDetails").execute()
    con = connect()
    for v in details["items"]:
        sn, cd = v["snippet"], v["contentDetails"]
        dur = iso_duration_to_sec(cd.get("duration"))
        save_item(con, {
            "id": f"youtube:{v['id']}",
            "platform": "youtube",
            "url": f"https://www.youtube.com/watch?v={v['id']}",
            "title": sn.get("title"),
            "description": sn.get("description"),
            "tags": ",".join(sn.get("tags", [])),
            "transcript": get_transcript(v["id"]),
            "author": sn.get("channelTitle"),
            "published_at": sn.get("publishedAt"),
            "duration_sec": dur,
            "is_short": int(dur is not None and dur <= 180),  # Shorts: up to 3 min
            "query": query,
            "label_category": category,
        })
    return len(details["items"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("query")
    ap.add_argument("--category", help="travel / food / beauty (manual label)")
    ap.add_argument("--max", type=int, default=20)
    a = ap.parse_args()
    print(f"saved {collect(a.query, a.category, a.max)} videos")

# collect youtube videos and save them to the db
import argparse
import os
import re
import time

from dotenv import load_dotenv
from googleapiclient.discovery import build

from src.db import connect, save_item

load_dotenv()


YT_CATEGORIES = {
    "1": "Film & Animation", "2": "Autos & Vehicles", "10": "Music", "15": "Pets & Animals",
    "17": "Sports", "19": "Travel & Events", "20": "Gaming", "22": "People & Blogs",
    "23": "Comedy", "24": "Entertainment", "25": "News & Politics", "26": "Howto & Style",
    "27": "Education", "28": "Science & Technology", "29": "Nonprofits & Activism",
}


def iso_duration_to_sec(d):
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", d or "")
    if not m:
        return None
    h, mi, s = (int(x or 0) for x in m.groups())
    return h * 3600 + mi * 60 + s


# the transcript language: the first one of these that the video has
LANGUAGES = ["en", "en-US", "en-GB", "he", "iw", "ar"]
PAUSE_SEC = 20  # wait between videos, so youtube does not block us


def get_transcripts(video_ids, on_text=None):
    # transcripts straight from youtube, one video at a time. returns {video id: text}.
    # a video with no transcript is just missing from the answer.
    # on_text(video id, text) is called after every video, so it can be saved right away
    from youtube_transcript_api import (IpBlocked, NoTranscriptFound, RequestBlocked,
                                        TranscriptsDisabled, YouTubeTranscriptApi)
    api = YouTubeTranscriptApi()
    found = {}
    for n, vid in enumerate(video_ids, 1):
        if n > 1:
            time.sleep(PAUSE_SEC)
        where = f"[{n}/{len(video_ids)}] {vid}:"
        try:
            track = api.list(vid).find_transcript(LANGUAGES)
            text = " ".join(part.text for part in track.fetch())
        except (RequestBlocked, IpBlocked):
            print(f"{where} BLOCKED by youtube. stopping here, try again later", flush=True)
            break
        except TranscriptsDisabled:
            print(f"{where} no captions", flush=True)
            continue
        except NoTranscriptFound:
            print(f"{where} no captions in {', '.join(LANGUAGES)}", flush=True)
            continue
        except Exception as e:
            print(f"{where} failed ({type(e).__name__})", flush=True)
            continue
        if not text.strip():
            print(f"{where} the transcript is empty", flush=True)
            continue
        found[vid] = text
        if on_text:
            on_text(vid, text)
        print(f"{where} ok, {track.language_code}, {len(text)} characters", flush=True)
    print(f"transcripts: {len(found)} of {len(video_ids)}")
    return found


def collect(query, max_results=20):
    api_key = os.environ.get("YOUTUBE_API_KEY")
    if not api_key:
        raise RuntimeError("YOUTUBE_API_KEY is not set")
    if max_results < 1 or max_results > 50:
        raise ValueError("max_results must be between 1 and 50")

    yt = build("youtube", "v3", developerKey=api_key)
    res = yt.search().list(q=query, part="id", type="video",
                           maxResults=max_results).execute()
    ids = [r["id"]["videoId"] for r in res.get("items", [])
           if r.get("id", {}).get("videoId")]
    if not ids:
        return 0
    details = yt.videos().list(id=",".join(ids),
                               part="snippet,contentDetails").execute()
    transcripts = get_transcripts([v["id"] for v in details["items"]])
    con = connect()
    try:
        for v in details["items"]:
            sn, cd = v["snippet"], v["contentDetails"]
            dur = iso_duration_to_sec(cd.get("duration"))
            save_item(con, {
                "id": f"youtube:{v['id']}",
                "platform": "youtube",
                "url": f"https://www.youtube.com/watch?v={v['id']}",
                "title": sn.get("title"),
                "description": sn.get("description"),
                "tags": ",".join(sn.get("tags") or []),
                "channel": sn.get("channelTitle"),
                "yt_category": YT_CATEGORIES.get(sn.get("categoryId")),
                "transcript": transcripts.get(v["id"]),
                "published_at": sn.get("publishedAt"),
                "duration_sec": dur,
                "is_short": int(dur is not None and dur <= 180),
                "query": query,
            })
    finally:
        con.close()
    return len(details["items"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("query")
    ap.add_argument("--max", type=int, default=20)
    a = ap.parse_args()
    print(f"saved {collect(a.query, a.max)} videos")

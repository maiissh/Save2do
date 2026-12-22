# collect youtube videos and save them to the db
import argparse
import os
import re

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


def get_transcripts(video_ids):
    # all transcripts in one run of an apify actor. returns {video id: text}.
    # a video with no captions is just missing from the answer
    token = os.environ.get("APIFY_TOKEN")
    if not token:
        print("APIFY_TOKEN is not set, going on without transcripts")
        return {}
    from apify_client import ApifyClient
    client = ApifyClient(token)
    found = {}
    for attempt in range(3):   # youtube sometimes refuses a run, so ask again for what is missing
        missing = [v for v in video_ids if v not in found]
        if not missing:
            break
        urls = [f"https://www.youtube.com/watch?v={v}" for v in missing]
        try:
            run = client.actor("dami_studio/youtube-transcript-bulk-scraper").call(
                run_input={"videoUrls": urls, "maxItems": len(urls),
                           "languages": ["en", "he", "ar"], "includeSegments": False},
                timeout_secs=600, logger=None)
            rows = client.dataset(run["defaultDatasetId"]).iterate_items()
            found.update({r["videoId"]: r["text"] for r in rows if r.get("ok") and r.get("text")})
        except Exception as e:
            print(f"apify failed: {str(e)[:120]}")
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


def gemini_transcript(video_id):
    # gemini watches the public video from its link and writes what is said.
    # only the transcript, no summary and no topic, so nothing of its own judgement gets into our text
    from google import genai
    from google.genai import types
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not set")
    client = genai.Client(api_key=api_key)
    res = client.models.generate_content(
        model=os.environ.get("GEMINI_MODEL", "gemini-3.8-flash"),
        contents=types.Content(parts=[
            types.Part(file_data=types.FileData(file_uri=f"https://www.youtube.com/watch?v={video_id}")),
            types.Part(text="Write only the words that are said in this video, in the language "
                            "they are said. No summary, no title, no comments."),
        ]))
    return (res.text or "").strip() or None


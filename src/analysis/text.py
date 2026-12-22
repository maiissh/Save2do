import re

# words that show up in every video and don't tell topics apart
GENERIC = {"vlog", "vlogs", "subscribe", "video", "videos", "channel", "watch", "follow",
           "like", "comment", "comments", "share", "guys", "welcome", "today", "hi", "hello"}


def item_text(row, drop=False, meta=False, transcript=True):
    parts = [row.get("title"), row.get("description"),
             (row.get("tags") or "").replace(",", " ")]
    if meta:
        parts = [row.get("channel"), row.get("yt_category")] + parts
    if transcript:
        parts.append(row.get("transcript"))
    return clean(" ".join(p for p in parts if isinstance(p, str) and p), drop)


def chunks(row, size=120, drop=False):
    # the whole transcript in pieces of `size` words
    words = clean(row.get("transcript") or "", drop).split()
    return [" ".join(words[i:i + size]) for i in range(0, len(words), size)]


def clean(t, drop=False):
    t = re.sub(r"https?://\S+", " ", t)        # links
    t = re.sub(r"@\w+", " ", t)                 # mentions
    t = t.replace("#", " ")                     # keep the hashtag word (#kyoto -> kyoto)
    t = re.sub(r"\s+", " ", t)
    t = t.strip().lower()
    if drop:
        t = " ".join(w for w in t.split() if re.sub(r"\W", "", w) not in GENERIC)
    return t

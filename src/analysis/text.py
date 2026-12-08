import re


def item_text(row):
    parts = [row.get("title"), row.get("description"),
             (row.get("tags") or "").replace(",", " "), row.get("transcript")]
    return clean(" ".join(p for p in parts if p))


def clean(t):
    t = re.sub(r"https?://\S+", " ", t)        # links
    t = re.sub(r"@\w+", " ", t)                 # mentions
    t = t.replace("#", " ")                     # keep the hashtag word (#kyoto -> kyoto)
    t = re.sub(r"\s+", " ", t)
    return t.strip().lower()

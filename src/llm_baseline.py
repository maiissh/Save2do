# baseline for comparison: ask a language model (gemini) to split the same videos
import json
import os

import pandas as pd
from dotenv import load_dotenv
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score

from src.analysis.text import item_text
from src.db import connect
from src.evaluate import purity

load_dotenv()

MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
MAX_CHARS = 600  # text per video we send, same text our method starts from


def ask_gemini(texts, k):
    from google import genai
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not set")
    client = genai.Client(api_key=api_key)

    lines = [f"{i}: {t[:MAX_CHARS]}" for i, t in enumerate(texts)]
    prompt = (
        f"Here are {len(texts)} YouTube videos (number: text).\n"
        f"Split them into exactly {k} groups by topic.\n"
        f"Return only JSON: an object where each key is the video number "
        f"and each value is a group number from 0 to {k - 1}.\n\n"
        + "\n".join(lines)
    )
    res = client.models.generate_content(
        model=MODEL, contents=prompt,
        config={"response_mime_type": "application/json"})
    answer = json.loads(res.text)
    groups = []
    for i in range(len(texts)):
        g = answer.get(str(i))
        groups.append(int(g) if g is not None else -1)  # -1 = gemini skipped it
    return groups


def run(k=3, category=None):
    con = connect()
    try:
        df = pd.read_sql("SELECT * FROM items", con)
    finally:
        con.close()
    if category:
        df = df[df.label_category == category]
    texts = [item_text(r) for r in df.to_dict("records")]
    df["cluster"] = ask_gemini(texts, k)
    out = f"data/gemini_{category or 'all'}.csv"
    df[["id", "title", "label_category", "label_subgroup", "cluster"]].to_csv(out, index=False)
    print(f"wrote {out}")
    return out


def scores(path, label_col):
    df = pd.read_csv(path).dropna(subset=[label_col, "cluster"])
    y, c = df[label_col], df["cluster"]
    return {"purity": purity(y, c),
            "ARI": adjusted_rand_score(y, c),
            "NMI": normalized_mutual_info_score(y, c)}

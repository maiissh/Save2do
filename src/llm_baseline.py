# baseline for comparison: ask a language model (gemini) to split the same videos
import json
import os

import pandas as pd
from dotenv import load_dotenv
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score

from src.analysis.cluster import TEXT_COLS
from src.analysis.text import item_text
from src.db import connect
from src.evaluate import load, purity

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
    how_many = (f"exactly {k} groups" if k else
                "groups (you decide how many, from 1 to 5, as many as the topics really need)")
    prompt = (
        f"Here are {len(texts)} YouTube videos (number: text).\n"
        f"Split them into {how_many} by topic.\n"
        f"Return only JSON: an object where each key is the video number "
        f"and each value is a group number starting from 0.\n\n"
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


def run(k=3, features=(), ids=None, out="data/gemini_all.csv"):
    con = connect()
    try:
        df = pd.read_sql("SELECT * FROM items", con)
    finally:
        con.close()
    if ids is not None:
        df = df[df.id.isin(ids)]
    texts = [item_text(r, "drop" in features, "meta" in features)
             for r in df[TEXT_COLS].to_dict("records")]
    df["cluster"] = ask_gemini(texts, k)
    df[["id", "title", "cluster"]].to_csv(out, index=False)
    print(f"wrote {out}")
    return out


def scores(path, label_col):
    df = load(path, label_col).dropna(subset=[label_col, "cluster"])
    y, c = df[label_col], df["cluster"]
    return {"purity": purity(y, c),
            "ARI": adjusted_rand_score(y, c),
            "NMI": normalized_mutual_info_score(y, c)}

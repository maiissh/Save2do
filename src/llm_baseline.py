# baseline for comparison: ask a language model (gemini) to split the same videos
import json
import os
import sys
import time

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


# the same model, but paid with apify credit. apify refuses requests that come from outside,
# so a small private actor in our apify account (the code is in actor/) sends them from inside
APIFY_API = "https://api.apify.com/v2"
APIFY_ACTOR = "save2do-gemini"
APIFY_MODEL = os.environ.get("APIFY_GEMINI_MODEL", f"google/{MODEL}")
APIFY_MAX_TOKENS = 2048  # the actor does not allow a longer answer (thinking counts too)
APIFY_TIMEOUT = 300      # seconds, for one answer


def make_prompt(texts, k):
    lines = [f"{i}: {t[:MAX_CHARS]}" for i, t in enumerate(texts)]
    how_many = (f"exactly {k} groups" if k else
                "groups (you decide how many, from 1 to 5, as many as the topics really need)")
    return (
        f"Here are {len(texts)} YouTube videos (number: text).\n"
        f"Split them into {how_many} by topic.\n"
        f"Return only JSON: an object where each key is the video number "
        f"and each value is a group number starting from 0.\n\n"
        + "\n".join(lines)
    )


def read_answer(text, n):
    answer = json.loads(text)
    groups = []
    for i in range(n):
        g = answer.get(str(i))
        groups.append(int(g) if g is not None else -1)  # -1 = gemini skipped it
    return groups


def ask_gemini(texts, k):
    from google import genai
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not set")
    client = genai.Client(api_key=api_key)
    prompt = make_prompt(texts, k)
    res = client.models.generate_content(
        model=MODEL, contents=prompt,
        config={"response_mime_type": "application/json"})
    return read_answer(res.text, len(texts))


def call_actor(token, body):
    # run the actor once and wait for it. returns the http status and the text of the answer
    import requests
    head = {"Authorization": f"Bearer {token}"}

    def api(method, path, **kw):
        res = requests.request(method, f"{APIFY_API}/{path}", headers=head, timeout=90, **kw)
        if not res.ok:
            raise RuntimeError(f"apify answered {res.status_code}: {res.text[:200]}")
        return res.json()

    mine = api("GET", "acts?my=1&limit=1000")["data"]["items"]
    actor = next((a["id"] for a in mine if a["name"] == APIFY_ACTOR), None)
    if not actor:
        raise RuntimeError(f"there is no actor named {APIFY_ACTOR} in this apify account")
    run = api("POST", f"acts/{actor}/runs?timeout=240&memory=256", json=body)["data"]
    end = time.time() + APIFY_TIMEOUT
    while run["status"] in ("READY", "RUNNING"):
        if time.time() > end:
            raise RuntimeError(f"no answer from apify after {APIFY_TIMEOUT} seconds")
        run = api("GET", f"actor-runs/{run['id']}?waitForFinish=30")["data"]
    if run["status"] != "SUCCEEDED":
        raise RuntimeError(f"the apify run ended with {run['status']}")
    out = api("GET", f"key-value-stores/{run['defaultKeyValueStoreId']}/records/OUTPUT")
    return out["status"], out["text"]


def ask_apify(texts, k):
    # the same prompt, through apify. one request, no automatic retries, because it costs credit
    token = os.environ.get("APIFY_TOKEN")
    if not token:
        raise RuntimeError("APIFY_TOKEN is not set. add this line to .env: APIFY_TOKEN=your-token")
    print(f"gemini through apify ({APIFY_MODEL}): waiting for an answer ...", flush=True)
    status, text = call_actor(token, {
        "model": APIFY_MODEL,
        "messages": [{"role": "user", "content": make_prompt(texts, k)}],
        "response_format": {"type": "json_object"},
        "max_tokens": APIFY_MAX_TOKENS,
        "reasoning": {"effort": "low"}})  # less thinking, so the answer fits the limit
    if status != 200:
        raise RuntimeError(f"gemini through apify answered {status}: {text[:200]}")
    data = json.loads(text)
    if not data.get("choices"):
        raise RuntimeError(f"apify gave no answer: {str(data.get('error', data))[:200]}")
    usage = data.get("usage") or {}
    print(f"apify usage: {json.dumps(usage)}", file=sys.stderr)
    choice = data["choices"][0]
    if choice.get("finish_reason") == "length":
        raise RuntimeError(f"the answer was cut off at {APIFY_MAX_TOKENS} tokens, so it is not scored")
    if choice.get("finish_reason") == "error" or not choice["message"].get("content"):
        raise RuntimeError("apify returned an empty or failed answer")
    return read_answer(choice["message"]["content"], len(texts))


def run(k=3, features=(), ids=None, out="data/gemini_all.csv", ask=None):
    # ask: how to reach gemini. directly (ask_gemini) or through apify (ask_apify)
    con = connect()
    try:
        df = pd.read_sql("SELECT * FROM items", con)
    finally:
        con.close()
    if ids is not None:
        df = df[df.id.isin(ids)]
    texts = [item_text(r, "drop" in features, "meta" in features)
             for r in df[TEXT_COLS].to_dict("records")]
    df["cluster"] = (ask or ask_gemini)(texts, k)
    df[["id", "title", "cluster"]].to_csv(out, index=False)
    print(f"wrote {out}")
    return out


def scores(path, label_col):
    df = load(path, label_col).dropna(subset=[label_col, "cluster"])
    y, c = df[label_col], df["cluster"]
    return {"purity": purity(y, c),
            "ARI": adjusted_rand_score(y, c),
            "NMI": normalized_mutual_info_score(y, c)}

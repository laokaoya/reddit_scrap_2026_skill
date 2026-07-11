#!/usr/bin/env python3
"""
Cookie-authenticated Reddit scraper: topical posts + full comment trees.

Reddit blocks anonymous programmatic .json access (403). This reuses YOUR
logged-in browser session cookie instead of a Reddit API app. Off-topic posts
are skipped; topical posts keep ALL comments unfiltered, with language/length/
relevance stored as columns so you can filter offline later (see filter_corpus.py).

Cookie: provide via env var REDDIT_COOKIE, or a file named cookie.txt in CWD,
or paste into COOKIE below (triple-quoted, one line). Treat it like a password.
NEVER commit a real cookie to a public repo.

  pip install requests langdetect
  REDDIT_COOKIE="$(cat cookie.txt)" python scrape_reddit.py

Resume: rerun the same command. Fresh start: delete the *_raw.jsonl and done_*.txt.
"""

import os
import time
import csv
import json
from datetime import datetime, timezone

import requests

# ============================ CONFIG - EDIT ME ============================
# This example scrapes the "labubu" toy trend. Swap in your own topic:
# change TOPIC, then list every spelling variant / abbreviation / misspelling
# in CORE_QUERIES, and the substrings that mark a match in CORE_TERMS.
TOPIC = "labubu"                 # slug for output filenames

CORE_QUERIES = [
    "labubu", "la bubu", "labubus", "labubu doll",
    "labubu blind box", "labubu the monsters", "lafufu",  # 'lafufu' = fake labubu
]
CORE_TERMS = [
    "labubu", "la bubu", "lafufu",
]

# Wider net for adjacent topics. OFF by default (broad terms = noise).
INCLUDE_PERIPHERAL = False
PERIPHERAL_QUERIES = [
    "pop mart blind box", "the monsters pop mart", "kasing lung",
]
PERIPHERAL_TERMS = [
    "pop mart", "popmart", "blind box", "the monsters",
    "kasing lung", "designer toy",
]

SKIP_NONE   = True      # posts matching no term: skip (don't crawl comments)
PAGES_PER_Q = 5         # search pages per query (100 posts/page)
SLEEP       = 2.0       # seconds between requests; raise on repeated 429s
MORE_CAP    = 100       # max "load more comments" rounds per post
DETECT_LANG = True      # store a per-comment lang tag (slower; False to skip)

# Leave COOKIE as-is and use REDDIT_COOKIE env or cookie.txt (recommended).
COOKIE = '''PASTE_COOKIE_HERE_OR_USE_REDDIT_COOKIE_ENV_OR_cookie.txt'''
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36")
# =========================================================================

RAW_JSONL = f"{TOPIC}_all_comments_raw.jsonl"
DONE_FILE = f"done_posts_{TOPIC}.txt"
OUT_CSV   = f"{TOPIC}_all_comments_raw.csv"

FIELDS = [
    "post_id", "post_title", "post_author", "post_subreddit", "post_url",
    "post_link_url", "post_score", "post_upvote_ratio", "post_num_comments",
    "post_created_utc", "post_created_iso", "post_flair", "post_over_18",
    "post_relevance_tier", "post_relevance_terms", "post_selftext",
    "comment_id", "comment_author", "comment_score", "comment_created_utc",
    "comment_created_iso", "comment_edited_iso", "comment_permalink",
    "parent_id", "is_submitter", "distinguished", "stickied",
    "controversiality", "gilded", "comment_relevance_count",
    "comment_relevance_terms", "lang", "chars", "words", "body",
]


def resolve_cookie():
    env = os.environ.get("REDDIT_COOKIE", "").strip()
    if env:
        return env
    if os.path.exists("cookie.txt"):
        with open("cookie.txt", encoding="utf-8") as f:
            return f.read().strip()
    return COOKIE.strip()


if DETECT_LANG:
    try:
        from langdetect import detect, DetectorFactory
        DetectorFactory.seed = 0
    except Exception:
        DETECT_LANG = False

COOKIE_VALUE = resolve_cookie()
SESSION = requests.Session()
SESSION.headers.update({"User-Agent": UA, "Cookie": COOKIE_VALUE})


def iso(ts):
    try:
        if ts and ts is not True:
            return datetime.fromtimestamp(float(ts), tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        pass
    return ""


def lang_of(text):
    if not DETECT_LANG or not text or len(text) < 3:
        return ""
    try:
        return detect(text)
    except Exception:
        return ""


def match_terms(text, terms):
    t = (text or "").lower()
    return [term for term in terms if term in t]


def get_json(url, params, tries=6):
    for attempt in range(tries):
        try:
            r = SESSION.get(url, params=params, timeout=45)
            if r.status_code == 200:
                try:
                    return r.json()
                except Exception:
                    print(f"    non-JSON body (len {len(r.text)}); head: {r.text[:120]!r}")
                    return None
            if r.status_code == 429:
                wait = int(r.headers.get("Retry-After", 5 * (attempt + 1)))
                print(f"    429, waiting {wait}s")
                time.sleep(wait)
                continue
            if r.status_code in (500, 502, 503):
                time.sleep(3 * (attempt + 1))
                continue
            print(f"    HTTP {r.status_code} (cookie may be stale/invalid)")
            return None
        except Exception as e:
            print(f"    req error: {e}")
            time.sleep(3 * (attempt + 1))
    return None


def search_posts():
    queries = list(CORE_QUERIES)
    if INCLUDE_PERIPHERAL:
        queries += PERIPHERAL_QUERIES
    posts = {}
    for q in queries:
        print(f"[search] {q!r}")
        after = None
        for _ in range(PAGES_PER_Q):
            params = {"q": q, "sort": "relevance", "t": "all",
                      "type": "link", "limit": 100, "raw_json": 1}
            if after:
                params["after"] = after
            data = get_json("https://www.reddit.com/search.json", params)
            if not data:
                break
            children = data.get("data", {}).get("children", [])
            for ch in children:
                d = ch.get("data", {})
                blob = f"{d.get('title','')} {d.get('selftext','')}"
                core = match_terms(blob, CORE_TERMS)
                peri = match_terms(blob, PERIPHERAL_TERMS)
                tier = "core" if core else ("peripheral" if peri else "none")
                posts[d["id"]] = {
                    "post_id": d.get("id", ""),
                    "post_title": d.get("title", ""),
                    "post_author": d.get("author", ""),
                    "post_subreddit": d.get("subreddit", ""),
                    "post_url": f"https://reddit.com{d.get('permalink','')}",
                    "post_link_url": d.get("url", ""),
                    "post_score": d.get("score", 0),
                    "post_upvote_ratio": d.get("upvote_ratio", ""),
                    "post_num_comments": d.get("num_comments", 0),
                    "post_created_utc": d.get("created_utc", ""),
                    "post_created_iso": iso(d.get("created_utc")),
                    "post_flair": d.get("link_flair_text") or "",
                    "post_over_18": d.get("over_18", False),
                    "post_relevance_tier": tier,
                    "post_relevance_terms": ",".join(core + peri),
                    "post_selftext": d.get("selftext", ""),
                }
            after = data.get("data", {}).get("after")
            time.sleep(SLEEP)
            if not after or not children:
                break
    return posts


def mk_comment(d):
    body = d.get("body", "") or ""
    hits = match_terms(body, CORE_TERMS) + match_terms(body, PERIPHERAL_TERMS)
    return {
        "comment_id": d.get("id", ""),
        "comment_author": d.get("author", ""),
        "comment_score": d.get("score", 0),
        "comment_created_utc": d.get("created_utc", ""),
        "comment_created_iso": iso(d.get("created_utc")),
        "comment_edited_iso": iso(d.get("edited")),
        "comment_permalink": (f"https://reddit.com{d.get('permalink')}"
                              if d.get("permalink") else ""),
        "parent_id": d.get("parent_id", ""),
        "is_submitter": d.get("is_submitter", False),
        "distinguished": d.get("distinguished") or "",
        "stickied": d.get("stickied", False),
        "controversiality": d.get("controversiality", 0),
        "gilded": d.get("gilded", 0),
        "comment_relevance_count": len(hits),
        "comment_relevance_terms": ",".join(hits),
        "subreddit": d.get("subreddit", ""),
        "body": body,
    }


def collect_comments(post_id):
    out, more_ids = [], []

    def walk(node):
        d = node.get("data", {})
        kind = node.get("kind")
        if kind == "t1":
            out.append(mk_comment(d))
            replies = d.get("replies")
            if isinstance(replies, dict):
                for ch in replies.get("data", {}).get("children", []):
                    walk(ch)
        elif kind == "more":
            more_ids.extend(d.get("children", []))

    data = get_json(f"https://www.reddit.com/comments/{post_id}.json",
                    {"limit": 500, "depth": 40, "raw_json": 1, "sort": "old"})
    time.sleep(SLEEP)
    if not data or len(data) < 2:
        return out
    for ch in data[1].get("data", {}).get("children", []):
        walk(ch)

    rounds = 0
    while more_ids and rounds < MORE_CAP:
        batch, more_ids = more_ids[:100], more_ids[100:]
        md = get_json("https://www.reddit.com/api/morechildren.json",
                      {"api_type": "json", "link_id": f"t3_{post_id}",
                       "children": ",".join(batch), "raw_json": 1, "sort": "old"})
        time.sleep(SLEEP)
        rounds += 1
        if not md:
            continue
        for t in md.get("json", {}).get("data", {}).get("things", []):
            d = t.get("data", {})
            if t.get("kind") == "t1":
                out.append(mk_comment(d))
            elif t.get("kind") == "more":
                more_ids.extend(d.get("children", []))
    return out


def load_done():
    if os.path.exists(DONE_FILE):
        with open(DONE_FILE, encoding="utf-8") as f:
            return set(f.read().split())
    return set()


def finalize():
    if not os.path.exists(RAW_JSONL):
        print("[finalize] no data file; nothing to write.")
        return
    rows, seen, dropped = [], set(), 0
    with open(RAW_JSONL, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            if SKIP_NONE and r.get("post_relevance_tier") == "none":
                dropped += 1
                continue
            cid = r.get("comment_id")
            if cid and cid in seen:
                continue
            if cid:
                seen.add(cid)
            rows.append(r)

    total = len(rows)
    en    = sum(1 for r in rows if r.get("lang") == "en")
    c200  = sum(1 for r in rows if r.get("chars", 0) >= 200)
    en200 = sum(1 for r in rows if r.get("lang") == "en" and r.get("chars", 0) >= 200)
    pcore = len({r["post_id"] for r in rows if r.get("post_relevance_tier") == "core"})
    pperi = len({r["post_id"] for r in rows if r.get("post_relevance_tier") == "peripheral"})
    print(f"[stats] kept comments (core+peri) : {total}")
    print(f"[stats] excluded 'none' rows      : {dropped}")
    print(f"[stats] english (lang=en)         : {en}")
    print(f"[stats] chars >= 200              : {c200}")
    print(f"[stats] english & chars >= 200    : {en200}")
    print(f"[stats] posts core/peripheral     : {pcore}/{pperi}")

    with open(OUT_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in FIELDS})
    print(f"[done] wrote {total} comments -> {OUT_CSV} (and {RAW_JSONL})")
    print(f"[next] filter offline, e.g.:")
    print(f"       python filter_corpus.py {RAW_JSONL} --lang en --top 1000 "
          f"--out {TOPIC}_long_english.csv")


def main():
    cookie = COOKIE_VALUE
    if not cookie or cookie.startswith("PASTE_"):
        print("!! No cookie. Set REDDIT_COOKIE env, create cookie.txt, or edit COOKIE.")
        return

    posts = search_posts()
    print(f"[posts] {len(posts)} unique posts found")
    tiers = {}
    for p in posts.values():
        tiers[p["post_relevance_tier"]] = tiers.get(p["post_relevance_tier"], 0) + 1
    print(f"[posts] tiers: {tiers}")

    done = load_done()
    todo = [p for p in posts.values() if p["post_id"] not in done]
    if SKIP_NONE:
        n_skip = sum(1 for p in todo if p["post_relevance_tier"] == "none")
        print(f"[skip] {n_skip} 'none' posts will be skipped (not crawled)")
    print(f"[resume] {len(done)} posts already done; {len(todo)} to consider")

    with open(RAW_JSONL, "a", encoding="utf-8") as raw, \
         open(DONE_FILE, "a", encoding="utf-8") as donef:
        for i, p in enumerate(todo, 1):
            if SKIP_NONE and p["post_relevance_tier"] == "none":
                donef.write(p["post_id"] + "\n")
                donef.flush()
                continue
            print(f"[comments] {i}/{len(todo)}  {p['post_id']}  "
                  f"[{p['post_relevance_tier']}]  {p['post_title'][:52]!r}")
            n = 0
            for c in collect_comments(p["post_id"]):
                body = c.get("body", "") or ""
                rec = dict(p)
                rec.update(c)
                rec["subreddit"] = c.get("subreddit") or p["post_subreddit"]
                rec["lang"] = lang_of(body)
                rec["chars"] = len(body)
                rec["words"] = len(body.split())
                raw.write(json.dumps(rec, ensure_ascii=False) + "\n")
                n += 1
            raw.flush()
            donef.write(p["post_id"] + "\n")
            donef.flush()
            print(f"    +{n} comments (saved, unfiltered)")

    finalize()


if __name__ == "__main__":
    main()

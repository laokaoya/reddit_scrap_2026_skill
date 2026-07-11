# reddit-topic-scraper

Build a clean dataset of Reddit **posts + their full comment trees** for any
topic — including spelling variants, abbreviations, and misspellings — then
filter it however you like, **offline**. No Reddit API app, no approval process.

It works by reusing **your own logged-in browser session cookie**, because
Reddit now returns `403` to anonymous programmatic `.json` access (from any IP,
any User-Agent), and the public archive mirrors are frequently down.

> Ships as both a plain Python tool **and** an installable Claude *skill*
> (`reddit-scraper/`). Use whichever you like.

---

## Features

- 🔎 **Variant-aware search** — list every spelling/abbreviation/misspelling of
  your topic; results are relevance-sorted and de-duplicated.
- 🏷️ **Relevance tiering** — each post is tagged `core` / `peripheral` / `none`;
  off-topic posts are skipped so you don't waste requests.
- 💬 **Full comment trees** — expands every collapsed "load more comments" via
  Reddit's `morechildren`, not just the first page.
- 🧱 **Rich metadata** — ~35 columns per comment (author, score, timestamps,
  permalink, flair, is_submitter, language, length, and more).
- 💾 **Incremental + resumable** — writes after every post; interrupt and rerun
  to continue from where it stopped.
- ✂️ **Offline filtering** — crawl once, then slice by language, length,
  subreddit, score, date, or "the N longest" without touching the network again.

---

## Quick start

```bash
git clone https://github.com/<you>/reddit-topic-scraper.git
cd reddit-topic-scraper
pip install -r requirements.txt

# 1) Get your session cookie (one time) — see docs/cookie_setup.md (illustrated)
#    Save the cookie string into a file called cookie.txt

# 2) Configure your topic in reddit-scraper/scripts/scrape_reddit.py (CONFIG block)

# 3) Crawl
cd reddit-scraper/scripts
REDDIT_COOKIE="$(cat ../../cookie.txt)" python scrape_reddit.py

# 4) Filter offline — e.g. English comments, the 1000 longest:
python filter_corpus.py labubu_all_comments_raw.jsonl \
    --lang en --top 1000 --out labubu_long_english.csv
```

**Getting the cookie is the only manual step** — the illustrated walkthrough is
in **[docs/cookie_setup.md](docs/cookie_setup.md)** (screenshots for every
click).

---

## Configure your topic

Everything you change lives in the `CONFIG` block at the top of
`reddit-scraper/scripts/scrape_reddit.py`. The shipped example scrapes the
**labubu** toy trend:

```python
TOPIC = "labubu"

CORE_QUERIES = [                     # every variant improves recall
    "labubu", "la bubu", "labubus", "labubu doll",
    "labubu blind box", "labubu the monsters", "lafufu",
]
CORE_TERMS = ["labubu", "la bubu", "lafufu"]   # marks a post/comment on-topic

INCLUDE_PERIPHERAL = False           # a wider, noisier net (adjacent topics)
SKIP_NONE = True                     # don't crawl off-topic posts
```

To scrape something else, swap `TOPIC`, list its variants in `CORE_QUERIES`, and
put the identifying substrings in `CORE_TERMS`. Start narrow; widen only if your
corpus comes out too small.

---

## Output

Two files per crawl, same data:

- `TOPIC_all_comments_raw.jsonl` — one JSON object per comment (for code).
- `TOPIC_all_comments_raw.csv` — the same, as a spreadsheet.

Every comment carries post context (`post_title`, `post_url`, `post_subreddit`,
`post_relevance_tier`, …) plus comment fields (`comment_author`,
`comment_score`, `comment_created_iso`, `comment_permalink`, `lang`, `chars`,
`words`, `body`, …). A synthetic sample is in
[`examples/labubu/sample_output.csv`](examples/labubu/sample_output.csv).

### Filter it (offline, no re-crawl)

```bash
# English, on-topic, the 1000 longest comments:
python filter_corpus.py TOPIC_all_comments_raw.jsonl \
    --lang en --tier core,peripheral --top 1000 --out long_english.csv

# Only r/<sub>, score >= 5, at least 100 characters:
python filter_corpus.py TOPIC_all_comments_raw.jsonl \
    --subreddit <sub> --min-score 5 --min-chars 100 --out sub.csv
```

Flags: `--lang`, `--min-chars`, `--min-words`, `--tier`, `--subreddit`,
`--min-score`, `--after YYYY-MM-DD`, `--before YYYY-MM-DD`, `--top N`, `--out`.

Because `lang`, `chars`, `words`, tiers, scores, and dates are all stored
columns, **every** "actually, I want it sliced differently" is a one-second local
re-filter. Crawl broad and raw once; filter narrow as many times as you want.

---

## Alternatives if you don't want to use a cookie

- **Official OAuth (PRAW).** A personal Reddit *script* app at
  `reddit.com/prefs/apps` is self-serve and **instant** — it does *not* need the
  enterprise Data-API approval people often confuse it with. Most robust option;
  works from any IP, including cloud hosts where anonymous access is blocked
  hardest.
- **Third-party archives** (PullPush, Arctic Shift). No auth, but they return
  `5xx` a lot and lag on recent content. Last resort only.

---

## Responsible use

This tool collects **public** content you could read in a browser while logged
in. Please:

- Keep `SLEEP` reasonable (default 2s) so one crawl doesn't hammer Reddit.
- Don't use it to target, dox, or deanonymize private individuals.
- Don't use it to evade a ban or reach content your account can't see.
- Follow Reddit's [User Agreement](https://www.redditinc.com/policies/user-agreement)
  and the rules of the communities you collect from. You are responsible for how
  you use scraped data (including privacy law where you live).

The cookie only ever lives on your machine (env var or a git-ignored
`cookie.txt`); it is never sent anywhere except to Reddit.

---

## 中文快速开始

一句话:它把某个话题在 Reddit 上的帖子和**全部评论**抓成 CSV/JSONL,之后你在本地任意筛选,不需要 Reddit API 权限。原理是复用你浏览器里**已登录的 session cookie**(因为匿名访问 Reddit 的 `.json` 现在一律 403)。

1. `pip install -r requirements.txt`
2. 取 cookie(唯一的手动步骤):按 **[docs/cookie_setup.md](docs/cookie_setup.md)** 的图文步骤,从 DevTools 的 Network → `www.reddit.com` 请求 → Request Headers → `Cookie:` 复制那一整串,存进 `cookie.txt`。
3. 改话题:编辑 `reddit-scraper/scripts/scrape_reddit.py` 顶部 `CONFIG`,把 `TOPIC`、`CORE_QUERIES`(所有变体/缩写/误写)、`CORE_TERMS` 换成你的。
4. 抓取:`REDDIT_COOKIE="$(cat cookie.txt)" python scrape_reddit.py`
5. 离线筛:`python filter_corpus.py TOPIC_all_comments_raw.jsonl --lang en --top 1000 --out result.csv`

⚠️ **cookie 等于账号密码**:绝不要提交进仓库、绝不要贴给别人、截图要打码。泄露了就登出 reddit 让它失效。仓库 `.gitignore` 已排除 `cookie.txt` 和抓取产生的数据文件。

---

## License

[MIT](LICENSE)

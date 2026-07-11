# How to grab your Reddit session cookie (with screenshots)

This scraper signs its requests with **your already-logged-in browser session**,
so Reddit treats them as authenticated and stops returning `403`. No Reddit API
app, no approval. The one manual step is copying your session cookie out of the
browser once. It takes about a minute.

> ⚠️ **Your cookie is a password.** Anyone who has it can log into your account
> without your password. Never paste it into a chat, never commit it to a repo,
> and blur it out of any screenshots you share. The screenshots below show a
> cookie belonging to a session that has since been logged out and invalidated.

> ℹ️ **Why not `document.cookie` in the Console?** Reddit's login cookies
> (`reddit_session`, `token_v2`) are `HttpOnly`, so they don't appear there.
> You must copy them from the Network request headers, as shown below.

---

## Step 1 — Open DevTools and go to the Network tab

Log into `reddit.com` in your browser (make sure your avatar shows, so you're
actually signed in). Press **F12** (or right-click → *Inspect*) to open
DevTools. If you don't see a **Network** tab, click the **`»`** overflow arrow
at the top of the DevTools panel and choose **Network** from the menu.

![Open the Network tab from the DevTools overflow menu](images/01-open-network.png)

---

## Step 2 — Reload, then click the `www.reddit.com` document request

With the Network tab open, **reload the page** (F5) so requests start filling the
list. Click the top request named **`www.reddit.com`** (its *Type* is
`document`). On the right, open the **Headers** sub-tab. The **General** section
should show `Request URL: https://www.reddit.com/` and `Status Code: 200`, which
confirms you clicked the right request.

![Click the www.reddit.com document request and open Headers](images/02-open-request-headers.png)

---

## Step 3 — Find the `Cookie` line under Request Headers

Still in **Headers**, scroll down to the **Request Headers** section and find the
line that starts with **`Cookie:`**. Its value is a long string like
`csv=2; edgebucket=...; reddit_session=...; token_v2=...`. That whole value is
what you need.

![The Cookie line under Request Headers](images/03-find-cookie.png)

---

## Step 4 — Copy the entire cookie value

Select the **entire** value after `Cookie:` and copy it (right-click →
**Copy**, or select + Ctrl/Cmd-C). Make sure you grab all of it — it includes
`reddit_session` and `token_v2`, which are what actually authenticate you.

![Copy the full cookie value](images/04-copy-cookie.png)

> **Alternative that's easier to select:** right-click the `www.reddit.com`
> request → **Copy → Copy as cURL**, paste into a text editor, and pull the
> cookie string out of the `-H 'cookie: ...'` (or `-b '...'`) part.

---

## Give the cookie to the scraper

Do **not** paste it into the code. Use one of these (the script checks in order):

**1. `cookie.txt` file (simplest)** — create a file named `cookie.txt` next to
the script containing just the cookie string on one line, then:

```bash
REDDIT_COOKIE="$(cat cookie.txt)" python scrape_reddit.py
```

`cookie.txt` is already in `.gitignore`, so it won't be committed.

**2. Environment variable directly:**

```bash
export REDDIT_COOKIE='csv=2; edgebucket=...; reddit_session=...; token_v2=...'
python scrape_reddit.py
```

---

## When it stops working

Session cookies expire after a few days to a couple of weeks. If a run suddenly
prints `HTTP 403 (cookie may be stale/invalid)` or dumps an HTML page instead of
JSON, your session lapsed — just repeat Steps 1–4 to grab a fresh cookie.

If you'd rather not use cookies at all, see the **OAuth (PRAW)** note in the main
[README](../README.md#alternatives-if-you-dont-want-to-use-a-cookie): a personal
Reddit "script" app is self-serve and instant, and works from any IP.

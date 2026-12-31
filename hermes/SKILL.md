---
name: podcastify
description: "Turn an article URL into an Open Tabs podcast episode and publish it to the user's Apple Podcasts feed. Also check status, list or remove episodes."
version: 0.2.0
author: rachok + Claude
license: MIT
platforms: [macos]
metadata:
  hermes:
    tags: [Podcast, Audio, Articles, Publishing]
---

# Podcastify (Open Tabs)

Use this when the user sends an article link to listen to ("make a podcast of…", "podcastify…", "add to Open
Tabs"), or asks about their podcast feed.

## Make an episode: one command, copy it exactly

```bash
~/claude/projects/podcastify/bin/podcastify-go "<URL>"
```

It prints one verdict word on the first line. Do what it says, and nothing else:

| Verdict | Do this |
|---|---|
| `STARTED` | Reply with the title and author, and say it'll be ready in ~10-15 min with a Telegram message when it's in the feed. Done. Don't poll. |
| `NEED AUTHOR` | Find the author in the article text if it's obvious, otherwise ask the user. Re-run with `--author "Name"` added. |
| `BLOCKED` | The site blocks bots. Never try to get around it. Ask the user to paste the text. Save it to `~/claude/data/podcasts/inbox/<slug>.md` with `# Title` as the first line, then run `podcastify-go --file <path> --source-url "<URL>"`. |
| `TOO SHORT` | The page needs a login or JavaScript. Ask the user to paste the text, then handle it like `BLOCKED`. |
| `BUSY` | An episode is already being made. Tell the user and offer to start this one after it. |
| `ERROR` | Show the user the error lines. Don't retry with different options — except HTTP 404: check "ERROR with HTTP 404" below first. |

Use only these options: `--author`, `--title`, `--file` and `--source-url`. There are no others; never invent any.

## Tweet links (x.com / twitter.com)

Try `podcastify-go` on the tweet URL first: X long-form **articles** work directly (title, author and links included). A **plain tweet** that just links somewhere comes back `TOO SHORT`. Then resolve it: fetch `https://api.fxtwitter.com/<user>/status/<id>`, and the JSON `raw_text.facets[].replacement` fields give the real URL behind any t.co link. Podcastify that URL. If the tweet links to nothing and is the content itself, handle it like `TOO SHORT`.

## ERROR with HTTP 404: verify before giving up

An origin can flap (mid-deploy, CDN inconsistency) even when the page is live and indexed. Before reporting failure: web-search the article title — if it's indexed anywhere (Google, HN), the 404 is transient, not a dead link. For static-site/GitHub Pages blogs, the source is usually a public repo: check recent commits via the GitHub API (`api.github.com/repos/<owner>/<repo>/commits`), then fetch the post's raw markdown from `raw.githubusercontent.com` (Jekyll posts live under `_posts/`). Strip frontmatter, save to the inbox with `# Title` first, and run `--file` like `BLOCKED` (Markdown links in the file are kept for the show notes).

## Other requests

Run these from `~/claude/projects/podcastify`:

| Request | Command |
|---|---|
| "Is it done?" | `bin/podcastify-go --status` (`RUNNING` or `IDLE`, plus the last log lines; a `published ->` line means done) |
| "What's in the feed?" | `uv run podcastify --list` |
| Remove an episode (confirm with the user first) | `uv run podcastify --remove <folder-name>` |

Show page: https://rachokthebot-dev.github.io/podcast-feed/<secret>/

## Rules

- Never edit `~/claude/projects/podcast-feed`, `config.toml` or `prompts/` unless the user explicitly asks.
- Never add `<itunes:block>` to the feed.
- Reply briefly: the title, the author and when it'll be ready.

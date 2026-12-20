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
| `STARTED` | Reply with the title and author, and say it'll be ready in ~30 min with a Telegram message when it's in the feed. Done. Don't poll. |
| `NEED AUTHOR` | Find the author in the article text if it's obvious, otherwise ask the user. Re-run with `--author "Name"` added. |
| `BLOCKED` | The site blocks bots. Never try to get around it. Ask the user to paste the text. Save it to `~/claude/data/podcasts/inbox/<slug>.md` with `# Title` as the first line, then run `podcastify-go --file <path> --source-url "<URL>"`. |
| `TOO SHORT` | The page needs a login or JavaScript. Ask the user to paste the text, then handle it like `BLOCKED`. |
| `BUSY` | An episode is already being made. Tell the user and offer to start this one after it. |
| `ERROR` | Show the user the error lines. Don't retry with different options. |

Use only these options: `--author`, `--title`, `--file` and `--source-url`. There are no others; never invent any.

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

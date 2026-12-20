---
name: podcastify
description: "Turn an article URL into an Open Tabs podcast episode (host/guest conversation, local Qwen4 + Phonon voices) and publish it to the user's Apple Podcasts feed. Also list, re-voice or remove episodes."
version: 0.1.0
author: rachok + Claude
license: MIT
platforms: [macos]
metadata:
  hermes:
    tags: [Podcast, Audio, Articles, Publishing]
---

# Podcastify (Open Tabs)

The pipeline lives in `~/claude/projects/podcastify` (Python, `uv run podcastify ...`). For an article URL it:
1. Fetches the text.
2. Writes a friendly host/guest conversation with the local Qwen4 model, through the proxy on :11500, which
   starts the model on demand.
3. Voices it with Phonon 13M, with Easton as host and Everly as guest.
4. Draws a cover.
5. Picks show-notes links.
6. Publishes to the user's podcast feed.

Show page: https://rachokthebot-dev.github.io/podcast-feed/<secret>/
Code: https://github.com/rachokthebot-dev/podcastify

## When to use

- "Make a podcast of this article", "podcastify <url>", "add this to Open Tabs", or the user sends a link and asks
  to listen to it.
- "What's in my podcast feed?", "remove that episode", "re-voice the episodes".

## Make an episode (the main job)

1. **Preview first** (a few seconds; nothing is generated):
   ```bash
   cd ~/claude/projects/podcastify && uv run podcastify "<URL>" --check
   ```
   - If it warns **no author found**, ask the user for the author, or take it from the preview text if it's
     obvious, and pass `--author "Name"`.
   - If the title is wrong, pass `--title "..."`.
   - If it warns **very little text**, the page needs a login or JavaScript. Tell the user and stop.
   - If it fails with **"refused automated access"** (HTTP 403, 429 or a redirect loop), the site blocks bots.
     Do NOT try to get around it: no other user agents, headless browsers, scraping skills, proxies or
     archive/cache mirrors. Tell the user the site blocks automated access, and ask them to send the article as
     one of these:
     - pasted text
     - a saved page (.html)
     - a .txt or .md file

     Then save pasted text to `~/claude/data/podcasts/inbox/<slug>.md` (first line `# Title`). For a file they
     send, use the path Hermes saved it to, under `~/.hermes/cache/documents/`. Run the preview with
     `uv run podcastify --file <path> --source-url "<URL>" --check`, and pass `--author` if it's missing.
2. **For a saved article**, the background command in step 3 uses `--file <path> --source-url "<URL>"` in place of
   `"<URL>"`. Everything else is the same.
3. **Start it in the background** via the Hermes terminal tool with `background=true, notify=true` —
   shell `nohup ... &` wrappers are rejected by the runtime. It takes about 30 minutes:
   ```bash
   cd ~/claude/projects/podcastify && mkdir -p ~/claude/data/podcasts/logs && \
   caffeinate -i uv run podcastify "<URL>" --notify [--author "Name"] \
     > ~/claude/data/podcasts/logs/$(date +%Y%m%d-%H%M%S).log 2>&1
   ```
   `--notify` is a valueless flag (the Telegram target comes from config) — never pass it an argument.
   `--notify` sends the user a Telegram message through this bot when the episode is in the feed, or if it fails.
   Don't wait for it or poll it.
4. **Reply right away** with the title, the author, roughly how long until it's ready (about 30 minutes), and that
   a Telegram message will arrive when it's done. Mention that replies may be slower meanwhile, because the
   pipeline shares the local model.

Only one run at a time. Before starting, check that nothing is running:
`pgrep -fl "bin/podcastify" || echo idle`. If a run is busy, tell the user and offer to start after it.

## Other commands (from `~/claude/projects/podcastify`)

```bash
uv run podcastify --list                      # episodes in the feed (folder name, minutes, title, author)
uv run podcastify --remove <folder-name>      # remove an episode from the feed (ask the user to confirm first)
uv run podcastify --render ~/claude/data/podcasts/<folder> --notify   # re-voice + republish (~2 min, no LLM)
uv run podcastify --rescript ~/claude/data/podcasts/<folder> --notify # rewrite the script after prompt edits (~30 min, background)
```

The latest run's log is the newest file in `~/claude/data/podcasts/logs/`. If the user asks "is it done?", read its
last lines: a `published ->` line means it's done, and a `Traceback` means it failed.

## Settings the user may ask to change

- Voices, length and pacing are in `config.toml`:
  - `[voices]` holds the host and guest. Phonon voice list: `uvx ptts --list-voices`.
  - `target_minutes` sets the length. The default is 16, which comes out around 18–20 minutes.
- Tone, format and memory techniques are in `prompts/*.md`.
- Only change these when the user asks. Say which file you changed, then use `--rescript` (for prompts) or
  `--render` (for voices).

## Rules

- Never edit `~/claude/projects/podcast-feed` by hand. The pipeline owns it and pushes it to GitHub Pages.
- Never add `<itunes:block>` to the feed: it stopped Apple Podcasts from loading the show.
- The feed URL the user follows is `.../feed.xml?v=2`. Don't change the secret folder name in `config.local.toml`.
- The articles belong to their authors and episodes are for personal listening. Don't submit the feed to podcast
  directories.
- If the local model is unavailable (`LLM failed`), tell the user rather than looping. The proxy normally starts
  it within a minute.

## Reporting back

Keep it short: the episode title and author, its length once known, and the show page link.

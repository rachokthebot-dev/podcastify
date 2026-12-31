# podcastify → Open Tabs

Turn an article into a podcast episode you can listen to in Apple Podcasts. Claude writes the script
(through the Claude Code CLI, so the article text leaves your machine); the voices, cover art and show notes are made
locally on a Mac. A fully local script writer is available with `writer = "local"`.

The episode is a friendly two-person conversation, in the style of daily explainer shows: a curious host asks
the questions a listener would, and a guest who has read the article closely explains it, staying close to the
author's wording and keeping the technical details. Each chapter ends with a takeaway that is given room to sink
in, and the episode closes with a recap of every chapter. Target length is 15–20 minutes.

## How it works

```
URL ─fetch─▶ sections ─Claude─▶ host/guest script ─Phonon─▶ MP3 + chapters ─▶ feed.xml + show page (GitHub Pages)
                                                        ERNIE ─▶ cover art ─┘
```

1. **Fetch.** X/Twitter articles come through the fxtwitter API; other pages through
   [trafilatura](https://github.com/adbar/trafilatura). The text is split into sections on its headings. Articles
   without headings are chunked into ~300-word sections.
2. **Plan.** The LLM groups sections into at most 5 chapters, each with a big idea, a memory hook and an opening
   hook, plus a visual metaphor for the cover.
3. **Write.** One conversation per chapter, with a word budget proportional to that chapter's share of the
   article.
   - A **coverage check** extracts the source's specifics (numbers, names, acronyms) and checks they made it into
     the dialogue. If too many are missing, the model retries with the missing list.
   - A **tighten** pass shortens chapters that overshoot their budget by more than 20%, keeping the specifics.
4. **Voice.** Each line is rendered separately and stitched together with pacing set by line kind:
   - quick gaps after reactions
   - normal gaps in conversation
   - slower takeaways followed by a long silence
   - a soft chime between chapters

   ffmpeg encodes an MP3 with ID3 chapter markers.
5. **Show notes.** Links are captured from the same download as the article text (no second fetch). The LLM keeps only the article's substantial links (papers, in-depth posts, talks) and lists
   named resources worth looking up, each with a search link. It drops homepages and famous products. The original
   article is always linked.
6. **Art and publishing.**
   - The show cover and each episode's cover are generated locally.
   - The MP3 goes into a GitHub Pages repo.
   - `feed.xml` and a mobile show page (`index.html`) are rebuilt and pushed.
   - Each render gets a new file name so Podcasts picks up re-renders.

## Model choices

| Stage | Model | Why |
|---|---|---|
| Script | **Claude** (`claude -p --model opus`, whole episode in one call; `podcastify/claude_writer.py`) | Won a blind naturalness test against the local writer (round 4 below). Uses your Claude subscription. |
| Script (local) and show notes | Qwen4-35B-A3B behind an OpenAI-compatible endpoint with `response_format: json_schema` | Picks the show-notes links. Writes the script too if `writer = "local"`, using the per-chapter steps in "How it works". |
| Voice | **[Phonon 13M](https://huggingface.co/gradium/phonon-13m-en)** (Gradium, gated: request access), voices **Easton** (host) and **Everly** (guest) | Won three blind listening rounds (below). It's tiny and fast. Licence CC BY-NC 4.0, so personal use only. Without access, set `model = ""` to use the public 31M. |
| Voice (fallback) | [Kokoro-82M](https://huggingface.co/prince-canuma/Kokoro-82M) via [mlx-audio](https://github.com/Blaizzy/mlx-audio) | Fast and reliable, and has speed control; set `engine = "kokoro"`. |
| Art | ERNIE-Image-Turbo (mflux, via `local-image`) | Renders title text cleanly most of the time. Re-roll the seed when it doesn't. |

**Voice bake-off** (`scripts/voice_bakeoff.py`, December 2026): the same one-minute host/guest excerpt, judged
blind as an episode in the feed.

| Round | Candidates | Winner |
|---|---|---|
| 1 | Kokoro (2 voice pairs), Phonon 31M, Chatterbox Turbo, Qwen3-TTS 1.7B, VibeVoice 1.5B | **Phonon** |
| 2 | Four Phonon voice pairs | **Easton/Everly** |
| 3 | Phonon 31M vs 13M, both Easton/Everly | **13M** ("sounds more human") |
| 4 | Scripts: old local prompts, new local prompts, Claude | **Claude** |

- Higgs Audio v3 was dropped: its weights need PyTorch, and the community MLX conversion doesn't load.
- The newer Phonon models (4.5M, 6.8M, 13M) are gated on Hugging Face. The 31M catalog voices work on 13M.

## Prompt design

The default writer uses `claude/episode.md`; `plan`, `opening`, `chapter`, `tighten` and `recap` are for the local
writer. All prompts are in `prompts/` and are filled with `{placeholders}`. Edit them, then run `--rescript`.

| Prompt | Job | Key rules |
|---|---|---|
| `claude/episode.md` | The whole episode (default writer) | Two co-hosts, not an interview; varied rhythm; no stock phrases; every detail kept |
| `plan.md` | Chapters, big ideas, memory hooks, cover scene | Chapters are contiguous and in article order, with no new claims |
| `opening.md` | First 30–45 s | Host opens with the hook, introduces the topic, author and guest |
| `chapter.md` | Each chapter's dialogue | See below |
| `tighten.md` | Shorten an over-budget chapter | Keep every specific, the transitions, reactions and takeaways |
| `recap.md` | Closing recap | Every chapter's big idea plus memory hook, marked as takeaways |
| `resources.md` | Show notes | Substantial links and resources only; never invent |

What `chapter.md` asks for:
- **Transitions.** The host steers into each topic ("let's talk about…, this part surprised me") instead of
  announcing titles.
- **Natural speech.** Reactions ("Huh.", "Wait, really?"), at least one skeptical push-back, everyday analogies,
  and light disfluencies ("um", "I mean", restarts) in about 2–3 places per chapter.
- **Takeaways.** Each chapter ends with a takeaway line plus a short echo from the guest, so it sinks in.
- **Fidelity.** Faithful to the article: every name, number and hedge, jargon explained, and nothing invented.

Each line carries a `kind` (`talk` / `reaction` / `takeaway`) that drives the audio pacing.

## Setup

Requires macOS on Apple Silicon, [uv](https://docs.astral.sh/uv/), ffmpeg, a logged-in
[Claude Code](https://claude.com/claude-code) CLI and a local LLM server.

```bash
uv sync
```

Edit `config.toml`. To publish, create a GitHub Pages repo and put an unguessable folder name in
`config.local.toml` (gitignored):

```toml
[publish]
secret = "some-random-hex"
```

## Usage

```bash
uv run podcastify URL                 # fetch, write the script, render, publish
uv run podcastify URL --author "A and B" --title "…"   # override bad page metadata
uv run podcastify URL --script-only   # stop after script.json, to review or edit it
uv run podcastify --rescript DIR      # rewrite the script after editing prompts/*.md, render, publish
uv run podcastify --render DIR        # re-voice only (e.g. after changing voices), publish
uv run podcastify --publish DIR       # publish an existing episode
uv run podcastify --remove NAME       # remove an episode (folder name) from the feed
```

Sites that block automated access (HTTP 403) aren't worked around: save the article and run
`--file PATH --source-url URL` (.txt, .md or .html). Other options: `--check` previews the title, author and length without generating anything. `--list` shows the feed.
`--notify` sends a Telegram message through the Hermes bot when the run finishes or fails; the chat id goes in
`config.local.toml` `[notify] telegram_chat`.

**For agents:** `bin/podcastify-go URL` previews the article, then starts the run in the background with
`--notify`. It prints a one-word verdict (STARTED, NEED AUTHOR, BLOCKED, TOO SHORT, BUSY, ERROR), so an agent
needs one command per step. `bin/podcastify-go --status` reports progress.

**From Hermes:** the `podcastify` Hermes skill (template in `hermes/SKILL.md`; install it to
`~/.hermes/skills/media/podcastify/`) runs the whole flow from a chat message. It previews the article, starts the
run in the background with `--notify`, and can list, re-voice or remove episodes.

Add `--no-publish` to keep an episode local. Episodes go to `~/claude/data/podcasts/<date>-<slug>/`
(`article.md`, `script.json`, `script.txt`, `episode.mp3`). A full run takes about 10 minutes on an M4 Mac mini
(script 1-3 min, voices under 1 min, the rest mostly cover art).

**Listen:** in Apple Podcasts, go to Library → ⋯ → *Follow a Show by URL* and paste
`https://<user>.github.io/<repo>/<secret>/feed.xml`. On the Mac it's File → Follow a Show by URL.
Anyone with the URL can listen. The feed is unlisted: it only appears in directories if you submit it.
Don't add `<itunes:block>`: it stopped Apple Podcasts from loading the show at all.

## Tuning

| What | Where |
|---|---|
| Voice engine and voices | `config.toml` `[voices]` |
| Pauses, takeaway pacing | `config.toml` `[pacing]` |
| Host and guest names | `config.toml` `[show]` |
| Length | `config.toml` `target_minutes`, `words_per_minute` |
| Chapters, detail coverage | `config.toml` `max_parts`, `coverage_min` |
| Tone, format, memory techniques | `prompts/*.md` |

## License

MIT for the code. Article content belongs to its authors; this tool is meant for personal listening. Phonon
weights are CC BY-NC 4.0.

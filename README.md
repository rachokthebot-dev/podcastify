# podcastify → Open Tabs

Turn an article into a podcast episode you can listen to in Apple Podcasts. Everything runs locally on a Mac:
a local LLM writes the script and a local TTS model voices it.

The episode is a friendly two-person conversation: a curious host asks the questions a listener would, and a
guest who has read the article closely explains it, staying close to the author's wording and keeping the
technical details. Each chapter ends with a short recap built around a memory hook, and the episode closes
with a recap of every chapter. Target length is 15–20 minutes.

## How it works

```
URL ──fetch──▶ article sections ──Qwen4──▶ conversation script ──Kokoro──▶ MP3 with chapters ──▶ RSS feed (GitHub Pages)
```

1. **Fetch.** X/Twitter articles come through the fxtwitter API; other pages through
   [trafilatura](https://github.com/adbar/trafilatura). The text is split into sections on its headings.
2. **Plan.** The LLM groups sections into at most 5 chapters, each with a big idea and a memory hook, plus an
   opening hook.
3. **Write.** One conversation per chapter, with a word budget proportional to that chapter's share of the
   article. A **coverage check** extracts the source's specifics (numbers, names, acronyms) and checks they
   made it into the dialogue. If too many are missing, the model retries with the missing list.
4. **Voice.** [Kokoro-82M](https://huggingface.co/prince-canuma/Kokoro-82M) via
   [mlx-audio](https://github.com/Blaizzy/mlx-audio) renders the host and guest voices. ffmpeg encodes an
   MP3 with ID3 chapter markers.
5. **Art.** The show cover and each episode's cover are generated locally (ERNIE-Image-Turbo via `local-image`); the plan step writes the episode's visual metaphor.
6. **Publish.** The MP3 is copied into a GitHub Pages repo, `feed.xml` is rebuilt, and the result is pushed.

The LLM is any OpenAI-compatible chat endpoint that supports `response_format: json_schema`. Mine is Qwen4-35B-A3B
on llama.cpp behind a local proxy that starts it on demand.

## Setup

Requires macOS on Apple Silicon, [uv](https://docs.astral.sh/uv/), ffmpeg and a local LLM server.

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
uv run podcastify URL --script-only   # stop after script.json, to review or edit it
uv run podcastify --rescript DIR      # rewrite the script after editing prompts/*.md, render, publish
uv run podcastify --render DIR        # re-render only (e.g. after changing voices)
uv run podcastify --publish DIR       # publish an existing episode
```

Add `--no-publish` to keep an episode local. Episodes go to `~/claude/data/podcasts/<date>-<slug>/`
(`article.md`, `script.json`, `script.txt`, `episode.mp3`).

**Listen:** in Apple Podcasts, go to Library → ⋯ → *Follow a Show by URL* and paste
`https://<user>.github.io/<repo>/<secret>/feed.xml`. On the Mac it's File → Follow a Show by URL.
Anyone with the URL can listen. The feed is unlisted: it only appears in directories if you submit it.

## Tuning

| What | Where |
|---|---|
| Voices, speed | `config.toml` `[voices]` (Kokoro ids: `af_heart`, `am_michael`, `bf_emma`, `bm_george`, …) |
| Host and guest names | `config.toml` `[show]` |
| Length | `config.toml` `target_minutes`, `words_per_minute` |
| Chapters, detail coverage | `config.toml` `max_parts`, `coverage_min` |
| Tone, format, memory techniques | `prompts/*.md` (`plan`, `opening`, `chapter`, `recap`). Placeholders look like `{name}` |

## License

MIT for the code. Article content belongs to its authors; this tool is meant for personal listening.

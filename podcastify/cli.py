"""podcastify URL  -> script.json + episode.mp3 in ~/claude/data/podcasts/<slug>/

  podcastify URL                 fetch, write script with the local model, render audio
  podcastify URL --script-only   stop after script.json (edit it, then render)
  podcastify --render DIR        re-render DIR/script.json (e.g. after changing voices in config.toml)
  podcastify --rescript DIR      rewrite DIR/script.json after editing prompts/*.md (unchanged sections are reused), render
  podcastify --publish DIR       push DIR/episode.mp3 to the podcast feed
  podcastify --remove NAME       delete an episode (folder name) from the feed
  podcastify --list              episodes currently in the feed
  podcastify URL --check         preview title, author, sections and length without generating anything
  podcastify --file PATH --source-url URL   use a saved article (.txt/.md/.html) when the site blocks automated access

Add --notify to get a Telegram message (Hermes bot) when the run finishes or fails.

Runs with a URL or --render publish to the feed at the end unless --no-publish.
"""
import argparse
import json
import re
import sys
import time
import tomllib
from pathlib import Path

from . import claude_writer, fetch, notify, publish, script, tts

ROOT = Path(__file__).resolve().parent.parent
OUT = Path.home() / "claude/data/podcasts"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url", nargs="?")
    ap.add_argument("--script-only", action="store_true")
    ap.add_argument("--render", metavar="DIR", help="re-render an existing episode folder")
    ap.add_argument("--rescript", metavar="DIR", help="re-run the script prompts for an episode folder")
    ap.add_argument("--remove", metavar="NAME", help="remove an episode (folder name) from the feed")
    ap.add_argument("--publish", metavar="DIR", help="publish an existing episode folder")
    ap.add_argument("--author", help="override the author found on the page")
    ap.add_argument("--title", help="override the title found on the page")
    ap.add_argument("--no-publish", action="store_true")
    ap.add_argument("--notify", action="store_true", help="Telegram message (Hermes bot) when done or failed")
    ap.add_argument("--list", action="store_true", help="list the episodes in the feed")
    ap.add_argument("--check", action="store_true", help="preview what would be fetched, then stop")
    ap.add_argument("--file", help="saved article (.txt/.md/.html) instead of fetching the URL")
    ap.add_argument("--source-url", help="original article URL for the show notes (with --file)")
    ap.add_argument("--config", default=str(ROOT / "config.toml"))
    a = ap.parse_args()
    sys.stdout.reconfigure(line_buffering=True)
    cfg = tomllib.loads(Path(a.config).read_text())
    local = Path(a.config).with_name("config.local.toml")   # private overrides, not committed
    if local.exists():
        for k, v in tomllib.loads(local.read_text()).items():
            cfg.setdefault(k, {}).update(v)
    try:
        msg = run(a, cfg)
    except Exception as e:
        if a.notify:
            notify.telegram(cfg, f"Open Tabs: failed on {a.url or a.render or a.rescript or a.publish}\n{type(e).__name__}: {e}"[:3500])
        raise
    if a.notify and msg:
        notify.telegram(cfg, msg)


def write_script(cfg, title, author, secs):
    """Claude (CLI) writes the script by default since the 2026-12-31 blind test; [llm] writer = "local" uses Qwen4."""
    if cfg["llm"].get("writer", "claude") == "claude":
        return claude_writer.build(cfg, title, author, secs)
    return script.build(cfg, title, author, secs)


def run(a, cfg) -> str:
    """Do the requested work; return a one-line summary for the notification."""
    p = cfg["publish"]
    page = f'{p["base_url"].rstrip("/")}/{p["secret"]}/'
    if a.list:
        eps = json.loads((Path(p["repo_dir"]).expanduser() / p["secret"] / "episodes.json").read_text())
        for e in sorted(eps, key=lambda e: e["date"], reverse=True):
            print(f'{e["episode"]}  {round(e["seconds"] / 60)} min  {e["title"]} ({e["author"]})')
        return ""
    if a.remove:
        publish.remove(cfg, a.remove)
        return f"Open Tabs: removed {a.remove}"
    if a.publish:
        publish.publish(cfg, Path(a.publish))
        return f"Open Tabs: republished {Path(a.publish).name}\n{page}"
    if a.render or a.rescript:
        d = Path(a.render or a.rescript)
        doc = json.loads((d / "script.json").read_text())
        if a.rescript:
            t0 = time.time()
            doc = write_script(cfg, doc.get("original_title") or doc["title"], doc["author"], doc["sections"]) | {
                "url": doc.get("url"), **({"found_links": doc["found_links"]} if "found_links" in doc else {})}
            (d / "script.json").write_text(json.dumps(doc, indent=2, ensure_ascii=False))
            print(f"script rewritten in {(time.time() - t0) / 60:.1f} min")
    else:
        if a.file:
            title, author, md, found = fetch.from_file(a.file)
            a.url = a.source_url or a.url or ""
        else:
            title, author, md, found = fetch.fetch(a.url)
        title, author = a.title or title, a.author or author or "the author"
        secs = fetch.sections(md)
        if a.check:
            words = len(md.split())
            print(f"title: {title}\nauthor: {author}\nwords: {words}\nsections: {len(secs)}\nlinks: {len(found)}\n"
                  f"first words: {md[:200].strip()!r}")
            if author == "the author":
                print("WARNING: no author found; pass --author")
            if words < 300:
                print("WARNING: very little text; the page may need a login or render with JavaScript")
            return ""
        print(f"{title} by {author}: {len(secs)} sections, {len(md.split())} words")
        t0 = time.time()
        doc = write_script(cfg, title, author, secs)
        doc["url"], doc["found_links"] = a.url, found
        # Folder (and episode id) from the English title: non-Latin titles would otherwise collapse to digits.
        slug = re.sub(r"[^a-z0-9]+", "-", doc["title"].lower())[:60].strip("-") or "episode"
        d = OUT / (time.strftime("%Y-%m-%d-") + slug)
        d.mkdir(parents=True, exist_ok=True)
        (d / "article.md").write_text(f"# {title}\n\n{md}")
        (d / "script.json").write_text(json.dumps(doc, indent=2, ensure_ascii=False))
        print(f"-> {d}")
        print(f"script written in {(time.time() - t0) / 60:.1f} min")
        if a.script_only:
            return f"Open Tabs: script ready for {title}\n{d / 'script.txt'}"

    segs = script.segments(doc, cfg)
    (d / "script.txt").write_text("\n\n".join(
        (f"=== {s['chapter']} ===\n" if s["chapter"] else "") + f"[{s['voice']}] {s['text']}" for s in segs))
    t0 = time.time()
    v = cfg["voices"]
    if cfg["pacing"].get("style", "natural") == "natural":
        dur = tts.render_natural(doc, {"host": v["host"], "guest": v["guest"]}, d / "episode.mp3",
                                 v.get("engine", "kokoro"), v.get("model", ""))
    else:
        dur = tts.render(segs, d / "episode.mp3", doc["title"], doc["author"], v.get("engine", "kokoro"), v.get("model", ""))
    print(f"{d / 'episode.mp3'}: {dur / 60:.1f} min audio, rendered in {(time.time() - t0) / 60:.1f} min")
    if a.no_publish:
        return f'Open Tabs: rendered "{doc["title"]}" ({dur / 60:.0f} min), not published\n{d / "episode.mp3"}'
    publish.publish(cfg, d)
    return f'Open Tabs: new episode "{doc["title"]}" by {doc["author"]} ({dur / 60:.0f} min) is in the feed.\n{page}'

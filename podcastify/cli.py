"""podcastify URL  -> script.json + episode.mp3 in ~/claude/data/podcasts/<slug>/

  podcastify URL                 fetch, write script with the local model, render audio
  podcastify URL --script-only   stop after script.json (edit it, then render)
  podcastify --render DIR        re-render DIR/script.json (e.g. after changing voices in config.toml)
  podcastify --rescript DIR      rewrite DIR/script.json after editing prompts/*.md (unchanged sections are reused), render
  podcastify --publish DIR       push DIR/episode.mp3 to the podcast feed
  podcastify --remove NAME       delete an episode (folder name) from the feed

Runs with a URL or --render publish to the feed at the end unless --no-publish.
"""
import argparse
import json
import re
import sys
import time
import tomllib
from pathlib import Path

from . import fetch, publish, script, tts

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
    ap.add_argument("--config", default=str(ROOT / "config.toml"))
    a = ap.parse_args()
    sys.stdout.reconfigure(line_buffering=True)
    cfg = tomllib.loads(Path(a.config).read_text())
    local = Path(a.config).with_name("config.local.toml")   # private overrides, not committed
    if local.exists():
        for k, v in tomllib.loads(local.read_text()).items():
            cfg.setdefault(k, {}).update(v)

    if a.remove:
        publish.remove(cfg, a.remove)
        return
    if a.publish:
        publish.publish(cfg, Path(a.publish))
        return
    if a.render or a.rescript:
        d = Path(a.render or a.rescript)
        doc = json.loads((d / "script.json").read_text())
        if a.rescript:
            t0 = time.time()
            doc = script.build(cfg, doc["title"], doc["author"], doc["sections"]) | {"url": doc.get("url")}
            (d / "script.json").write_text(json.dumps(doc, indent=2, ensure_ascii=False))
            print(f"script rewritten in {(time.time() - t0) / 60:.1f} min")
    else:
        title, author, md = fetch.fetch(a.url)
        title, author = a.title or title, a.author or author or "the author"
        secs = fetch.sections(md)
        d = OUT / (time.strftime("%Y-%m-%d-") + re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:60])
        d.mkdir(parents=True, exist_ok=True)
        (d / "article.md").write_text(f"# {title}\n\n{md}")
        print(f"{title} by {author}: {len(secs)} sections, {len(md.split())} words -> {d}")
        t0 = time.time()
        doc = script.build(cfg, title, author, secs)
        doc["url"] = a.url
        (d / "script.json").write_text(json.dumps(doc, indent=2, ensure_ascii=False))
        print(f"script written in {(time.time() - t0) / 60:.1f} min")
        if a.script_only:
            return

    segs = script.segments(doc, cfg)
    (d / "script.txt").write_text("\n\n".join(
        (f"=== {s['chapter']} ===\n" if s["chapter"] else "") + f"[{s['voice']}] {s['text']}" for s in segs))
    t0 = time.time()
    dur = tts.render(segs, d / "episode.mp3", doc["title"], doc["author"], cfg["voices"].get("engine", "kokoro"),
                     cfg["voices"].get("model", ""))
    print(f"{d / 'episode.mp3'}: {dur / 60:.1f} min audio, rendered in {(time.time() - t0) / 60:.1f} min")
    if not a.no_publish:
        publish.publish(cfg, d)

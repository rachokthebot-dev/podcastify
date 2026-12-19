"""Copy an episode into the GitHub Pages feed repo, rebuild feed.xml, push.

Layout of the feed repo:  <secret>/feed.xml, <secret>/cover.png, <secret>/<slug>.mp3, <secret>/episodes.json
Feed URL:                 <base_url>/<secret>/feed.xml
"""
import json
import shutil
import subprocess
from email.utils import formatdate
from pathlib import Path
from xml.sax.saxutils import escape

from . import art


def _duration(mp3: Path) -> int:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp3)],
                         capture_output=True, text=True, check=True).stdout
    return int(float(out))


def _notes(doc: dict) -> str:
    lines = [f'A conversation about "{doc["title"]}" by {doc["author"]}.', ""]
    lines += [f'{n + 1}. {c["title"]}: {c["big_idea"]}' for n, c in enumerate(doc["plan"]["chapters"])]
    if doc.get("url"):
        lines += ["", f'Original: {doc["url"]}']
    return "\n".join(lines)


def feed_xml(cfg: dict, eps: list[dict]) -> str:
    p = cfg["publish"]
    base = f'{p["base_url"].rstrip("/")}/{p["secret"]}'
    items = []
    for e in sorted(eps, key=lambda e: e["date"], reverse=True):
        items.append(f"""    <item>
      <title>{escape(e["title"])}</title>
      <description>{escape(e["notes"])}</description>
      <itunes:summary>{escape(e["notes"])}</itunes:summary>
      <enclosure url="{base}/{e["file"]}" length="{e["bytes"]}" type="audio/mpeg"/>
      <guid isPermaLink="false">{escape(e["file"])}</guid>
      <pubDate>{formatdate(e["date"], usegmt=True)}</pubDate>
      <itunes:duration>{e["seconds"]}</itunes:duration>
      <itunes:author>{escape(e["author"])}</itunes:author>
      <itunes:image href="{base}/{e.get("image", "cover.png")}"/>
    </item>""")
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd">
  <channel>
    <title>{escape(p["show_title"])}</title>
    <link>{base}/feed.xml</link>
    <language>en</language>
    <description>{escape(p["show_description"])}</description>
    <itunes:author>podcastify</itunes:author>
    <itunes:image href="{base}/cover.png"/>
    <itunes:explicit>false</itunes:explicit>
    <itunes:block>Yes</itunes:block>
{chr(10).join(items)}
  </channel>
</rss>
"""


def publish(cfg: dict, ep_dir: Path, log=print) -> str:
    p = cfg["publish"]
    repo = Path(p["repo_dir"]).expanduser()
    dest = repo / p["secret"]
    dest.mkdir(parents=True, exist_ok=True)
    doc = json.loads((ep_dir / "script.json").read_text())
    # Each render gets its own file name (and so its own guid): Podcasts won't refresh an episode it already knows.
    mtime = (ep_dir / "episode.mp3").stat().st_mtime
    file = f"{ep_dir.name}-{int(mtime)}.mp3"
    index = dest / "episodes.json"
    eps = json.loads(index.read_text()) if index.exists() else []
    for old in [e for e in eps if e.get("episode", e["file"].removesuffix(".mp3")) == ep_dir.name and e["file"] != file]:
        (dest / old["file"]).unlink(missing_ok=True)   # replaced render
    eps = [e for e in eps if e.get("episode", e["file"].removesuffix(".mp3")) != ep_dir.name]
    shutil.copy(ep_dir / "episode.mp3", dest / file)
    if not (dest / "cover.png").exists():
        art.generate(art.SHOW_SCENE, dest / "cover.png")
    image = ep_dir.name + ".png"
    if not (dest / image).exists():
        log("  generating episode art")
        art.generate(art.episode_scene(doc), dest / image)

    eps.append({"episode": ep_dir.name, "file": file, "title": doc["title"], "author": doc["author"], "notes": _notes(doc),
                "image": image, "bytes": (dest / file).stat().st_size, "seconds": _duration(dest / file),
                "date": mtime})
    index.write_text(json.dumps(eps, indent=2, ensure_ascii=False))
    (dest / "feed.xml").write_text(feed_xml(cfg, eps))

    git = lambda *a: subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True, text=True)
    git("add", "-A")
    git("commit", "-m", f"Add episode: {doc['title']}")
    git("push")
    url = f'{p["base_url"].rstrip("/")}/{p["secret"]}/feed.xml'
    log(f"published -> {url}")
    return url

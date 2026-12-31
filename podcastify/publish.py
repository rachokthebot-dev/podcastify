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

from urllib.parse import quote_plus

from . import art, fetch, script


def _duration(mp3: Path) -> int:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp3)],
                         capture_output=True, text=True, check=True).stdout
    return int(float(out))


def _extras(cfg: dict, doc: dict, ep_dir: Path, log=print) -> dict:
    """Non-trivial links and named resources for the show notes; computed once and cached in script.json."""
    if "resources" not in doc and doc.get("sections"):
        log("  picking links and resources for the show notes")
        found = doc.get("found_links")   # saved from the initial fetch; older episodes fall back to a re-fetch
        if found is None:
            found = fetch.links(doc["url"]) if doc.get("url") else []
        listed = "\n".join(f'{i}. {l["text"]} -> {l["url"]}' for i, l in enumerate(found)) or "(none)"
        text = "\n\n".join(s["text"] for s in doc["sections"])
        out = script.ask(cfg, script.prompt("resources", title=doc["title"], author=doc["author"], text=text, links=listed),
                         {"type": "object", "properties": {
                             "links": {"type": "array", "items": {"type": "integer"}},
                             "resources": {"type": "array", "items": {"type": "object", "properties": {
                                 "name": {"type": "string"}, "why": {"type": "string"}}, "required": ["name", "why"]}}},
                          "required": ["links", "resources"]})
        doc["links"] = [found[i] for i in dict.fromkeys(out["links"]) if 0 <= i < len(found)]
        doc["resources"] = out["resources"]
        (ep_dir / "script.json").write_text(json.dumps(doc, indent=2, ensure_ascii=False))
    return doc


def _notes(doc: dict) -> tuple[str, str]:
    """(plain text, HTML) show notes: summary, chapters, links from the article, resources mentioned."""
    chapters = [f'{n + 1}. {c["title"]}: {c["big_idea"]}' for n, c in enumerate(doc["plan"]["chapters"])]
    linked = " ".join(l["text"].lower() for l in doc.get("links", []))
    res = [r for r in doc.get("resources", []) if r["name"].lower() not in linked]
    orig = doc.get("original_title")
    also = f' (original title: "{orig}")' if orig and orig != doc["title"] else ""
    plain = [f'A conversation about "{doc["title"]}" by {doc["author"]}{also}.']
    html = [f'<p>A conversation about "<a href="{escape(doc["url"])}">{escape(doc["title"])}</a>" by {escape(doc["author"])}{escape(also)}.</p>'
            if doc.get("url") else f'<p>{escape(doc["title"])}</p>']
    if chapters:
        plain += ["", *chapters]
        html.append("<p><b>Chapters</b><br>" + "<br>".join(escape(c) for c in chapters) + "</p>")
    if doc.get("links"):
        plain += ["", "Links from the article:", *[f'- {l["text"]}: {l["url"]}' for l in doc["links"]]]
        html.append("<p><b>Links from the article</b><br>" + "<br>".join(
            f'• <a href="{escape(l["url"])}">{escape(l["text"])}</a>' for l in doc["links"]) + "</p>")
    if res:
        plain += ["", "Mentioned in the episode:", *[f'- {r["name"]}: {r["why"]}' for r in res]]
        html.append("<p><b>Mentioned in the episode</b><br>" + "<br>".join(
            f'• <a href="https://duckduckgo.com/?q={quote_plus(r["name"])}">{escape(r["name"])}</a> ({escape(r["why"])})'
            for r in res) + "</p>")
    if doc.get("url"):
        plain += ["", f'Original article: {doc["url"]}']
        html.append(f'<p><b>Original article</b><br><a href="{escape(doc["url"])}">{escape(doc["url"])}</a></p>')
    return "\n".join(plain), "".join(html)


def feed_xml(cfg: dict, eps: list[dict]) -> str:
    p = cfg["publish"]
    base = f'{p["base_url"].rstrip("/")}/{p["secret"]}'
    items = []
    for e in sorted(eps, key=lambda e: e["date"], reverse=True):
        items.append(f"""    <item>
      <title>{escape(e["title"])}</title>
      <description>{escape(e.get("notes_html") or e["notes"])}</description>
      <itunes:summary>{escape(e["notes"])}</itunes:summary>
      <enclosure url="{base}/{e["file"]}" length="{e["bytes"]}" type="audio/mpeg"/>
      <guid isPermaLink="false">{escape(e.get("episode") or e["file"])}</guid>
      <pubDate>{formatdate(e["date"], usegmt=True)}</pubDate>
      <itunes:duration>{e["seconds"]}</itunes:duration>
      <itunes:author>{escape(e["author"])}</itunes:author>
      <itunes:image href="{base}/{e.get("image", "cover.png")}"/>
    </item>""")
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd">
  <channel>
    <title>{escape(p["show_title"])}</title>
    <link>{base}/</link>
    <language>en</language>
    <description>{escape(p["show_description"])}</description>
    <itunes:author>podcastify</itunes:author>
    <itunes:image href="{base}/cover.png"/>
    <itunes:explicit>false</itunes:explicit>
    <itunes:type>episodic</itunes:type>
    <itunes:category text="Technology"/>
    <itunes:owner><itunes:name>{escape(p["show_title"])}</itunes:name></itunes:owner>
{chr(10).join(items)}
  </channel>
</rss>
"""


def page_html(cfg: dict, eps: list[dict]) -> str:
    """Mobile-friendly show page (the feed's <link>): cover, follow button, episodes with players and notes."""
    p = cfg["publish"]
    base = f'{p["base_url"].rstrip("/")}/{p["secret"]}'
    feed = f"{base}/feed.xml"
    cards = []
    for e in sorted(eps, key=lambda e: e["date"], reverse=True):
        mins = round(e["seconds"] / 60)
        day = formatdate(e["date"], usegmt=True)[5:16]
        cards.append(f"""<article>
  <img src="{e.get("image", "cover.png")}" alt="">
  <div>
    <h2>{escape(e["title"])}</h2>
    <p class="meta">{escape(e["author"])} · {day} · {mins} min</p>
    <audio controls preload="none" src="{e["file"]}"></audio>
    <details><summary>Show notes</summary>{e.get("notes_html") or escape(e["notes"])}</details>
  </div>
</article>""")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>{escape(p["show_title"])}</title>
<link rel="alternate" type="application/rss+xml" href="feed.xml">
<style>
  :root {{ color-scheme: dark; --bg:#12162a; --card:#1c2240; --text:#f3efe6; --muted:#a9b0c8; --accent:#f2a65a; }}
  * {{ box-sizing: border-box; }}
  body {{ margin:0; background:linear-gradient(#1a2142, var(--bg) 420px); color:var(--text);
         font:16px/1.5 -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }}
  main {{ max-width: 760px; margin: 0 auto; padding: 28px 18px 60px; }}
  header {{ display:flex; gap:22px; align-items:center; margin-bottom:34px; }}
  header img {{ width:160px; height:160px; border-radius:18px; box-shadow:0 10px 30px #0008; }}
  h1 {{ margin:0 0 6px; font-size:34px; letter-spacing:-.5px; }}
  header p {{ margin:0 0 14px; color:var(--muted); }}
  .btn {{ display:inline-block; background:var(--accent); color:#1b1206; font-weight:600; text-decoration:none;
          padding:9px 16px; border-radius:999px; margin:0 8px 8px 0; font-size:15px; }}
  .btn.ghost {{ background:transparent; color:var(--text); border:1px solid #ffffff33; }}
  article {{ display:flex; gap:16px; background:var(--card); border-radius:16px; padding:16px; margin-bottom:16px; }}
  article > img {{ width:92px; height:92px; border-radius:12px; flex:none; }}
  article > div {{ min-width:0; flex:1; }}
  h2 {{ margin:0; font-size:19px; line-height:1.3; }}
  .meta {{ margin:4px 0 10px; color:var(--muted); font-size:14px; }}
  audio {{ width:100%; }}
  details {{ margin-top:8px; color:#d9dbe6; font-size:15px; }}
  summary {{ cursor:pointer; color:var(--accent); }}
  details a {{ color:#9ec5ff; overflow-wrap:anywhere; }}
  section.about {{ margin-top:40px; padding-top:26px; border-top:1px solid #ffffff1f; color:#d9dbe6; }}
  section.about h3 {{ margin:22px 0 8px; font-size:18px; color:var(--text); }}
  section.about ol {{ padding-left:22px; margin:0; }}
  section.about li {{ margin-bottom:6px; }}
  section.about a {{ color:#9ec5ff; }}
  .small {{ color:var(--muted); font-size:14px; }}
  @media (max-width: 560px) {{ header {{ flex-direction:column; text-align:center; }}
    article {{ gap:12px; padding:14px; }} article > img {{ width:64px; height:64px; }} h2 {{ font-size:17px; }} }}
</style></head>
<body><main>
<header>
  <img src="cover.png" alt="{escape(p["show_title"])} cover">
  <div>
    <h1>{escape(p["show_title"])}</h1>
    <p>{escape(p["show_description"])}</p>
    <a class="btn" href="podcast://{feed.split("://", 1)[1]}{p.get("feed_suffix", "")}">Follow in Podcasts</a>
    <a class="btn ghost" href="feed.xml{p.get("feed_suffix", "")}">RSS feed</a>
    <a class="btn ghost" href="{p["code_url"]}">GitHub</a>
  </div>
</header>
{chr(10).join(cards)}
<section class="about">
  <h3>Why turn articles into podcasts?</h3>
  <p>Great long reads pile up as open tabs and never get read. Turning each one into a short conversation moves it
  to time you already have, like a run, a commute or the dishes. Listening to two people talk it through is also
  easier to follow and remember than a wall of text: the host asks the questions you'd ask, the guest explains with
  the author's own details, and each chapter ends with a takeaway that is given a moment to sink in.</p>

  <h3>How each episode is made</h3>
  <ol>
    <li><b>Read.</b> The article is fetched and split into sections.</li>
    <li><b>Plan.</b> A language model groups the sections into chapters, each with one big idea and a memorable image to hang it on.</li>
    <li><b>Write.</b> The model writes a host/guest conversation for each chapter, with transitions, reactions,
      some pushback and a takeaway. An automatic check makes sure the article's numbers, names and terms made it into the script.</li>
    <li><b>Voice.</b> A text-to-speech model reads the two parts, with pauses shaped for reactions, takeaways and chapter breaks.</li>
    <li><b>Publish.</b> A cover is drawn, show notes list the links and resources worth following up, and the episode is added to this feed.</li>
  </ol>
  <p>The script is written by Claude, which won a blind listening test against a local model. Everything else runs
  on a Mac at home: the voices are Phonon 13M by Gradium, also picked in blind tests, and the covers are drawn by
  ERNIE-Image-Turbo. An episode takes about 10 minutes to make.</p>
  <p class="small">Code and prompts: <a href="{p["code_url"]}">{p["code_url"].split("://", 1)[1]}</a>.
  Articles belong to their authors; episodes are made for personal listening.</p>
</section>
</main></body></html>
"""


def publish(cfg: dict, ep_dir: Path, log=print) -> str:
    p = cfg["publish"]
    repo = Path(p["repo_dir"]).expanduser()
    dest = repo / p["secret"]
    dest.mkdir(parents=True, exist_ok=True)
    doc = _extras(cfg, json.loads((ep_dir / "script.json").read_text()), ep_dir, log)
    # Each render gets its own file URL but keeps the episode's guid: Podcasts replaces the audio in place instead
    # of listing a second copy (a new guid per render showed every version as a separate episode).
    mtime = (ep_dir / "episode.mp3").stat().st_mtime
    file = f"{ep_dir.name}-{int(mtime)}.mp3"
    index = dest / "episodes.json"
    eps = json.loads(index.read_text()) if index.exists() else []
    prev = [e for e in eps if e.get("episode") == ep_dir.name]
    for old in [e for e in eps if e.get("episode", e["file"].removesuffix(".mp3")) == ep_dir.name and e["file"] != file]:
        (dest / old["file"]).unlink(missing_ok=True)   # replaced render
    eps = [e for e in eps if e.get("episode", e["file"].removesuffix(".mp3")) != ep_dir.name]
    shutil.copy(ep_dir / "episode.mp3", dest / file)
    if not (dest / "cover.png").exists():
        art.generate(art.SHOW_SCENE, dest / "cover.png")
    image = prev[0]["image"] if prev and (dest / prev[0].get("image", "-")).exists() else ep_dir.name + ".png"
    if not (dest / image).exists():
        log("  generating episode art")
        art.generate(art.episode_scene(doc), dest / image)

    notes = _notes(doc)
    eps.append({"episode": ep_dir.name, "file": file, "title": doc["title"], "author": doc["author"], "notes": notes[0], "notes_html": notes[1],
                "image": image, "bytes": (dest / file).stat().st_size, "seconds": _duration(dest / file),
                "date": mtime})
    index.write_text(json.dumps(eps, indent=2, ensure_ascii=False))
    (dest / "feed.xml").write_text(feed_xml(cfg, eps))
    (dest / "index.html").write_text(page_html(cfg, eps))

    git = lambda *a: subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True, text=True)
    git("add", "-A")
    git("commit", "-m", f"Add episode: {doc['title']}")
    git("push")
    url = f'{p["base_url"].rstrip("/")}/{p["secret"]}/feed.xml'
    log(f"published -> {url}")
    return url


def remove(cfg: dict, episode: str, log=print) -> None:
    """Delete an episode (by folder name, e.g. 2026-12-19-phonon-voices) from the feed and the show page."""
    p = cfg["publish"]
    repo = Path(p["repo_dir"]).expanduser()
    dest = repo / p["secret"]
    eps = json.loads((dest / "episodes.json").read_text())
    gone = [e for e in eps if e.get("episode") == episode]
    if not gone:
        raise SystemExit(f"no episode {episode!r}; have: {[e.get('episode') for e in eps]}")
    eps = [e for e in eps if e not in gone]
    for e in gone:
        (dest / e["file"]).unlink(missing_ok=True)
        if e.get("image") and e["image"] != "cover.png" and all(x.get("image") != e["image"] for x in eps):
            (dest / e["image"]).unlink(missing_ok=True)
    (dest / "episodes.json").write_text(json.dumps(eps, indent=2, ensure_ascii=False))
    (dest / "feed.xml").write_text(feed_xml(cfg, eps))
    (dest / "index.html").write_text(page_html(cfg, eps))
    git = lambda *a: subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True, text=True)
    git("add", "-A")
    git("commit", "-m", f"Remove episode: {gone[0]['title']}")
    git("push")
    log(f"removed {gone[0]['title']!r}; {len(eps)} episodes left")

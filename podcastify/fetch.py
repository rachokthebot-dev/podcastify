"""URL -> (title, author, markdown with '## ' section headings)."""
import json
import re
import urllib.error
import urllib.request

import trafilatura

UA = {"User-Agent": "Mozilla/5.0 podcastify"}


class Blocked(RuntimeError):
    """The site refused automated access. Don't work around it: ask the user for the text (--file)."""


def _get(url: str) -> bytes:
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        if e.code in (401, 403, 429) or 300 <= e.code < 400:
            raise Blocked(f"{url} refused automated access (HTTP {e.code}). Save the article (text, Markdown or "
                          f"HTML) and run with --file PATH --source-url {url}") from e
        raise


MD_LINK = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")
BARE_URL = re.compile(r"<?\b(?:https?://|www\.)\S+?>?(?=[)\].,;:!?]*(?:\s|$))")


def speakable(md: str) -> str:
    """Article text for the script: [text](url) -> text, bare URLs removed (they live in the show notes)."""
    md = MD_LINK.sub(r"\1", md)
    md = BARE_URL.sub("", md)
    md = re.sub(r"\(\s*\)|\[\s*\]", "", md)              # brackets that only held a URL
    md = re.sub(r"[ \t]+([.,;:!?])", r"\1", md)          # no space before punctuation
    return re.sub(r"[ \t]{2,}", " ", md)


def _dedupe(found: list[dict]) -> list[dict]:
    seen, out = set(), []
    for f in found:
        key = f["url"].split("#")[0].rstrip("/")
        if key not in seen and f["text"]:
            seen.add(key)
            out.append(f)
    return out


def _article_links(a: dict) -> list[dict]:
    """Links inside an X article (Draft.js blocks + entity map)."""
    ents = {int(e["key"]): e["value"] for e in a.get("content", {}).get("entityMap", [])}
    found = []
    for b in a.get("content", {}).get("blocks", []):
        for r in b.get("entityRanges", []):
            e = ents.get(int(r["key"]), {})
            if e.get("type") == "LINK":
                found.append({"text": b["text"][r["offset"]:r["offset"] + r["length"]].strip(), "url": e["data"]["url"]})
    return _dedupe(found)


def _html_links(html: str) -> list[dict]:
    md = trafilatura.extract(html, output_format="markdown", include_links=True) or ""
    return _dedupe([{"text": t.strip(), "url": u} for t, u in MD_LINK.findall(md)])


def _clean_author(author: str) -> str:
    return "" if author.strip().lower() in {"author", "admin", "by", "staff"} else author   # page labels, not names


def _x(url: str):
    m = re.search(r"(?:x|twitter)\.com/([^/]+)/status/(\d+)", url)
    t = json.loads(_get(f"https://api.fxtwitter.com/{m[1]}/status/{m[2]}"))["tweet"]
    a = t.get("article")
    author = t["author"]["name"]
    if not a:   # plain tweet / thread head
        return t["text"][:80], author, speakable(t["text"]), []
    out = []
    for b in a["content"]["blocks"]:
        text, kind = b["text"].strip(), b["type"]
        if kind == "atomic" or not text:
            continue
        if kind.startswith("header"):
            out.append("## " + text)
        elif "list-item" in kind:
            out.append("- " + text)
        else:
            out.append(text)
    return a["title"].strip(), author, speakable("\n\n".join(out)), _article_links(a)


def _from_html(html: str, fallback_title: str = ""):
    meta = trafilatura.extract_metadata(html)
    md = trafilatura.extract(html, output_format="markdown", include_comments=False) or ""
    md = re.sub(r"^#{1,6} ", "## ", md, flags=re.M)
    author = _clean_author(meta.author if meta and meta.author else "")
    return (meta.title if meta and meta.title else fallback_title), author, speakable(md), _html_links(html)


def fetch(url: str):
    """URL -> (title, author, markdown, links). Links come from the same download (no second fetch)."""
    if re.search(r"(?:x|twitter)\.com/[^/]+/status/", url):
        return _x(url)
    return _from_html(_get(url).decode("utf-8", "replace"), url)


def from_file(path: str):
    """A saved article (.html/.htm, or text/Markdown) -> (title, author, markdown, links)."""
    raw = open(path, encoding="utf-8", errors="replace").read()
    if path.lower().endswith((".html", ".htm")):
        return _from_html(raw)
    first = next((l for l in raw.splitlines() if l.strip()), "")
    title = first.strip("# ").strip()[:120]
    if first.lstrip().startswith("#"):          # the file's own title line isn't a section
        raw = raw.replace(first, "", 1)
    found = _dedupe([{"text": t.strip(), "url": u} for t, u in MD_LINK.findall(raw)])
    found += _dedupe([{"text": u, "url": u} for u in re.findall(r"https?://[^\s)>\]]+", MD_LINK.sub("", raw))])
    return title, "", re.sub(r"^#{1,6} ", "## ", speakable(raw), flags=re.M).strip(), _dedupe(found)


def sections(md: str):
    """Split markdown on '## ' headings -> [{'title', 'text'}]. Text before the first heading is 'Introduction'."""
    out, title, buf = [], "Introduction", []
    for line in md.splitlines():
        if line.startswith("## "):
            if "".join(buf).strip():
                out.append({"title": title, "text": "\n".join(buf).strip()})
            title, buf = line[3:].strip(), []
        else:
            buf.append(line)
    if "".join(buf).strip():
        out.append({"title": title, "text": "\n".join(buf).strip()})
    if len(out) < 3:   # no usable headings: chunk paragraphs (~300 words) so the plan can still form chapters
        out = []
        for para in [p for p in md.split("\n\n") if p.strip() and not p.startswith("## ")]:
            if out and len(out[-1]["text"].split()) < 300:
                out[-1]["text"] += "\n\n" + para.strip()
            else:
                out.append({"title": "", "text": para.strip()})
    return out


def links(url: str) -> list[dict]:
    """Fallback for episodes made before links were saved at fetch time. Never raises."""
    try:
        return fetch(url)[3]
    except Exception:   # optional show-notes extras: a blocked, missing or flaky page never stops publishing
        return []

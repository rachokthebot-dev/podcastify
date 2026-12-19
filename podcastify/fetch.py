"""URL -> (title, author, markdown with '## ' section headings)."""
import json
import re
import urllib.request

import trafilatura

UA = {"User-Agent": "Mozilla/5.0 podcastify"}


def _get(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read()


def _x(url: str):
    m = re.search(r"(?:x|twitter)\.com/([^/]+)/status/(\d+)", url)
    t = json.loads(_get(f"https://api.fxtwitter.com/{m[1]}/status/{m[2]}"))["tweet"]
    a = t.get("article")
    author = t["author"]["name"]
    if not a:   # plain tweet / thread head
        return t["text"][:80], author, t["text"]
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
    return a["title"].strip(), author, "\n\n".join(out)


def fetch(url: str):
    if re.search(r"(?:x|twitter)\.com/[^/]+/status/", url):
        return _x(url)
    html = _get(url).decode("utf-8", "replace")
    meta = trafilatura.extract_metadata(html)
    md = trafilatura.extract(html, output_format="markdown", include_comments=False) or ""
    md = re.sub(r"^#{1,6} ", "## ", md, flags=re.M)
    author = meta.author if meta and meta.author else ""
    if author.strip().lower() in {"author", "admin", "by", "staff"}:   # a page label, not a name
        author = ""
    return (meta.title if meta else url), author, md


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
    """Hyperlinks inside the article body: [{'text', 'url'}], in order, deduplicated by URL."""
    found = []
    m = re.search(r"(?:x|twitter)\.com/([^/]+)/status/(\d+)", url)
    if m:
        a = json.loads(_get(f"https://api.fxtwitter.com/{m[1]}/status/{m[2]}"))["tweet"].get("article") or {}
        ents = {int(e["key"]): e["value"] for e in a.get("content", {}).get("entityMap", [])}
        for b in a.get("content", {}).get("blocks", []):
            for r in b.get("entityRanges", []):
                e = ents.get(int(r["key"]), {})
                if e.get("type") == "LINK":
                    found.append({"text": b["text"][r["offset"]:r["offset"] + r["length"]].strip(), "url": e["data"]["url"]})
    else:
        md = trafilatura.extract(_get(url).decode("utf-8", "replace"), output_format="markdown", include_links=True) or ""
        found = [{"text": t.strip(), "url": u} for t, u in re.findall(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", md)]
    seen, out = set(), []
    for f in found:
        key = f["url"].split("#")[0].rstrip("/")
        if key not in seen and f["text"]:
            seen.add(key)
            out.append(f)
    return out

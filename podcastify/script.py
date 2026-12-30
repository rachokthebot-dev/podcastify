"""Article sections -> two-voice conversation script using the local Qwen4 model.

Format (modelled on interview explainer shows): a friendly, curious host talks with a guest who has read
the article closely. The guest carries the content and stays close to the author's wording; the host asks
the listener's questions, reacts, and closes each chapter with a short recap built around a memory hook.
A final recap replays every chapter's big idea.

Fidelity: each chapter's dialogue is checked for the source's specifics (numbers, names, acronyms). If too
many are missing, the model gets one retry with the missing list.
"""
import json
import re
import time
import urllib.request
from pathlib import Path

PROMPTS = Path(__file__).resolve().parent.parent / "prompts"


def prompt(name: str, **vals) -> str:
    """Fill prompts/<name>.md; placeholders are {key} (other braces are left alone)."""
    text = (PROMPTS / f"{name}.md").read_text()
    for k, v in vals.items():
        text = text.replace("{" + k + "}", str(v))
    return text


def ask(cfg: dict, text: str, schema: dict, retries: int = 3) -> dict:
    body = json.dumps({
        "model": cfg["llm"]["model"], "temperature": 0.7, "max_tokens": 16000, "reasoning_effort": "low",
        "messages": [{"role": "user", "content": text}],
        "response_format": {"type": "json_schema", "json_schema": {"name": "output", "schema": schema}},
    }).encode()
    last = ""
    for attempt in range(retries):
        req = urllib.request.Request(cfg["llm"]["url"], data=body, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=3600) as r:
                choice = json.load(r)["choices"][0]
            if choice.get("finish_reason") != "length":
                return json.loads(choice["message"]["content"])
            last = "hit max_tokens"
        except Exception as e:  # server cold-starting, transient error, malformed JSON
            last = repr(e)[:300]
        time.sleep(20 * (attempt + 1))
    raise RuntimeError(f"LLM failed: {last}")


def specifics(text: str) -> set[str]:
    """Checkable details: numbers, acronyms (RSI, SOTA) and names: capitalized words used mid-sentence.
    URLs are removed first: IDs and dates inside link addresses are not details anyone should hear."""
    from .fetch import speakable
    text = speakable(text)
    out = set(re.findall(r"\d[\d,.]*\d|\d", text))
    for m in re.finditer(r"\b[A-Z][A-Za-z0-9]*(?:[-–][A-Za-z0-9]+)*\b", text):
        w, before = m.group(), text[:m.start()].rstrip(" (\"'“")
        acronym = len(w) >= 2 and w.isupper()
        sentence_start = not before or before[-1] in ".!?:\n-—"
        if w != "I" and (acronym or not sentence_start):
            out.add(w)
    return out


UNITS = {"GW": "gigawatt", "MW": "megawatt", "TB": "terabyte", "GB": "gigabyte", "AI": "a.i.", "AIs": "a.i."}


def _said(token: str, low: str) -> bool:
    """Was this specific mentioned? Accepts digits or the number in words ("40" ~ "forty"), and units spelled out."""
    if token.lower() in low:
        return True
    if token in UNITS and UNITS[token] in low:
        return True
    plain = token.replace(",", "")
    if re.fullmatch(r"\d+(\.\d+)?", plain):
        try:
            from num2words import num2words
            words = num2words(float(plain) if "." in plain else int(plain)).replace("-", " ").replace(",", "")
            norm = low.replace("-", " ")
            if words in norm or (plain == "100" and "hundred" in norm):
                return True
            if len(plain) == 4 and plain.startswith(("19", "20")):   # years: "twenty twenty seven"
                y = num2words(int(plain), to="year").replace("-", " ")
                return y in norm
        except Exception:
            pass
    return False


def missing(source: str, spoken: str) -> list[str]:
    low = spoken.lower()
    return sorted(s for s in specifics(source) if not _said(s, low))


LINES = {"type": "array", "items": {"type": "object", "properties": {
    "speaker": {"type": "string", "enum": ["host", "guest"]},
    "kind": {"type": "string", "enum": ["talk", "reaction", "takeaway"]}, "text": {"type": "string"}},
    "required": ["speaker", "kind", "text"]}}

PLAN_SCHEMA = {
    "type": "object",
    "properties": {
        "chapters": {"type": "array", "items": {"type": "object", "properties": {
            "title": {"type": "string"}, "first_section": {"type": "integer"}, "last_section": {"type": "integer"},
            "big_idea": {"type": "string"}, "memory_hook": {"type": "string"}},
            "required": ["title", "first_section", "last_section", "big_idea", "memory_hook"]}},
        "hook": {"type": "string"}, "art_scene": {"type": "string"}, "episode_title": {"type": "string"},
    },
    "required": ["chapters", "hook", "art_scene", "episode_title"],
}


def _valid_plan(plan: dict, n: int) -> bool:
    nxt = 0
    for c in plan["chapters"]:
        if c["first_section"] != nxt or c["last_section"] < c["first_section"]:
            return False
        nxt = c["last_section"] + 1
    return nxt == n and bool(plan["chapters"])


def foreign_share(lines: list[dict]) -> float:
    """Share of letters outside the Latin script (the voices are English-only)."""
    text = " ".join(l["text"] for l in lines)
    import unicodedata
    letters = [c for c in text if c.isalpha()]
    return sum(not unicodedata.name(c, "").startswith("LATIN") for c in letters) / max(1, len(letters))


def english(cfg: dict, text: str, schema: dict, log, what: str) -> list[dict]:
    """ask() for a lines-list; one retry if it isn't in English."""
    lines = ask(cfg, text, schema)["lines"]
    if foreign_share(lines) > 0.05:
        log(f"  {what}: not in English, retrying")
        again = ask(cfg, text + "\n\nIMPORTANT: write every line in English.", schema, retries=1)["lines"]
        if foreign_share(again) < foreign_share(lines):
            lines = again
    return lines


def _words(lines: list[dict]) -> int:
    return sum(len(l["text"].split()) for l in lines)


def build(cfg: dict, title: str, author: str, secs: list[dict], log=print) -> dict:
    sc, show = cfg["script"], cfg["show"]
    names = dict(host=show["host_name"], guest=show["guest_name"], title=title, author=author)
    budget = int(sc["target_minutes"] * sc["words_per_minute"])
    body_budget = budget - 350          # reserve for the opening and the final recap

    # 1. Chapters + big ideas + memory hooks.
    numbered = "\n\n".join(f"[Section {i}] {s['title']}\n{s['text']}".replace("] \n", "]\n") for i, s in enumerate(secs))
    for _ in range(3):
        plan = ask(cfg, prompt("plan", max_parts=sc["max_parts"], numbered=numbered, **names), PLAN_SCHEMA)
        if _valid_plan(plan, len(secs)):
            break
        log("  plan invalid (chapters must cover sections contiguously), retrying")
    else:
        raise RuntimeError("could not get a valid chapter plan")
    chs = plan["chapters"]
    log(f"  plan: {len(chs)} chapters: " + " | ".join(c["title"] for c in chs))

    # 2. Opening.
    plan["opening"] = english(cfg, prompt("opening", hook=plan["hook"], chapters="\n".join(
        f"- {c['title']}: {c['big_idea']}" for c in chs), **names),
        {"type": "object", "properties": {"lines": LINES}, "required": ["lines"]}, log, "opening")

    # 3. One conversation per chapter, budgeted by the chapter's share of the article.
    total_src = sum(len(s["text"].split()) for s in secs)
    for n, c in enumerate(chs):
        src = "\n\n".join((f"## {secs[i]['title']}\n" if secs[i]["title"] not in ("Introduction", "") else "") + secs[i]["text"] for i in range(c["first_section"], c["last_section"] + 1))
        words = max(150, round(body_budget * len(src.split()) / total_src))
        prev = chs[n - 1] if n else None
        args = dict(n=n + 1, total=len(chs), chapter=c["title"], big_idea=c["big_idea"], hook=c["memory_hook"],
                    words=words, source=src, is_last="yes" if n == len(chs) - 1 else "no",
                    previous=f'"{prev["title"]}" (big idea: {prev["big_idea"]})' if prev else "none, this is the first chapter",
                    **names)
        t0 = time.time()
        lines = ask(cfg, prompt("chapter", extra="", **args),
                    {"type": "object", "properties": {"lines": LINES}, "required": ["lines"]})["lines"]
        miss = missing(src, " ".join(l["text"] for l in lines))
        want = specifics(src)
        if want and len(miss) / len(want) > 1 - sc["coverage_min"]:
            log(f"  chapter {n + 1}: missing {len(miss)}/{len(want)} specifics, retrying: {miss}")
            extra = ("IMPORTANT: a previous draft left out these details from the article. Work every one of them in "
                     "naturally: " + ", ".join(miss))
            try:
                lines2 = ask(cfg, prompt("chapter", extra=extra, **args),
                             {"type": "object", "properties": {"lines": LINES}, "required": ["lines"]}, retries=1)["lines"]
                miss2 = missing(src, " ".join(l["text"] for l in lines2))
                if len(miss2) < len(miss):
                    lines, miss = lines2, miss2
            except RuntimeError as e:   # an optional improvement; keep the first draft
                log(f"  chapter {n + 1}: coverage retry failed ({e}), keeping first draft")
        if _words(lines) > 1.2 * words:   # models overshoot length budgets; tighten without losing specifics
            before = _words(lines)
            dialogue = "\n".join(f'{l["speaker"].upper()}: {l["text"]}' for l in lines)
            try:
                short = ask(cfg, prompt("tighten", words=words, current=before, chapter=c["title"], dialogue=dialogue,
                                        **names), {"type": "object", "properties": {"lines": LINES}, "required": ["lines"]},
                            retries=1)["lines"]
            except RuntimeError as e:
                log(f"  chapter {n + 1}: tighten failed ({e}), keeping long version")
                short = None
            miss_s = missing(src, " ".join(l["text"] for l in short)) if short else None
            if short is None:
                pass
            elif len(miss_s) <= len(miss) + max(1, len(want) // 10):
                lines, miss = short, miss_s
                log(f"  chapter {n + 1}: tightened {before} -> {_words(lines)} words")
            else:
                log(f"  chapter {n + 1}: tighten dropped specifics {sorted(set(miss_s) - set(miss))}, kept long version")
        if foreign_share(lines) > 0.05:   # slipped into the article's language: the English voices can't read it
            log(f"  chapter {n + 1}: not in English ({foreign_share(lines):.0%} non-Latin letters), retrying")
            try:
                again = ask(cfg, prompt("chapter", extra="IMPORTANT: the previous draft was not in English. Write every "
                                        "line in English, translating the article faithfully.", **args),
                            {"type": "object", "properties": {"lines": LINES}, "required": ["lines"]}, retries=1)["lines"]
                if foreign_share(again) < foreign_share(lines):
                    lines, miss = again, missing(src, " ".join(l["text"] for l in again))
            except RuntimeError as e:
                log(f"  chapter {n + 1}: English retry failed ({e})")
        c["lines"], c["missing"] = lines, miss
        c["coverage"] = round(1 - len(miss) / max(1, len(want)), 3)
        log(f"  chapter {n + 1} {c['title']!r}: {_words(lines)}/{words} words, coverage {c['coverage']:.2f}"
            f"{' missing ' + str(miss) if miss else ''} ({time.time() - t0:.0f}s)")

    # 4. Final recap.
    plan["recap"] = english(cfg, prompt("recap", chapters="\n".join(
        f"- {c['title']}: {c['big_idea']} (memory hook: {c['memory_hook']})" for c in chs), **names),
        {"type": "object", "properties": {"lines": LINES}, "required": ["lines"]}, log, "recap")
    total = _words(plan["opening"]) + sum(_words(c["lines"]) for c in chs) + _words(plan["recap"])
    log(f"  script: {total} words ≈ {total / sc['words_per_minute']:.1f} min (target {sc['target_minutes']})")
    return {"title": plan.get("episode_title") or title, "original_title": title, "author": author,
            "sections": secs, "plan": plan}


def segments(doc: dict, cfg: dict) -> list[dict]:
    """Flatten the script into ordered speech segments: {voice, text, pause, speed, chime, chapter?}.

    Pacing: short gaps after reactions, normal gaps in conversation, and takeaways read a little slower with a
    long silence after them so they sink in. A chime marks each chapter break.
    """
    v, pace, plan = cfg["voices"], cfg["pacing"], doc["plan"]
    voice = {"host": v["host"], "guest": v["guest"]}
    out = []

    def add(lines, chapter=None, chime=False):
        for i, l in enumerate(lines):
            kind = l.get("kind", "talk")
            out.append({"voice": voice[l["speaker"]], "text": l["text"], "chapter": chapter if i == 0 else None,
                        "chime": chime and i == 0,
                        "speed": v["speed"] * (pace["takeaway_speed"] if kind == "takeaway" else 1.0),
                        "pause": pace[f"{kind}_pause_s"]})
        out[-1]["pause"] = max(out[-1]["pause"], pace["chapter_pause_s"])

    add(plan["opening"], "Intro")
    for n, c in enumerate(plan["chapters"]):
        add(c["lines"], f"{n + 1}. {c['title']}", chime=True)
    add(plan["recap"], "Recap", chime=True)
    return out

"""Whole-episode script by Claude via the Claude Code CLI (`claude -p`, the user's subscription).

Won the 2026-12-31 blind naturalness test against the local model (Y vs Z). One call writes the plan, opening,
chapters and recap, so the conversation has one arc. The same checks as the local path then run (chapter structure,
coverage of the article's specifics, English, stock phrases, length); if any fail, one repair call gets the issues.
Tools, MCP servers and user settings/hooks are switched off for the call.
"""
import json
import re
import subprocess
import time

from . import script

LINE = {"type": "object", "properties": {
    "speaker": {"type": "string", "enum": ["host", "guest"]},
    "kind": {"type": "string", "enum": ["talk", "reaction", "takeaway"]},
    "text": {"type": "string"}}, "required": ["speaker", "kind", "text"]}
SCHEMA = {
    "type": "object",
    "properties": {
        "episode_title": {"type": "string"}, "hook": {"type": "string"}, "art_scene": {"type": "string"},
        "opening": {"type": "array", "items": LINE},
        "chapters": {"type": "array", "items": {"type": "object", "properties": {
            "title": {"type": "string"}, "first_section": {"type": "integer"}, "last_section": {"type": "integer"},
            "big_idea": {"type": "string"}, "memory_hook": {"type": "string"},
            "lines": {"type": "array", "items": LINE}},
            "required": ["title", "first_section", "last_section", "big_idea", "memory_hook", "lines"]}},
        "recap": {"type": "array", "items": LINE},
    },
    "required": ["episode_title", "hook", "art_scene", "opening", "chapters", "recap"],
}
STOCK = re.compile(r"that's the one to remember|wait, really|\bhuh\b|that's wild|so it's like|okay, so|\bexactly\b|"
                   r"great question|switch gears|buckle up|here's the thing", re.I)


def claude(cfg: dict, prompt: str, schema: dict, timeout: int = 1800) -> dict:
    cmd = ["claude", "-p", "--model", cfg["llm"].get("script_model", "opus"), "--tools", "", "--strict-mcp-config",
           "--setting-sources", "", "--no-session-persistence", "--output-format", "json",
           "--json-schema", json.dumps(schema)]
    last = ""
    for attempt in range(2):
        r = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=timeout)
        try:
            out = json.loads(r.stdout)
            if not out.get("is_error") and out.get("structured_output"):
                return out["structured_output"]
            last = str(out.get("result"))[:300]
        except json.JSONDecodeError:
            last = (r.stderr or r.stdout)[:300]
        time.sleep(10 * (attempt + 1))
    raise RuntimeError(f"claude -p failed: {last}")


def _words(lines) -> int:
    return sum(len(l["text"].split()) for l in lines)


def issues(ep: dict, secs: list[dict], budget: int) -> list[str]:
    out, nxt = [], 0
    for n, c in enumerate(ep["chapters"]):
        if c["first_section"] != nxt or c["last_section"] < c["first_section"]:
            out.append(f"chapter {n + 1} must start at section {nxt} and cover sections contiguously")
        nxt = c["last_section"] + 1
    if nxt != len(secs):
        out.append(f"chapters must cover all sections 0..{len(secs) - 1}")
        return out
    for n, c in enumerate(ep["chapters"]):
        src = "\n\n".join(secs[i]["text"] for i in range(c["first_section"], c["last_section"] + 1))
        want, miss = script.specifics(src), script.missing(src, " ".join(l["text"] for l in c["lines"]))
        if want and len(miss) / len(want) > 0.15:
            out.append(f"chapter {n + 1} leaves out these article details; work them in: {', '.join(miss)}")
        if not any(l["kind"] == "takeaway" for l in c["lines"]):
            out.append(f"chapter {n + 1} has no takeaway line")
    every = ep["opening"] + [l for c in ep["chapters"] for l in c["lines"]] + ep["recap"]
    if script.foreign_share(every) > 0.05:
        out.append("some lines are not in English; write every line in English")
    stock = sorted({m.group(0).lower() for l in every for m in STOCK.finditer(l["text"])})
    if stock:
        out.append(f"remove these stock phrases: {', '.join(stock)}")
    long = [l["text"][:60] for l in every if len(l["text"].split()) > 50]
    if long:
        out.append(f"{len(long)} lines are over 45 words; split them")
    total = _words(every)
    if total > 1.25 * budget:
        out.append(f"the script is {total} words; cut it to about {budget} by removing filler, not details")
    if re.search(r"https?://|www\.", " ".join(l["text"] for l in every)):
        out.append("never read out URLs")
    return out


def build(cfg: dict, title: str, author: str, secs: list[dict], log=print) -> dict:
    sc, show = cfg["script"], cfg["show"]
    budget = int(sc["target_minutes"] * sc["words_per_minute"])
    numbered = "\n\n".join(f"[Section {i}] {s['title']}\n{s['text']}".replace("] \n", "]\n") for i, s in enumerate(secs))
    base = script.prompt("claude/episode", host=show["host_name"], guest=show["guest_name"], title=title, author=author,
                         numbered=numbered, max_parts=sc["max_parts"], words=budget)
    t0 = time.time()
    ep = claude(cfg, base.replace("{extra}", ""), SCHEMA)
    found = issues(ep, secs, budget)
    log(f"  claude draft: {_words(ep['opening'] + [l for c in ep['chapters'] for l in c['lines']] + ep['recap'])} words, "
        f"{len(ep['chapters'])} chapters, {len(found)} issues ({time.time() - t0:.0f}s)")
    if found:
        log("  issues: " + " | ".join(found)[:600])
        fix = (base.replace("{extra}", "") + "\n\n## Your previous draft\n" + json.dumps(ep, ensure_ascii=False) +
               "\n\n## Fix these issues and return the full corrected episode\n- " + "\n- ".join(found))
        again = claude(cfg, fix, SCHEMA)
        if len(issues(again, secs, budget)) <= len(found):
            ep = again
        log(f"  after repair: {len(issues(ep, secs, budget))} issues ({time.time() - t0:.0f}s)")
    for c in ep["chapters"]:
        src = "\n\n".join(secs[i]["text"] for i in range(c["first_section"], c["last_section"] + 1))
        want, miss = script.specifics(src), script.missing(src, " ".join(l["text"] for l in c["lines"]))
        c["missing"], c["coverage"] = miss, round(1 - len(miss) / max(1, len(want)), 3)
        log(f"  chapter {c['title']!r}: {_words(c['lines'])} words, coverage {c['coverage']:.2f}")
    plan = {k: ep[k] for k in ("chapters", "hook", "art_scene", "episode_title", "opening", "recap")}
    plan["writer"] = f"claude -p --model {cfg['llm'].get('script_model', 'opus')}"
    return {"title": ep["episode_title"] or title, "original_title": title, "author": author, "sections": secs,
            "plan": plan}

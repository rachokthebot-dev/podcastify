"""Blind A/B/C test of conversation naturalness on one chapter.

  A = the published version (current prompts, current audio)
  B = v2 prompts (co-host dialogue + naturalize pass) on the local model, natural audio mix
  C = a hand-written chapter (Claude) from the same source, natural audio mix

  uv run python scripts/convo_ab.py EPISODE_DIR CHAPTER_INDEX CLAUDE_JSON OUT_DIR
"""
import json
import random
import re
import sys
import tomllib
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from podcastify import script, tts  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
STOCK = re.compile(r"that's the one to remember|wait, really|\bhuh\b|that's wild|so it's like|okay, so|\bexactly\b|"
                   r"great question|switch gears|buckle up|here's the thing", re.I)
LINES = {"type": "object", "properties": {"lines": script.LINES}, "required": ["lines"]}


def stats(lines):
    host = [l for l in lines if l["speaker"] == "host"]
    alt = sum(a["speaker"] != b["speaker"] for a, b in zip(lines, lines[1:])) / max(1, len(lines) - 1)
    return (f"{len(lines)} lines, {sum(len(l['text'].split()) for l in lines)} words, alternation {alt:.0%}, "
            f"host questions {sum(l['text'].rstrip().endswith('?') for l in host) / max(1, len(host)):.0%}, "
            f"stock phrases {sum(len(STOCK.findall(l['text'])) for l in lines)}")


def main():
    ep, idx, claude_json, out = Path(sys.argv[1]), int(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
    out.mkdir(parents=True, exist_ok=True)
    cfg = tomllib.loads((ROOT / "config.toml").read_text())
    doc = json.loads((ep / "script.json").read_text())
    chs, c = doc["plan"]["chapters"], doc["plan"]["chapters"][idx]
    src = "\n\n".join(doc["sections"][i]["text"] for i in range(c["first_section"], c["last_section"] + 1))
    names = dict(host=cfg["show"]["host_name"], guest=cfg["show"]["guest_name"], title=doc["title"], author=doc["author"])
    words = len(" ".join(l["text"] for l in c["lines"]).split())
    prev = chs[idx - 1] if idx else None

    # B: v2 draft, then naturalize, then a ban/coverage check (one retry of the rewrite)
    args = dict(n=idx + 1, total=len(chs), chapter=c["title"], big_idea=c["big_idea"], hook=c["memory_hook"],
                words=words, source=src, is_last="no", extra="",
                previous=f'"{prev["title"]}" (big idea: {prev["big_idea"]})' if prev else "none", **names)
    draft = script.ask(cfg, script.prompt("v2/chapter", **args), LINES)["lines"]
    print("B draft:", stats(draft), "| missing", script.missing(src, " ".join(l["text"] for l in draft)))
    dialogue = "\n".join(f'{l["speaker"].upper()} ({l["kind"]}): {l["text"]}' for l in draft)
    b = script.ask(cfg, script.prompt("v2/naturalize", dialogue=dialogue, **names), LINES)["lines"]
    if sum(len(STOCK.findall(l["text"])) for l in b) > 1:
        b2 = script.ask(cfg, script.prompt("v2/naturalize", dialogue=dialogue, **names) +
                        "\n\nIMPORTANT: the previous rewrite still used stock phrases. Use none.", LINES)["lines"]
        if sum(len(STOCK.findall(l["text"])) for l in b2) < sum(len(STOCK.findall(l["text"])) for l in b):
            b = b2
    print("B final:", stats(b), "| missing", script.missing(src, " ".join(l["text"] for l in b)))
    a = c["lines"]
    cl = json.loads(claude_json.read_text())
    print("A:", stats(a), "\nC:", stats(cl))
    (out / "B.json").write_text(json.dumps(b, indent=2, ensure_ascii=False))

    # Audio
    v = cfg["voices"]
    speak = tts.speaker(v.get("engine", "kokoro"), v.get("model", ""))
    voice = {"host": v["host"], "guest": v["guest"]}
    pace = cfg["pacing"]

    def old_mix(lines):   # the published pipeline's stitching
        parts = []
        for l in lines:
            k = l.get("kind", "talk")
            parts += [speak(l["text"], voice[l["speaker"]], 1.0), np.zeros(int(tts.SR * pace[f"{k}_pause_s"]), np.float32)]
        return np.concatenate(parts)

    audio = {"A": old_mix(a), "B": tts.mix_natural(b, voice, speak), "C": tts.mix_natural(cl, voice, speak)}
    order = list(audio)
    random.Random(20261231).shuffle(order)
    key = {label: src_name for label, src_name in zip("XYZ", order)}
    (out / "key.json").write_text(json.dumps(key))

    narrator = tts.speaker("kokoro")
    parts = [narrator("Which one sounds most like two people actually talking? Three versions of the same part "
                      "of the conversation: X, Y and Z.", "bf_emma", 1.0)]
    for label, name in key.items():
        parts += [tts.chime(tts.SR), narrator(f"Version {label}.", "bf_emma", 1.0), np.zeros(int(tts.SR * 0.6), np.float32),
                  audio[name] / max(1e-6, np.abs(audio[name]).max()) * 0.9, np.zeros(tts.SR, np.float32)]
    sf.write(out / "episode.wav", np.concatenate(parts), tts.SR)
    print("written", out / "episode.wav", f"{sum(len(p) for p in parts) / tts.SR / 60:.1f} min")


if __name__ == "__main__":
    main()

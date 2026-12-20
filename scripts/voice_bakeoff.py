"""Blind voice comparison: render the same host/guest excerpt with several local TTS engines.

  uv run python scripts/voice_bakeoff.py --engine kokoro      # one engine per process (frees memory between)
  uv run python scripts/voice_bakeoff.py --combine            # labelled A-F episode + key.json

Cloning engines get the same two reference clips (rendered by Kokoro), so the comparison is about prosody and
naturalness rather than who picked the nicer voice.
"""
import argparse
import json
import random
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

OUT = Path.home() / "claude/data/podcasts/voice-bakeoff"
SR = 24000
PAUSE = {"talk": 0.45, "reaction": 0.25, "takeaway": 1.8}
REF_TEXT = {
    "host": "Okay, so I read this one twice, and I still have questions. Let's start at the top and take it slowly.",
    "guest": "Sure. The short version is that capability is moving much faster than most people realize, and that gap matters.",
}
ENGINES = ["kokoro", "kokoro_alt", "vibevoice", "chatterbox", "higgs", "qwen3", "phonon"]


def lines():
    return json.loads((OUT / "excerpt.json").read_text())


def to_sr(audio: np.ndarray, sr: int) -> np.ndarray:
    if sr == SR:
        return audio.astype(np.float32)
    with tempfile.TemporaryDirectory() as d:
        a, b = Path(d) / "a.wav", Path(d) / "b.wav"
        sf.write(a, audio, sr)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(a), "-ar", str(SR), "-ac", "1", str(b)], check=True)
        return sf.read(b, dtype="float32")[0]


def join(clips: list[tuple[np.ndarray, str]]) -> np.ndarray:
    out = []
    for audio, kind in clips:
        audio = audio / max(1e-6, np.abs(audio).max()) * 0.8      # level-match engines
        out += [audio, np.zeros(int(SR * PAUSE[kind]), dtype=np.float32)]
    return np.concatenate(out)


def per_line(gen) -> np.ndarray:
    """gen(line) -> (audio, sr); pauses added uniformly."""
    clips = []
    for l in lines():
        audio, sr = gen(l)
        clips.append((to_sr(np.asarray(audio, dtype=np.float32), sr), l["kind"]))
    return join(clips)


def collect(results) -> tuple[np.ndarray, int]:
    results = list(results)
    return np.concatenate([np.asarray(r.audio, dtype=np.float32) for r in results]), results[0].sample_rate


def refs():
    """Reference clips for cloning engines (Kokoro am_michael / af_heart)."""
    from mlx_audio.tts.utils import load_model
    m = load_model("prince-canuma/Kokoro-82M")
    paths = {}
    for who, voice in (("host", "am_michael"), ("guest", "af_heart")):
        p = OUT / f"ref_{who}.wav"
        if not p.exists():
            audio, sr = collect(m.generate(REF_TEXT[who], voice=voice, lang_code="a"))
            sf.write(p, audio, sr)
        paths[who] = str(p)
    return paths


def run(engine: str) -> np.ndarray:
    from mlx_audio.tts.utils import load_model
    if engine in ("kokoro", "kokoro_alt"):
        m = load_model("prince-canuma/Kokoro-82M")
        voice = {"host": "am_michael" if engine == "kokoro" else "am_puck", "guest": "af_heart"}
        return per_line(lambda l: collect(m.generate(l["text"], voice=voice[l["speaker"]], lang_code="a",
                                                     speed=0.9 if l["kind"] == "takeaway" else 1.0)))
    if engine == "chatterbox":
        r = refs()
        m = load_model("mlx-community/chatterbox-turbo-8bit")
        return per_line(lambda l: collect(m.generate(l["text"], ref_audio=r[l["speaker"]])))
    if engine == "higgs":
        r = refs()
        m = load_model("Reza2kn/Higgs-Audio-v3-TTS-4bit-MLX")  # community MLX conversion: bosonai weights need torch
        return per_line(lambda l: collect(m.generate(l["text"], ref_audio=r[l["speaker"]], ref_text=REF_TEXT[l["speaker"]],
                                                     temperature=0.8, max_new_tokens=2048, seed=7)))
    if engine == "qwen3":
        m = load_model("mlx-community/Qwen3-TTS-12Hz-1.7B-CustomVoice-8bit")
        voice = {"host": "Ryan", "guest": "Serena"}
        return per_line(lambda l: collect(m.generate(l["text"], voice=voice[l["speaker"]], lang_code="english")))
    if engine == "vibevoice":
        r = refs()
        m = load_model("vibevoice/VibeVoice-1.5B")
        script = "\n".join(f"Speaker {1 if l['speaker'] == 'host' else 2}: {l['text']}" for l in lines())
        audio, sr = collect(m.generate(script, ref_audio=[r["host"], r["guest"]], cfg_scale=1.3))
        audio = to_sr(audio, sr)
        return audio / np.abs(audio).max() * 0.8                    # one pass: the model makes its own pauses
    if engine.startswith("phonon"):
        # phonon[13]:Host:Guest. "phonon" = 31M (public); "phonon13" = 13M (gated, access granted 2026-12-20)
        name, host, guest = (engine.split(":") + ["Miles", "Harper"])[:3] if ":" in engine else (engine, "Miles", "Harper")
        voice = {"host": host, "guest": guest}
        model = ["--model", "hf://gradium/phonon-13m-en"] if name == "phonon13" else []

        def gen(l):
            with tempfile.TemporaryDirectory() as d:
                wav = Path(d) / "o.wav"
                subprocess.run(["uvx", "ptts", "--lang", "en", *model,
                                "--voice", voice[l["speaker"]], l["text"], "-o", str(wav)], check=True, capture_output=True)
                a, sr = sf.read(wav, dtype="float32")
                return (a if a.ndim == 1 else a.mean(1)), sr
        return per_line(gen)
    raise SystemExit(f"unknown engine {engine}")


def combine(only=None, name="episode"):
    from mlx_audio.tts.utils import load_model
    done = [e for e in (only or ENGINES) if (OUT / f"{e}.wav").exists()]
    rng = random.Random(20261219)
    order = done[:]
    rng.shuffle(order)
    labels = "ABCDEFG"
    key = {labels[i]: e for i, e in enumerate(order)}
    (OUT / f"key-{name}.json").write_text(json.dumps(key, indent=2))       # don't open before listening :)
    announcer = load_model("prince-canuma/Kokoro-82M")
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from podcastify.tts import chime
    parts, chapters, t = [], [], 0.0

    def push(a):
        nonlocal t
        parts.append(a)
        t += len(a) / SR

    intro, _ = collect(announcer.generate(
        f"Voice comparison. You'll hear the same one-minute conversation {len(order)} times, read by different "
        f"voice engines, labelled A to {labels[len(order) - 1]}. Pick the one that sounds most like two real people talking.",
        voice="bf_emma", lang_code="b"))
    chapters.append((0.0, "How this works"))
    push(intro)
    for i, e in enumerate(order):
        push(chime(SR))
        chapters.append((t, f"Option {labels[i]}"))
        label, _ = collect(announcer.generate(f"Option {labels[i]}.", voice="bf_emma", lang_code="b"))
        push(label)
        push(np.zeros(int(SR * 0.6), dtype=np.float32))
        push(sf.read(OUT / f"{e}.wav", dtype="float32")[0])
        push(np.zeros(int(SR * 1.0), dtype=np.float32))
    ep = OUT / name
    ep.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        wav, meta = Path(d) / "a.wav", Path(d) / "m.txt"
        sf.write(wav, np.concatenate(parts), SR)
        ends = [c[0] for c in chapters[1:]] + [t]
        lines_ = [";FFMETADATA1", "title=Voice comparison"]
        for (s, name), end in zip(chapters, ends):
            lines_ += ["[CHAPTER]", "TIMEBASE=1/1000", f"START={int(s * 1000)}", f"END={int(end * 1000)}", f"title={name}"]
        meta.write_text("\n".join(lines_) + "\n")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-i", str(meta), "-map_metadata", "1",
                        "-map_chapters", "1", "-ac", "1", "-codec:a", "libmp3lame", "-b:a", "128k", str(ep / "episode.mp3")],
                       check=True)
    print(f"{ep / 'episode.mp3'}: {t / 60:.1f} min, options: {''.join(labels[:len(order)])}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", help=f"one of {ENGINES}, or phonon:Host:Guest")
    ap.add_argument("--combine", action="store_true")
    ap.add_argument("--only", nargs="+", help="engines to include in --combine (default: all rendered)")
    ap.add_argument("--name", default="episode", help="output folder name under the bake-off dir for --combine")
    a = ap.parse_args()
    if a.combine:
        combine(a.only, a.name)
    else:
        audio = run(a.engine)
        sf.write(OUT / f"{a.engine}.wav", audio, SR)
        print(f"{a.engine}: {len(audio) / SR:.1f} s")

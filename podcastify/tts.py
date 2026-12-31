"""Speech segments -> MP3 with ID3 chapter markers (Kokoro on MLX + ffmpeg)."""
import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

MODEL = "prince-canuma/Kokoro-82M"


def chime(sr: int) -> np.ndarray:
    """Soft two-note bell (E5 then A5) marking a chapter break, with a little silence either side."""
    def note(freq, dur):
        t = np.arange(int(sr * dur)) / sr
        tone = np.sin(2 * np.pi * freq * t) + 0.3 * np.sin(2 * np.pi * 2 * freq * t)
        return (tone * np.exp(-4 * t) * np.minimum(1, t * 200)).astype(np.float32)
    a, b = note(659.25, 0.9), note(880.0, 1.4)
    bell = np.zeros(int(sr * 0.25) + len(b), dtype=np.float32)
    bell[:len(a)] += a
    bell[int(sr * 0.25):] += b
    pad = np.zeros(int(sr * 0.4), dtype=np.float32)
    return np.concatenate([pad, 0.12 * bell / np.abs(bell).max(), pad]).astype(np.float32)


SR = 24000


def _resample(audio: np.ndarray, sr: int) -> np.ndarray:
    if sr == SR:
        return audio.astype(np.float32)
    with tempfile.TemporaryDirectory() as d:
        a, b = Path(d) / "a.wav", Path(d) / "b.wav"
        sf.write(a, audio, sr)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(a), "-ar", str(SR), "-ac", "1", str(b)], check=True)
        return sf.read(b, dtype="float32")[0]


def speaker(engine: str, model: str = ""):
    """Return speak(text, voice, speed) -> mono float32 audio at SR."""
    if engine == "kokoro":
        from mlx_audio.tts.utils import load_model
        model = load_model(MODEL)

        def speak(text, voice, speed):
            lang = "b" if voice[0] == "b" else "a"   # bf_/bm_ voices are British English
            parts = [np.asarray(r.audio) for r in model.generate(text, voice=voice, speed=speed, lang_code=lang)]
            return _resample(np.concatenate(parts), model.sample_rate)
        return speak
    if engine == "phonon":
        # Gradium Phonon via its CLI (model from config; 13M chosen 2026-12-20) (CC BY-NC 4.0, personal use). No speed control: pacing comes from pauses.
        def speak(text, voice, speed):
            with tempfile.TemporaryDirectory() as d:
                wav = Path(d) / "o.wav"
                cmd = ["uvx", "ptts", "--lang", "en", *(["--model", model] if model else []),
                       "--voice", voice, text, "-o", str(wav)]
                # Offline first: an hf:// model otherwise re-checks Hugging Face on every line (~1.6 s each).
                if subprocess.run(cmd, env=os.environ | {"HF_HUB_OFFLINE": "1"}, capture_output=True).returncode:
                    subprocess.run(cmd, check=True, capture_output=True)   # first use: download the model
                a, sr = sf.read(wav, dtype="float32")
            a = a if a.ndim == 1 else a.mean(1)
            return _resample(a / max(1e-6, np.abs(a).max()) * 0.8, sr)   # level-match lines
        return speak
    raise ValueError(f"unknown TTS engine {engine!r}")


def encode(audio: np.ndarray, chapters: list, t: float, out_mp3: Path, title: str, author: str) -> None:
    """WAV -> MP3 with ID3 title/artist and chapter markers."""
    with tempfile.TemporaryDirectory() as d:
        wav, meta = Path(d) / "a.wav", Path(d) / "meta.txt"
        sf.write(wav, audio, SR)
        esc = lambda x: "".join("\\" + ch if ch in "=;#\\" else ch for ch in x).replace("\n", " ")
        lines = [";FFMETADATA1", f"title={esc(title)}", f"artist={esc(author)}"]
        bounds = [c[0] for c in chapters[1:]] + [t]
        for (start, name), end in zip(chapters, bounds):
            lines += ["[CHAPTER]", "TIMEBASE=1/1000", f"START={int(start * 1000)}", f"END={int(end * 1000)}", f"title={esc(name)}"]
        meta.write_text("\n".join(lines) + "\n")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-i", str(meta), "-map_metadata", "1",
                        "-map_chapters", "1", "-ac", "1", "-codec:a", "libmp3lame", "-b:a", "96k", "-id3v2_version", "3",
                        str(out_mp3)], check=True)


def render_natural(doc: dict, voice: dict, out_mp3: Path, engine: str, model: str = "", log=print) -> float:
    """Whole episode with the conversation-style mix (won the 2026-12-31 test): each block (opening, chapters,
    recap) is mixed by mix_natural; a chime and ID3 chapter marker separate blocks."""
    speak = speaker(engine, model)
    plan = doc["plan"]
    blocks = [("Intro", plan["opening"])] + [(f"{n + 1}. {c['title']}", c["lines"]) for n, c in enumerate(plan["chapters"])]
    blocks.append(("Recap", plan["recap"]))
    audio, chapters, t = [], [], 0.0
    for i, (name, lines) in enumerate(blocks):
        if i:
            pad = np.zeros(int(SR * 0.6), dtype=np.float32)
            audio += [pad, chime(SR)]
            t += (len(pad) + len(chime(SR))) / SR
        chapters.append((t, name))
        a = mix_natural(lines, voice, speak, seed=i + 1)
        audio.append(a)
        t += len(a) / SR
        log(f"  tts {name[:40]}: {t / 60:.1f} min")
    encode(np.concatenate(audio), chapters, t, out_mp3, doc["title"], doc["author"])
    return t


def render(segs: list[dict], out_mp3: Path, title: str, author: str, engine: str = "kokoro", model: str = "",
           log=print) -> float:
    speak = speaker(engine, model)
    sr = SR
    audio, chapters, t = [], [], 0.0
    for i, s in enumerate(segs):
        if s.get("chime"):
            bell = chime(sr)
            audio.append(bell)
            t += len(bell) / sr
        if s.get("chapter"):
            chapters.append((t, s["chapter"]))
        clip = np.concatenate([speak(s["text"], s["voice"], s["speed"]), np.zeros(int(sr * s["pause"]), dtype=np.float32)])
        audio.append(clip)
        t += len(clip) / sr
        if i % 10 == 0:
            log(f"  tts {i + 1}/{len(segs)}  {t / 60:.1f} min")
    encode(np.concatenate(audio), chapters, t, out_mp3, title, author)
    return t


BACKCHANNELS = ["Mm-hm.", "Yeah.", "Right.", "Mm."]


def mix_natural(lines: list[dict], voice: dict, speak, seed: int = 7) -> np.ndarray:
    """Conversation-style mix (experimental): per-line loudness with slight variation instead of identical peaks,
    varied gaps, small overlaps for cut-ins and quick reactions, and a soft "mm-hm" from the listener under long
    turns. lines: [{speaker, kind, text}]; voice: {"host": id, "guest": id}."""
    rng = np.random.default_rng(seed)
    bc = {who: [speak(t, v, 1.0) for t in BACKCHANNELS] for who, v in voice.items()}

    def level(a, db):
        rms = np.sqrt(np.mean(a ** 2)) or 1e-6
        return a * (10 ** (db / 20) / rms)

    clips, t, prev = [], 0.0, None
    for i, l in enumerate(lines):
        a = level(speak(l["text"], voice[l["speaker"]], 1.0), -20 + rng.uniform(-1.5, 1.5))
        if prev is None:
            gap = 0.0
        elif prev["speaker"] == l["speaker"]:
            gap = rng.uniform(0.12, 0.3)
        elif prev["text"].rstrip().endswith("—"):
            gap = -rng.uniform(0.1, 0.2)                      # cut-in
        elif l.get("kind") == "reaction":
            gap = rng.uniform(-0.08, 0.12)                    # quick reaction, may overlap slightly
        elif prev.get("kind") == "takeaway":
            gap = rng.uniform(1.1, 1.5)                       # let it sink in
        else:
            gap = rng.uniform(0.18, 0.55)
        start = max(0.0, t + gap)
        clips.append((start, a))
        other = "guest" if l["speaker"] == "host" else "host"
        if len(l["text"].split()) > 22 and rng.random() < 0.6:   # listener backchannel under a long turn
            b = level(bc[other][rng.integers(len(bc[other]))], -29)
            clips.append((start + len(a) / SR * rng.uniform(0.4, 0.65), b))
        t, prev = start + len(a) / SR, l
    out = np.zeros(int((max(s + len(a) / SR for s, a in clips) + 0.5) * SR), dtype=np.float32)
    for s, a in clips:
        i = int(s * SR)
        out[i:i + len(a)] += a[:len(out) - i]
    return (out / max(1.0, np.abs(out).max() / 0.95)).astype(np.float32)

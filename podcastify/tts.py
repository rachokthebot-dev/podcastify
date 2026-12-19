"""Speech segments -> MP3 with ID3 chapter markers (Kokoro on MLX + ffmpeg)."""
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

MODEL = "prince-canuma/Kokoro-82M"


def render(segs: list[dict], out_mp3: Path, title: str, author: str, speed: float = 1.0, log=print) -> float:
    from mlx_audio.tts.utils import load_model
    model = load_model(MODEL)
    sr = model.sample_rate
    audio, chapters, t = [], [], 0.0
    for i, s in enumerate(segs):
        if s.get("chapter"):
            chapters.append((t, s["chapter"]))
        lang = "b" if s["voice"][0] == "b" else "a"   # bf_/bm_ voices are British English
        parts = [np.asarray(r.audio) for r in model.generate(s["text"], voice=s["voice"], speed=speed, lang_code=lang)]
        clip = np.concatenate(parts + [np.zeros(int(sr * s["pause"]), dtype=np.float32)])
        audio.append(clip)
        t += len(clip) / sr
        if i % 10 == 0:
            log(f"  tts {i + 1}/{len(segs)}  {t / 60:.1f} min")
    with tempfile.TemporaryDirectory() as d:
        wav, meta = Path(d) / "a.wav", Path(d) / "meta.txt"
        sf.write(wav, np.concatenate(audio), sr)
        esc = lambda x: "".join("\\" + ch if ch in "=;#\\" else ch for ch in x).replace("\n", " ")
        lines = [";FFMETADATA1", f"title={esc(title)}", f"artist={esc(author)}"]
        bounds = [c[0] for c in chapters[1:]] + [t]
        for (start, name), end in zip(chapters, bounds):
            lines += ["[CHAPTER]", "TIMEBASE=1/1000", f"START={int(start * 1000)}", f"END={int(end * 1000)}", f"title={esc(name)}"]
        meta.write_text("\n".join(lines) + "\n")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-i", str(meta), "-map_metadata", "1",
                        "-map_chapters", "1", "-ac", "1", "-codec:a", "libmp3lame", "-b:a", "96k", "-id3v2_version", "3",
                        str(out_mp3)], check=True)
    return t

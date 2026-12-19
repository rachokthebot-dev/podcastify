"""Cover art via the local image model (`local-image`, ERNIE-Image-Turbo)."""
import subprocess
from pathlib import Path

STYLE = ("Podcast cover art, bold editorial illustration, clean vector shapes, rich gradients, high contrast, "
         "magazine-cover composition, readable at thumbnail size.")

SHOW_SCENE = ("A web browser window with many open tabs on the left; the tabs peel off and stream like ribbons of light "
              "that merge into the over-ear headphones of a person running on a trail through green hills and forest "
              "at sunrise. Large bold title text \"OPEN TABS\" at the top.")


def generate(scene: str, out: Path, final: bool = True) -> Path:
    cmd = [str(Path.home() / "claude/bin/local-image.sh"), "gen", f"{STYLE} {scene}"]
    if not final:
        cmd.insert(2, "--draft")
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    src = Path(res.stdout.strip().splitlines()[-1])
    # Apple Podcasts wants 1400-3000 px square artwork.
    subprocess.run(["sips", "-z", "1400", "1400", str(src), "--out", str(out)], check=True, capture_output=True)
    return out


def episode_scene(doc: dict) -> str:
    plan = doc["plan"]
    scene = plan.get("art_scene") or plan["chapters"][0]["memory_hook"]
    return (f"{scene} A small browser-tab shape and headphones motif in a corner. "
            f"Bold title text \"{doc['title'].upper()}\" at the top.")

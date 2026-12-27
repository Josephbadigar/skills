"""Build the two release downloads from a fixed list of public files."""

import json
from pathlib import Path
from pprint import pformat
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "agent-skills/video-editing/particle-edit"
DIST = ROOT / "dist"
FILES = (
    "SKILL.md", "agents/openai.yaml", "requirements.txt",
    "scripts/render.py", "scripts/particles.py",
    "assets/override.json", "assets/afterimage.json", "assets/intro-example.json",
    "assets/Inter-SemiBold.ttf", "assets/Inter-License.txt",
    "references/start.md", "references/controls.md",
)


def read(name):
    return (SKILL / name).read_text(encoding="utf-8-sig").strip()


def standalone():
    presets = {style: json.loads(read(f"assets/{style}.json"))
               for style in ("override", "afterimage")}
    script = read("scripts/render.py")
    substitutions = {
        "from particles import demo, glitch, render\n": "",
        'ASSETS = Path(__file__).resolve().parent.parent / "assets"':
            "PRESETS = " + pformat(presets, width=110, sort_dicts=False, compact=True),
        'load_json(a.timeline or ASSETS / (a.style + ".json"))':
            "load_json(a.timeline) if a.timeline else PRESETS[a.style]",
        'ImageFont.truetype(str(ASSETS / "Inter-SemiBold.ttf"), size)':
            "ImageFont.load_default(size=size)",
        'import argparse': 'import argparse\nimport math',
        'def binary():': read("scripts/particles.py").split("import numpy as np\n", 1)[1].strip()
                         + "\n\n\ndef binary():",
    }
    for source, replacement in substitutions.items():
        if script.count(source) != 1:
            raise ValueError(f"Update the single-file builder for {source}")
        script = script.replace(source, replacement)
    compile(script, "render.py", "exec")
    guide = read("SKILL.md").split("## First run")[0]
    guide += """## Run from this one file

Save the entire Python block below as `render.py` in a new working folder. Keep original clips separate. Both timelines are embedded. Optional captions use Pillow's built-in font. Use a Python 3.10–3.13 virtual environment and run these commands in it. Installing the packages needs internet access. The renderer runs locally.

```sh
python -m pip install "numpy>=1.26,<3" "opencv-python-headless>=4.9,<5" "Pillow>=10.1,<14" "imageio-ffmpeg>=0.5,<1"
python render.py --demo --quality preview --duration 3 --output test.mp4
```

The demo generates a moving knot. Use the user's footage for the actual edit. If missing, ask for the clips. Never scan unrelated folders.

1. Choose one pre-cut movie or a folder of trimmed selects in filename order. Override cuts 54 shots in 16 seconds at 150 BPM. Afterimage builds more slowly over 18.7 seconds at 180 BPM. Short inputs loop. Use `--duration` for a different length in seconds.
2. With a spoken opening, trim it to 30 seconds or less. Time `--glitch 2.0` to the chosen word, leaving eight frames for the effect. Omit it if unwanted. Only add captions on request. Example `--captions words.json` content is `[[0.2, 1.2, "left", "My life"], [1.2, 2.0, "right", "in code"]]`.
3. For music, align the first particle frame to a downbeat using `--music-start` in seconds. Set `--bpm` for the track's tempo. For one clip without music, use `--keep-audio` to include its audio. Otherwise the montage is silent. The intro keeps its audio when available.
4. Preview the cut, check subject framing, loops, voice and drop. Both presets have flashes. Offer `--calm` to reduce effects. Render a fresh MP4 in landscape at 30 fps with `--quality hd` or `--quality 4k`. Return the file, its settings and any playback issues. Do not overwrite existing files.

```sh
python render.py --clips "clips" --style override --quality preview --output preview.mp4
python render.py --clips "clips" --style override --quality hd --output film.mp4
python render.py --intro "opening.mp4" --glitch 2 --clips "clips" --style afterimage --music "beat.wav" --music-start 3.2 --quality 4k --output film-4k.mp4
```

## Complete renderer

```python
"""
    return guide + script + "\n```\n"


def build():
    DIST.mkdir(exist_ok=True)
    doc = standalone().encode("utf-8")
    (ROOT / "single-file").mkdir(exist_ok=True)
    (ROOT / "single-file/particle-edit.md").write_bytes(doc)
    (DIST / "SKILL.md").write_bytes(doc)
    with ZipFile(DIST / "Particle-Edit.zip", "w") as out:
        for name in FILES:
            path = SKILL / name
            if not path.resolve().is_relative_to(SKILL.resolve()):
                raise ValueError(name)
            entry = ZipInfo("particle-edit/" + name)
            entry.external_attr = 0o100644 << 16
            data = path.read_bytes() if name.endswith(".ttf") else path.read_text(encoding="utf-8-sig").encode("utf-8")
            out.writestr(entry, data, compress_type=ZIP_DEFLATED)


if __name__ == "__main__":
    build()

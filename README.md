# Joseph’s Skills

Turn footage into a particle film with a coding assistant or a terminal. The first skill in this collection is **Particle Edit**.

[Download SKILL.md](https://github.com/Josephbadigar/skills/releases/latest/download/SKILL.md) · [Download the full ZIP](https://github.com/Josephbadigar/skills/releases/latest/download/Particle-Edit.zip) · [Read the code](single-file/particle-edit.md)

![A rotating knot beside two particle treatments of the same motion, in ice blue and gold](assets/particle-edit.gif)

*The same synthetic knot rendered three ways. The two particle panels isolate individual effects from the presets.*

## Video editing

| Skill | What it does | Files |
| --- | --- | --- |
| [Particle Edit](agent-skills/video-editing/particle-edit/SKILL.md) | Rebuilds each frame from moving points of light. Adds timed cuts, zooms and an optional glitch during a spoken opening. | [Full folder](agent-skills/video-editing/particle-edit) · [Single file](single-file/particle-edit.md) |

### Make your first edit

1. Download **SKILL.md** and put it in a new project. Create a folder called `clips` beside it and add a few short videos.
2. Open the project in a coding assistant that can run Python. Paste this prompt.

> Read SKILL.md and use the embedded renderer to turn the videos in my clips folder into a 16-second Override edit. Show me a preview, then export a 1080p landscape MP4. Keep it free of text.

For the terminal workflow, extract the **ZIP** and follow the [setup guide](agent-skills/video-editing/particle-edit/references/start.md). Both downloads include the renderer and both presets. The ZIP adds editable timelines, a caption example and [Inter](agent-skills/video-editing/particle-edit/assets/Inter-License.txt). The standalone file uses Pillow’s built-in font for captions.

### Choose a cut

| Preset | Length | Tempo | Rhythm |
| --- | ---: | ---: | --- |
| **Override** | 16 s | 150 BPM | Fast cuts and tight pushes |
| **Afterimage** | 18.7 s | 180 BPM | A slower opening followed by a burst of cuts |

Both cuts use 54 shots and contain flashes. Add `--calm` to reduce flashes and distortion. [Editing controls](agent-skills/video-editing/particle-edit/references/controls.md) cover timing, framing, audio and 4K export.

Rendering runs locally with Python 3.10–3.13 and FFmpeg. Bring your own footage and music. The montage is silent unless you supply a track or use `--keep-audio` with one clip. No clips needed to try the built-in `--demo`.

### Build the downloads

Run `python tools/build.py` from this repository to generate `dist/SKILL.md` and `dist/Particle-Edit.zip`. Edit the [source skill](agent-skills/video-editing/particle-edit) and rebuild to keep both versions in sync.

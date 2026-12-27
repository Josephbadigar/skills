# Make your first particle edit

Extract the ZIP first. Keep the entire `particle-edit` folder together.

## With an AI coding assistant

Open a project folder and add the extracted folder next to your clips. In Codex you can also put it under `.agents/skills/particle-edit` inside the project. Start a new session. If the assistant doesn't discover the skill automatically, point it to the extracted SKILL.md.

Paste this prompt and replace the filenames.

> Use $particle-edit from particle-edit/SKILL.md. Make a 16-second Override edit from my clips folder. Use my song beat.wav, with the beat at 3.2 seconds hitting the first particle frame. Preview it, then export a 1080p landscape MP4. Leave the montage free of text.

## With a terminal

Use Python 3.10–3.13. Open a terminal inside the extracted folder. Use a new environment so other projects are unaffected. These commands install NumPy, OpenCV, Pillow and an FFmpeg fallback. The installation needs internet access. Rendering runs locally.

**Windows PowerShell**

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/render.py --demo --duration 3 --quality preview --output demo.mp4
```

**macOS or Linux**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/render.py --demo --duration 3 --quality preview --output demo.mp4
```

The test makes a silent, three-second MP4. For the commands below, replace `python` with your environment's Python path from above, or activate the environment.

Put your footage in a separate folder named `clips`. For the fastest start, place a single horizontal video named `me.mp4` there. Use a moving subject against a darker background. Give each export its own filename.

```sh
python scripts/render.py --clips "clips/me.mp4" --quality hd --output "my-film.mp4"
```

For a multi-clip cut, use a directory of trimmed videos and supply your own soundtrack.

```sh
python scripts/render.py --clips "clips" --style afterimage --music "music.wav" --quality hd --output "afterimage.mp4"
```

To use the spoken-opening format, film a short line and cover the lens with your hand. Keep this video separate from the montage clips. The example captions match a 3.6-second read of “I wanted to see what my life would look like in code. So, here you go.” Change the words and times to match your recording.

```sh
python scripts/render.py --intro "opening.mp4" --glitch 2 --captions "assets/intro-example.json" --clips "clips" --music "music.wav" --music-start 3.6 --style override --quality 4k --output "my-film-4k.mp4"
```

Remove optional arguments in pairs if you have no music or want no captions. No private footage or music is bundled. The included Inter font is distributed with its license. See [Editing controls](controls.md) for adjustments.

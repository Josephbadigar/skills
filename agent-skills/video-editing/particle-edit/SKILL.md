---
name: particle-edit
description: Turn personal video clips into moving particle films with Python. Use for video-to-particle conversions, Override or Afterimage edits, a spoken opening with a timed glitch, beat cuts, and landscape 1080p or 4K MP4 delivery.
---

# Particle Edit

Make a finished video from the user's clips using the included local renderer. The particle field follows the moving source on every frame. Use the original soundtrack only when supplied or selected by the user.

## First run

Run commands with this folder as the working directory, or use absolute paths. Write outputs to a separate user project. The script accepts spaces in paths when quoted. Use Python 3.10–3.13 and a virtual environment in the working project. If needed, see [Setup and examples](references/start.md).

```sh
python -m pip install -r requirements.txt
python scripts/render.py --demo --quality preview --duration 3 --output demo.mp4
```

The demo is an optional moving 3D knot. Use it for a setup test or if the user wants a sample. Do not substitute it for a user's missing footage.

## Make the edit

1. Identify the supplied footage and desired delivery. Pick a few contrasting actions such as typing, a turn, a close-up and a walk. Trim to motion before rendering. Exclude unrelated clips. If the person already cut a reel, supply it as one clip so it plays in order. If assets are missing, ask only for the missing inputs needed to deliver.
2. Default to the **Override** 16-second cut for punchy edits. Use **Afterimage** for an 18.7-second slower build. Both use 54 timed shots, camera pushes and point effects. Short sources loop, so check the console and adjust the selects or duration. For a single clip, use its duration if the user wants the entire take. Short durations stop the preset early.
3. If given a spoken opening, preserve the line and end on a physical gesture. Time one eight-frame glitch to a selected word using `--glitch` in seconds. Add side captions only when wanted. Measure their timings from the actual speech. Copy the example JSON to the project before editing it. Keep captions clear of the face and remove them before the transition.
4. Sync the first particle frame with an actual downbeat using `--music-start`. Set `--bpm` when the track tempo is known. This is a timing grid, not automatic beat detection. Keep the voice audible. If no music was supplied, use `--keep-audio` for a single clip when appropriate, or disclose that the montage is silent.
5. Render a preview to check cuts, framing, rhythm and readability. Fix issues, then deliver the requested resolution. Use a new filename on each pass. Both presets contain fast changes and flashes. Offer `--calm` when fewer effects are wanted. Avoid promising flash safety.

```sh
python scripts/render.py --clips "hands.mp4" "face.mp4" "walk.mp4" --style override --music "track.wav" --quality hd --output "film.mp4"
```

Use [Editing controls](references/controls.md) for custom timings, anchor points, input mapping, sound and 4K. The script verifies dimensions, decoded frame count and audio length. Inspect the first frame, zoom peaks, transition and final frames visually. Listen through any voice and the drop before claiming they sound right. Return a link to the MP4 and keep the commands and custom cue files reproducible. Share only what the user asks for.

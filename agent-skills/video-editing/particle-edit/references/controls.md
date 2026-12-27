# Editing controls

Run `python scripts/render.py --help` for the full interface.

## Footage

- Use local SDR videos. The output is always 16:9, 30 fps. Standard phone MP4 and MOV files work when their codecs are supported by the active FFmpeg build.
- `--clips` takes files in the given order. Folders contribute supported videos in filename order. Use a dedicated selects folder and put renders elsewhere. Each source advances from its previous frame on every return. Short files loop and unused tails are ignored. For exact editorial control, trim first or supply one pre-cut movie.
- `--fit crop` fills the frame with a centered crop. `--fit contain` fits the entire input inside the 16:9 canvas before effect zooms. For portrait footage, check framing.
- `--focus 0.45 0.35` anchors zooms near a face just above center. Coordinates range from 0 to 1. `--black 0.28` quiets a busy background. Lower the default 0.14 if dark clothing disappears. This is based on brightness, edges and local contrast. It does not require a segmentation model.
- `--intro` accepts a spoken clip up to 30 seconds. The whole intro precedes the montage. A gentle push follows the center of the shot. `--glitch 2.0` adds one brief distortion two seconds into it. The eight-frame effect must fit before the intro ends.
- `--captions` accepts an intro-only JSON list. Each row is `[start_seconds, end_seconds, "left" or "right", "words"]`. Use a JSON newline escape to split a phrase across two lines. Keep each side free of simultaneous overlapping cues. See [example](../assets/intro-example.json).

## Timing and audio

Override runs 16 seconds at 150 BPM. Afterimage runs 18.7 seconds at 180 BPM. Their first major change occurs around eight seconds in. A different `--bpm` scales all shot times, including the preset duration. The music itself plays at its supplied speed. Half-time tracks may work at double their measured tempo.

`--duration` sets 1 to 60 seconds of montage. Shorter durations cut off the timeline and longer durations repeat it. The last seven frames fade. Default music starts with the particle cut. To align an impact, `--music-start 3.6` places second 3.6 of the music at the first particle frame, using the preceding music quietly under the intro. Short tracks end in silence. Use a pre-mixed track for custom sound design. Intro audio is kept when available.

`--keep-audio` uses one source video's audio with no added music. It loops if shorter than the montage. By default the montage is silent. If a track is used the output is stereo AAC at 48 kHz.

## Preset source

For a custom sequence, copy [override.json](../assets/override.json) or [afterimage.json](../assets/afterimage.json) into your project. Pass `--timeline my-cut.json` and keep the matching `--style` for its native tempo. Frame numbers start at zero.

Each shot is `[first_frame, slot, zoom_in, zoom_out, anchor_x, anchor_y, palette, effects]`. The next row ends the current shot. The last row ends at `frames`. Slot 0 selects the first clip, slot 1 the second, wrapping when needed. Lens scales are 1 to 6. Palette indices 0 through 7 give copper, ice, monochrome, cobalt, violet, honey, rose and jade. Combine effect names with spaces. Available effects include echo, tunnel, panels, wind, orbit, ramp, split, tear, spin, collapse, fall, etch, mirror, bend, drag and hold. Use an empty string for a straight shot. The `flashes` and `beats` arrays control exposure and punch accents. The calm option disables these and the glitch, while retaining the shot cuts.

## Delivery

`--quality preview` renders 1280 × 720. `hd` renders 1920 × 1080. `4k` renders 3840 × 2160. Each mode draws the same 480 × 270 moving particle sample grid directly at the selected output size. Higher resolutions sharpen the points without changing their count. An HD source cannot provide additional camera detail in a 4K export.

CPU encoding uses libx264. Use `--gpu` only with an NVIDIA card and an FFmpeg build supporting h264_nvenc. If GPU encoding fails, run the CPU command. FFmpeg on PATH takes priority over the bundled Python package's executable. Output filenames must be fresh.

"""Render a local, frame-accurate particle edit. Run with --help for options."""

import argparse
import collections
import json
import shutil
import subprocess as sp
import tempfile
import wave
from pathlib import Path

import cv2 as cv
import numpy as np
from particles import demo, glitch, render
from PIL import Image, ImageDraw, ImageFont

ASSETS = Path(__file__).resolve().parent.parent / "assets"
FPS = 30
RATE = 48000


def binary():
    location = shutil.which("ffmpeg")
    if location:
        return location
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe()


def options():
    p = argparse.ArgumentParser(description=__doc__)
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--clips",
        type=Path,
        nargs="+",
        help="Local videos or a directory of trimmed selects",
    )
    source.add_argument(
        "--demo", action="store_true", help="Use a generated moving knot"
    )
    p.add_argument("--output", type=Path, required=True, help="New MP4 file")
    p.add_argument("--style", choices=["override", "afterimage"], default="override")
    p.add_argument("--timeline", type=Path, help="Edited copy of a preset JSON")
    p.add_argument("--quality", choices=["preview", "hd", "4k"], default="hd")
    p.add_argument(
        "--duration", type=float, help="Seconds of montage, excluding intro, 1 to 60"
    )
    p.add_argument(
        "--bpm", type=float, help="Retime template to the selected tempo, 80 to 210"
    )
    p.add_argument(
        "--black", type=float, default=0.14, help="Background suppression 0 to 0.8"
    )
    p.add_argument(
        "--focus",
        nargs=2,
        type=float,
        metavar=("X", "Y"),
        help="Override lens anchor, normalized 0 to 1",
    )
    p.add_argument(
        "--calm",
        action="store_true",
        help="Skip exposure flashes, glitches and strong distortions",
    )
    p.add_argument("--intro", type=Path, help="Optional trim of your on-camera opening")
    p.add_argument(
        "--glitch", type=float, help="Time in seconds for one eight-frame intro glitch"
    )
    p.add_argument("--captions", type=Path, help="Intro caption cues JSON")
    sound = p.add_mutually_exclusive_group()
    sound.add_argument(
        "--music", type=Path, help="Your own local music or pre-mixed sound"
    )
    sound.add_argument(
        "--keep-audio", action="store_true", help="Use audio of a single input clip"
    )
    p.add_argument(
        "--music-start",
        type=float,
        default=0,
        help="Second of the music file to put at the first particle frame",
    )
    p.add_argument("--fit", choices=["crop", "contain"], default="crop")
    p.add_argument(
        "--gpu", action="store_true", help="Use NVIDIA h264_nvenc instead of libx264"
    )
    args = p.parse_args()
    if args.output.suffix.lower() != ".mp4" or args.output.exists():
        p.error("Choose a fresh .mp4 output path.")
    if args.duration is not None and not 1 <= args.duration <= 60:
        p.error("Duration must be 1 to 60 seconds.")
    if args.bpm is not None and not 80 <= args.bpm <= 210:
        p.error("Tempo must be 80 to 210 BPM.")
    if not 0 <= args.black <= 0.8 or (
        args.focus and not all(0 <= v <= 1 for v in args.focus)
    ):
        p.error("Check --black and --focus bounds.")
    if args.music_start < 0 or (args.music_start and not args.music):
        p.error("Use a nonnegative offset with --music.")
    if (args.glitch is not None or args.captions) and not args.intro:
        p.error("Intro options need --intro.")
    videos = []
    for path in args.clips or []:
        if path.is_dir():
            videos.extend(
                v
                for v in sorted(path.iterdir())
                if v.is_file()
                and v.suffix.lower()
                in {".mov", ".mp4", ".m4v", ".mkv", ".webm", ".avi"}
            )
        else:
            videos.append(path)
    if not videos and not args.demo:
        p.error("No clips found.")
    if args.keep_audio and len(videos) != 1:
        p.error("--keep-audio needs exactly one source.")
    for v in videos + [args.intro, args.captions, args.timeline, args.music]:
        if v and not v.is_file():
            p.error(f"Missing file: {v}")
    args.clips = videos
    return args


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def schedule(a):
    spec = load_json(a.timeline or ASSETS / (a.style + ".json"))
    bpm = 150 if a.style == "override" else 180
    scale = bpm / (a.bpm or bpm)
    cycle = round(spec["frames"] * scale)
    total = round(a.duration * FPS) if a.duration else cycle
    starts = [s[0] for s in spec["shots"]]
    if (
        not starts
        or starts[0] != 0
        or sorted(set(starts)) != starts
        or starts[-1] >= spec["frames"]
    ):
        raise ValueError(
            "Shot starts must increase from frame zero and fit the template."
        )
    shots = []
    beats = set()
    flashes = set()
    for offset in range(0, total, cycle):
        for dst, events in [(beats, spec["beats"]), (flashes, spec["flashes"])]:
            dst.update(offset + round(k * scale) for k in events)
        for start, slot, z0, z1, x, y, pal, fx in spec["shots"]:
            n = offset + round(start * scale)
            if n >= total:
                break
            if a.focus:
                x, y = a.focus
            if not (
                0 <= x <= 1
                and 0 <= y <= 1
                and 0 <= pal < 8
                and slot >= 0
                and 1 <= z0 <= 6
                and 1 <= z1 <= 6
            ):
                raise ValueError(f"Invalid lens, palette or slot at frame {start}")
            shots.append([n, slot % max(1, len(a.clips)), z0, z1, x, y, pal, fx])
            beats.add(n)
    plan = []
    attack = flash = -50
    for shot, end in zip(shots, [r[0] for r in shots[1:]] + [total]):
        for n in range(shot[0], end):
            if n in beats:
                attack = n
            if n in flashes:
                flash = n
            plan.append((shot, end, attack, flash))
    return plan


def read_input(path):
    return [
        FF,
        "-nostdin",
        "-v",
        "error",
        "-protocol_whitelist",
        "file,pipe",
        "-i",
        str(path.resolve()),
    ]


def frames(path, w, h, count, fit, gray=False):
    vf = (
        f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}"
        if fit == "crop"
        else f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:black"
    )
    cmd = read_input(path) + [
        "-map",
        "0:v:0",
        "-an",
        "-vf",
        f"fps=30,{vf},setsar=1",
        "-frames:v",
        str(count),
        "-pix_fmt",
        "gray" if gray else "bgr24",
        "-f",
        "rawvideo",
        "-",
    ]
    size = w * h * (1 if gray else 3)
    with sp.Popen(cmd, stdout=sp.PIPE) as proc:
        try:
            for _ in range(count):
                data = proc.stdout.read(size)
                if not data:
                    break
                if len(data) != size:
                    raise ValueError(f"Incomplete video frame in {path}")
                yield np.frombuffer(data, np.uint8).reshape(
                    (h, w) if gray else (h, w, 3)
                )
        finally:
            proc.stdout.close()
            if proc.poll() is None and proc.wait() != 0:
                raise ValueError(f"Could not decode {path}")
        if proc.returncode:
            raise ValueError(f"Could not decode {path}")


def audio(path, n, start=0, optional=False):
    cmd = read_input(path) + [
        "-ss",
        str(start),
        "-t",
        str(n / RATE),
        "-vn",
        "-map",
        "0:a:0",
        "-ac",
        "2",
        "-ar",
        str(RATE),
        "-f",
        "f32le",
        "-",
    ]
    r = sp.run(cmd, capture_output=True, check=False)
    if r.returncode or len(r.stdout) < 8:
        if optional and b"matches no streams" in r.stderr:
            return None
        raise ValueError(
            f"No usable audio at {start}s in {path}. "
            + r.stderr.decode(errors="replace")[-320:]
        )
    return np.frombuffer(r.stdout, "<f4").reshape(-1, 2)


def mix(a, path, intro, total):
    first = intro * 1600
    n = total * 1600
    buf = np.zeros((first + n, 2), "f")
    voice = audio(a.intro, first, optional=True) if first else None
    if voice is not None:
        buf[: min(first, len(voice))] = voice[:first]
        buf[first - 240 : first] *= np.linspace(1, 0, 240)[:, None]
    if a.music:
        pre = min(first, round(a.music_start * RATE))
        song = audio(a.music, n + pre, max(0, a.music_start - pre / RATE))
        if len(song) <= pre:
            raise ValueError("Music ends before the first montage beat.")
        length = min(len(song), n + pre)
        if length < n + pre - 1600:
            print("Music ends early. The remaining tail is silent.")
        level = np.ones((length, 1), "f")
        if pre:
            level[:pre] = 0.15
            level[max(0, pre - 960) : pre, 0] = np.linspace(0.15, 1, min(pre, 960))
        level[-min(9600, length) :, 0] *= np.linspace(1, 0, min(9600, length))
        buf[first - pre : first - pre + length] += song[:length] * level
    elif a.keep_audio:
        src = audio(a.clips[0], n)
        buf[first:] = src[np.arange(n) % len(src)]
    elif voice is None:
        return None
    else:
        print("Intro voice only. No audio selected for the montage.")
    buf *= min(1, 0.89 / max(0.001, float(abs(buf).max())))
    with wave.open(str(path), "wb") as wav:
        wav.setparams((2, 2, RATE, 0, "NONE", ""))
        wav.writeframes((buf * 32767).astype("<i2").tobytes())
    return path


def titles(path, width, limit):
    cues = []
    for begin, end, side, text in load_json(path) if path else []:
        if not (
            0 <= begin < end <= limit / FPS + 0.01
            and side in ("left", "right")
            and 0 < len(text) <= 100
            and text.strip()
        ):
            raise ValueError(f"Check caption timing and side for {text!r}.")
        size = round(0.056 * width)
        while size > 0.026 * width:
            font = ImageFont.truetype(str(ASSETS / "Inter-SemiBold.ttf"), size)
            weight = max(1, round(size * 0.018))
            params = {
                "font": font,
                "align": "center",
                "spacing": round(size * 0.06),
                "stroke_width": weight,
            }
            box = ImageDraw.Draw(Image.new("L", (1, 1))).multiline_textbbox(
                (0, 0), text, **params
            )
            if box[2] - box[0] <= width * 0.205 and box[3] - box[1] <= width * 0.155:
                break
            size -= 1
        else:
            raise ValueError("Split long captions into shorter phrases.")
        pad = round(0.016 * width)
        mask = Image.new(
            "L",
            (
                int(np.ceil(box[2] - box[0])) + 2 * pad,
                int(np.ceil(box[3] - box[1])) + 2 * pad,
            ),
        )
        ImageDraw.Draw(mask).multiline_text(
            (pad - box[0], pad - box[1]), text, fill=255, stroke_fill=255, **params
        )
        m = np.asarray(mask, dtype="f") / 255
        s = cv.GaussianBlur(m, (0, 0), 0.004 * width) * 0.68
        cx = round(width * (0.2 if side == "left" else 0.8))
        cues.append(
            (round(begin * FPS), round(end * FPS), cx, m[:, :, None], s[:, :, None])
        )
    return cues


def opening(frame, i, count, a, cues):
    h, w = frame.shape[:2]
    u = i / max(count - 1, 1)
    scale = 1 + 0.11 * np.sin(min(1, u) * np.pi) ** 2
    frame = cv.warpAffine(
        frame,
        cv.getRotationMatrix2D((w * 0.5, h * 0.4), 0, scale),
        (w, h),
        flags=cv.INTER_CUBIC,
    )
    if a.glitch is not None and not a.calm:
        frame = glitch(frame, i - round(a.glitch * FPS), w, a.black)
    for start, end, cx, m, shadow in cues:
        if start <= i < end:
            hh, ww = m.shape[:2]
            x = cx - ww // 2
            y = round(h * 0.45) - hh // 2
            r = frame[y : y + hh, x : x + ww]
            r[:] = r * (1 - shadow) * (1 - m) + 255 * m
    return frame


def main(a):
    intro = 0
    if a.intro:
        intro = sum(1 for _ in frames(a.intro, 32, 18, 901, a.fit, True))
        if not 1 <= intro <= 900:
            raise ValueError("Use a trimmed intro of up to 30 seconds.")
        if a.glitch is not None and not 0 <= a.glitch <= (intro - 8) / FPS:
            raise ValueError("The 8-frame glitch needs to fit inside the intro.")
    plan = schedule(a)
    total = len(plan)
    width = {"preview": 1280, "hd": 1920, "4k": 3840}[a.quality]
    height = width * 9 // 16
    cues = titles(a.captions, width, intro)
    clips = {}
    positions = collections.Counter()
    if not a.demo:
        uses = collections.Counter(event[0][1] for event in plan)
        for slot, count in sorted(uses.items()):
            src = a.clips[slot]
            data = list(frames(src, 480, 270, count, a.fit, True))
            if not data:
                raise ValueError(f"No frames from {src}")
            if len(data) < count:
                print(
                    f"Looping short select {src.name} ({len(data)} frames for {count} slots)."
                )
            clips[slot] = data
        if len(uses) < len(a.clips):
            print(f"This timeline uses {len(uses)} of {len(a.clips)} supplied clips.")
    print(
        f"Rendering {intro} opening frames + {total} montage frames at {width}x{height}.",
        flush=True,
    )
    a.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=a.output.parent, prefix=".particle-") as td:
        track = mix(a, Path(td) / "mix.wav", intro, total)
        dest = Path(td) / "film.mp4"
        codec = (
            ["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "constqp", "-qp", "16"]
            if a.gpu
            else [
                "-c:v",
                "libx264",
                "-crf",
                "16" if width > 1280 else "20",
                "-preset",
                "veryfast",
                "-threads",
                "6",
            ]
        )
        sound = (
            [
                "-i",
                str(track),
                "-map",
                "0:v:0",
                "-map",
                "1:a:0",
                "-c:a",
                "aac",
                "-b:a",
                "320k",
            ]
            if track
            else ["-an"]
        )
        cmd = [
            FF,
            "-nostdin",
            "-v",
            "error",
            "-f",
            "rawvideo",
            "-s",
            f"{width}x{height}",
            "-pix_fmt",
            "bgr24",
            "-r",
            "30",
            "-i",
            "-",
            *sound,
            *codec,
            "-pix_fmt",
            "yuv420p",
            "-g",
            "30",
            "-movflags",
            "+faststart",
            str(dest),
        ]
        with sp.Popen(cmd, stdin=sp.PIPE) as proc:
            try:
                if intro:
                    for i, pic in enumerate(
                        frames(a.intro, width, height, intro, a.fit)
                    ):
                        proc.stdin.write(memoryview(opening(pic, i, intro, a, cues)))
                for n, (shot, end, attack, flash) in enumerate(plan):
                    slot = shot[1]
                    if a.demo:
                        mono = demo(n)
                    else:
                        segment = clips[slot]
                        mono = segment[positions[slot] % len(segment)]
                        positions[slot] += 1
                    pic = render(
                        mono, n, total, shot, end, attack, flash, width, a.black, a.calm
                    )
                    proc.stdin.write(memoryview(pic))
                    if n % 60 == 59:
                        print(f"{n + 1}/{total}", flush=True)
            finally:
                proc.stdin.close()
        if proc.returncode:
            raise RuntimeError(
                "Video encode failed. Check FFmpeg and try the default CPU encoder."
            )
        # Count every decoded frame, check dimensions and audio before publishing the output.
        cap = cv.VideoCapture(str(dest))
        try:
            dims = (int(cap.get(3)), int(cap.get(4)))
            count = 0
            while cap.grab():
                count += 1
        finally:
            cap.release()
        if dims != (width, height) or count != intro + total:
            raise ValueError(
                f"Decoded {count} frames at {dims}. Check the input files and encoder."
            )
        if track:
            decoded = audio(dest, (intro + total) * 1600)
            if abs(len(decoded) - (intro + total) * 1600) > 1600:
                raise ValueError("Audio is shorter than the picture.")
            if abs(decoded).max() < 0.001:
                print("Warning: supplied audio is silent.")
        with dest.open("rb") as src, a.output.open("xb") as dst:
            shutil.copyfileobj(src, dst)
    print(
        f"Verified {count} frames, {count / FPS:.2f}s. {'Stereo AAC' if track else 'Silent'}. {a.output.resolve()}"
    )


if __name__ == "__main__":
    args = options()
    FF = binary()
    try:
        main(args)
    except (ValueError, RuntimeError, OSError, sp.SubprocessError, KeyError) as err:
        raise SystemExit(str(err))

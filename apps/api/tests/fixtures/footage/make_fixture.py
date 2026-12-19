"""Generate the talking-head fixture used by auto-edit tests.

Writes transcript.json, ground_truth.json, audio.wav, faces.json, face.png,
and talking_fixture.mp4 into this directory. Safe to run without a GPU:
speech is a tone burst, and the face is a drawn portrait.
"""

from __future__ import annotations

import json
import math
import struct
import subprocess
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
SR = 16000

SENTENCES = [
    "Today we look at how hash maps store keys.",
    "A collision happens when two keys share one bucket.",
    "um",
    "Chaining keeps a short list inside the bucket.",
    "uh",
    "Probing walks forward until it finds an empty slot.",
    "A good hash spreads keys across the buckets.",
    "A good hash spreads keys across many buckets.",
    "When the load factor grows the chains get longer.",
    "Each lookup then walks more entries in that list.",
    "Resize the table before those chains grow too long.",
    "Allocate a larger array and rehash every stored key.",
    "Old bucket positions are not reused without hashing.",
    "Collisions are normal in a well designed map.",
    "The goal is to keep every bucket reasonably short.",
    "Follow for more simple explanations of everyday code.",
    "Why do two different keys sometimes land together?",
    "The answer is the hash function maps many keys onto fewer slots.",
    "When that happens the map still has to find the original key.",
    "Chaining stores the extras beside the first entry.",
    "Open addressing stores them in the next free slot.",
    "Both strategies work if the table stays sparsely filled.",
    "A load factor near one makes every lookup more expensive.",
    "That is why production maps grow before they get crowded.",
    "After a resize every key is hashed again into the new array.",
    "The old indexes are discarded because the modulus changed.",
    "Interviewers ask this because it tests hashing and complexity.",
    "Keep the explanation concrete and the pictures simple.",
]

# Silence inserted AFTER these sentence indexes (0-based), durations in seconds.
SILENCE_AFTER = {
    0: 0.80,
    1: 0.60,
    3: 1.00,
    5: 0.70,
    8: 1.20,
    11: 0.90,
}


def _write_png(path: Path, width: int = 640, height: int = 640) -> None:
    """Write a simple RGB PNG of a face-like portrait without Pillow."""
    rows: list[bytes] = []
    cx, cy, rx, ry = width * 0.50, height * 0.48, width * 0.28, height * 0.34
    for y in range(height):
        row = bytearray()
        for x in range(width):
            nx = (x - cx) / rx
            ny = (y - cy) / ry
            inside = nx * nx + ny * ny <= 1.0
            if inside:
                r, g, b = 232, 190, 160
                # eyes
                for ex in (-0.32, 0.32):
                    if (nx - ex) ** 2 / 0.04 + (ny + 0.12) ** 2 / 0.03 <= 1:
                        r, g, b = 40, 40, 48
                # mouth
                if abs(ny - 0.38) < 0.04 and abs(nx) < 0.28:
                    r, g, b = 160, 70, 80
            else:
                r, g, b = 32, 48, 72
            row.extend((r, g, b))
        rows.append(b"\x00" + bytes(row))
    raw = b"".join(rows)
    import zlib

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )


def _tone(duration: float, freq: float = 180.0) -> list[int]:
    n = int(SR * duration)
    out: list[int] = []
    for i in range(n):
        env = 0.4
        sample = int(env * 12000 * math.sin(2 * math.pi * freq * i / SR))
        out.append(max(-32767, min(32767, sample)))
    return out


def _silence(duration: float) -> list[int]:
    return [0] * int(SR * duration)


def build() -> dict[str, object]:
    HERE.mkdir(parents=True, exist_ok=True)
    words: list[dict[str, object]] = []
    segments: list[dict[str, object]] = []
    pcm: list[int] = []
    t = 0.25
    pcm.extend(_silence(0.25))
    silences: list[dict[str, float]] = []
    fillers: list[dict[str, object]] = []
    sentence_spans: list[dict[str, object]] = []

    for index, sentence in enumerate(SENTENCES):
        tokens = sentence.split()
        start = t
        sent_words: list[dict[str, object]] = []
        for token in tokens:
            dur = 0.28 if token.lower() in {"um", "uh"} else 0.38
            word = {
                "w": token,
                "start": round(t, 3),
                "end": round(t + dur, 3),
                "score": 0.95,
            }
            # keep sentence punctuation on the last token
            words.append(word)
            sent_words.append(word)
            pcm.extend(_tone(dur, 160 + (index * 7) % 80))
            t += dur + 0.04
            pcm.extend(_silence(0.04))
        # punctuation on last word
        if (
            sent_words
            and not str(sent_words[-1]["w"]).endswith((".", "?", "!"))
            and sentence not in {"um", "uh"}
        ):
            sent_words[-1]["w"] = str(sent_words[-1]["w"]) + "."
            words[-1]["w"] = sent_words[-1]["w"]
        end = t
        text = " ".join(str(item["w"]) for item in sent_words)
        segments.append(
            {"start": round(start, 3), "end": round(end, 3), "text": text, "words": sent_words}
        )
        sentence_spans.append(
            {"index": index, "text": text, "start": round(start, 3), "end": round(end, 3)}
        )
        if sentence.lower() in {"um", "uh"}:
            fillers.append(
                {"word": sentence.lower(), "start": round(start, 3), "end": round(end, 3)}
            )
        gap = SILENCE_AFTER.get(index)
        if gap:
            silences.append({"start": round(t, 3), "end": round(t + gap, 3), "duration": gap})
            pcm.extend(_silence(gap))
            t += gap
        else:
            pcm.extend(_silence(0.12))
            t += 0.12

    pcm.extend(_silence(0.3))
    duration = len(pcm) / SR
    wav_path = HERE / "audio.wav"
    with wave.open(str(wav_path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(SR)
        handle.writeframes(b"".join(struct.pack("<h", sample) for sample in pcm))

    transcript = {
        "language": "en",
        "segments": segments,
        "words": words,
        "duration": round(duration, 3),
    }
    (HERE / "transcript.json").write_text(json.dumps(transcript, indent=2) + "\n", encoding="utf-8")

    # Expected output duration: speech kept minus fillers/retake, silences reduced to 0.24s.
    kept_speech = 0.0
    for index, span in enumerate(sentence_spans):
        if index in {2, 4, 6}:  # fillers um/uh and first retake sentence
            continue
        kept_speech += float(span["end"]) - float(span["start"])
    expected = kept_speech + 0.24 * len(silences) + 0.25 + 0.3
    ground = {
        "silences": silences,
        "fillers": fillers,
        "retake_sentence_index": 6,
        "kept_sentence_index": 7,
        "expected_duration_s": round(expected, 3),
        "source_duration_s": round(duration, 3),
        "face_x": 0.62,
    }
    (HERE / "ground_truth.json").write_text(json.dumps(ground, indent=2) + "\n", encoding="utf-8")

    faces = []
    sample_t = 0.0
    while sample_t <= duration:
        faces.append(
            {
                "t": round(sample_t, 3),
                "boxes": [{"x": 0.52, "y": 0.22, "w": 0.20, "h": 0.36, "score": 0.96}],
            }
        )
        sample_t += 0.2
    (HERE / "faces.json").write_text(json.dumps(faces, indent=2) + "\n", encoding="utf-8")

    face_png = HERE / "face.png"
    _write_png(face_png)

    mp4 = HERE / "talking_fixture.mp4"
    # Face sits off-center at x≈62% of a 1920x1080 frame.
    vf = (
        "scale=420:420,pad=1920:1080:(1920*0.62-210):(1080-420)/2:color=0x203048,"
        "zoompan=z='1+0.0005*on':x='iw/2-(iw/zoom/2)+20*sin(on/50)':d=1:s=1920x1080:fps=30"
    )
    cmd = [
        "ffmpeg",
        "-y",
        "-loop",
        "1",
        "-i",
        str(face_png),
        "-i",
        str(wav_path),
        "-vf",
        vf,
        "-c:v",
        "libx264",
        "-tune",
        "stillimage",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-shortest",
        str(mp4),
    ]
    try:
        subprocess.check_call(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (subprocess.CalledProcessError, FileNotFoundError):
        # zoompan can fail on some ffmpeg builds; fall back to a still pad.
        subprocess.check_call(
            [
                "ffmpeg",
                "-y",
                "-loop",
                "1",
                "-i",
                str(face_png),
                "-i",
                str(wav_path),
                "-vf",
                "scale=420:420,pad=1920:1080:(1920*0.62-210):(1080-420)/2:color=0x203048,fps=30",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-shortest",
                str(mp4),
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    return ground


if __name__ == "__main__":
    print(json.dumps(build(), indent=2))

#!/usr/bin/env python3
"""Generate the original CC0 DevLoop jazz-piano loop.

The loop is synthesised deterministically from this script using only the
Python standard library, then encoded to Ogg Vorbis with ffmpeg (libvorbis).
It is a 4-bar, 90 BPM, 16-beat (10.6667 s) Dm9 | G13 | Cmaj9 | Am9 phrase with
walking bass, comping chords, a swung melody and circular room ambience so the
exact sample length loops seamlessly.
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path
import random
import shutil
import struct
import subprocess
import tempfile
import wave

SR = 44100
BPM = 90
BEATS = 16
SAMPLES = int(round(BEATS * 60.0 / BPM * SR))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    root = Path(__file__).resolve().parents[1]
    parser.add_argument("output", nargs="?", type=Path,
                        default=root / "assets" / "audio" / "jazz-piano-loop.ogg")
    parser.add_argument("--ffmpeg", default=shutil.which("ffmpeg"))
    args = parser.parse_args()
    if not args.ffmpeg:
        parser.error("ffmpeg is required to encode the Ogg Vorbis asset")

    rng = random.Random(20261220)
    two_pi = 2.0 * math.pi
    left_buffer = [0.0] * SAMPLES
    right_buffer = [0.0] * SAMPLES

    def freq(note: int) -> float:
        return 440.0 * (2.0 ** ((note - 69) / 12.0))

    def add_note(note: int, start_beat: float, duration_beats: float,
                 velocity: float, pan: float = 0.5, decay: float = 3.0) -> None:
        frac = start_beat - math.floor(start_beat)
        if abs(frac - 0.5) < 1e-9:
            start_beat += 1.0 / 6.0  # swing ratio 2:1
        start = start_beat * (60.0 / BPM)
        duration = duration_beats * (60.0 / BPM)
        f0 = freq(note)
        total_samples = int((duration + 1.1) * SR)
        base = int(round(start * SR)) % SAMPLES
        harmonics = (1.0, 0.52, 0.30, 0.17, 0.10, 0.06, 0.035, 0.02)
        decays = (1.0, 1.45, 1.9, 2.5, 3.2, 4.0, 4.9, 5.8)
        phases = [rng.uniform(0, two_pi) for _ in harmonics]
        detune = 1.0 + rng.uniform(-0.0008, 0.0008)
        gain_l = math.cos(pan * math.pi / 2)
        gain_r = math.sin(pan * math.pi / 2)
        attack = 0.007
        inv_sr = 1.0 / SR
        for k, (amp, decay_k, phase) in enumerate(zip(harmonics, decays, phases), 1):
            f = f0 * k * detune * (1.0 + 0.00035 * k * k)
            if f > SR * 0.45:
                break
            w = two_pi * f * inv_sr
            d = decay * decay_k
            cos_w, sin_w = math.cos(w), math.sin(w)
            c, s = math.cos(phase), math.sin(phase)
            amp_h = amp * velocity
            for j in range(total_samples):
                t = j * inv_sr
                if t < attack:
                    env = t / attack
                else:
                    env = math.exp(-(t - attack) * d)
                if t > duration:
                    env *= math.exp(-(t - duration) * 22.0)
                if t >= attack and env < 1e-4:
                    break
                v = amp_h * env * s
                idx = (base + j) % SAMPLES
                left_buffer[idx] += v * gain_l
                right_buffer[idx] += v * gain_r
                c, s = c * cos_w - s * sin_w, s * cos_w + c * sin_w
        # Soft hammer transient for a little attack definition.
        hammer = min(total_samples, int(0.035 * SR))
        for j in range(hammer):
            t = j * inv_sr
            v = (rng.random() * 2 - 1) * 0.035 * velocity * math.exp(-t * 120.0)
            idx = (base + j) % SAMPLES
            left_buffer[idx] += v * gain_l
            right_buffer[idx] += v * gain_r

    walking_bass = (
        (38, 41, 45, 48),  # Dm9: D2 F2 A2 C3
        (43, 47, 50, 53),  # G13: G2 B2 D3 F3
        (36, 40, 43, 47),  # Cmaj9: C2 E2 G2 B2
        (45, 48, 52, 43),  # Am9: A2 C3 E3 G2
    )
    voicings = (
        (53, 57, 60, 64),  # F A C E (Dm9 rootless)
        (53, 57, 59, 64),  # F A B E (G13 rootless)
        (52, 55, 59, 62),  # E G B D (Cmaj9 rootless)
        (55, 60, 64, 71),  # G C E B (Am9 rootless)
    )
    melody = (
        ((74, 0, .5), (77, .5, .5), (81, 1, .75), (79, 2, .5), (76, 2.5, .5), (74, 3, 1)),
        ((71, 0, .5), (74, .5, .5), (77, 1, .75), (76, 2, .5), (74, 2.5, .5), (71, 3, 1)),
        ((72, 0, .5), (76, .5, .5), (79, 1, .75), (83, 2, .5), (79, 2.5, .5), (76, 3, 1)),
        ((69, 0, .5), (72, .5, .5), (76, 1, .75), (79, 2, .5), (76, 2.5, .5), (72, 3, 1)),
    )
    for bar in range(4):
        offset = bar * 4
        for index, note in enumerate(walking_bass[bar]):
            add_note(note, offset + index, 0.95, 0.42, pan=0.42, decay=2.4)
        for beat, length in ((0.0, 1.4), (2.5, 1.0)):
            for index, note in enumerate(voicings[bar]):
                add_note(note, offset + beat + index * 0.012, length, 0.34,
                         pan=0.58 + index * 0.02, decay=2.8)
        for note, beat, length in melody[bar]:
            add_note(note, offset + beat, length, 0.62, pan=0.66, decay=3.0)

    # Circular room ambience: wrapped delayed copies keep the loop seamless.
    left = [0.0] * SAMPLES
    right = [0.0] * SAMPLES
    for i in range(SAMPLES):
        l = left_buffer[i] * 0.78
        r = right_buffer[i] * 0.78
        for delay, gain, cross in ((0.071, 0.11, 0.0), (0.127, 0.08, 0.35),
                                   (0.211, 0.055, 0.0), (0.337, 0.035, 0.5)):
            ix = (i - int(delay * SR)) % SAMPLES
            l += (left_buffer[ix] * (1 - cross) + right_buffer[ix] * cross) * gain
            r += (right_buffer[ix] * (1 - cross) + left_buffer[ix] * cross) * gain
        left[i] = l
        right[i] = r
    peak = max(max(abs(x) for x in left), max(abs(x) for x in right))
    gain = 0.62 / peak
    rms = math.sqrt(sum(left[i] ** 2 + right[i] ** 2 for i in range(SAMPLES))
                    / (2 * SAMPLES)) * gain

    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temp:
        wav_path = Path(temp) / "jazz-piano-loop.wav"
        with wave.open(str(wav_path), "wb") as handle:
            handle.setnchannels(2)
            handle.setsampwidth(2)
            handle.setframerate(SR)
            frames = bytearray()
            for i in range(SAMPLES):
                frames += struct.pack(
                    "<hh",
                    max(-32767, min(32767, int(left[i] * gain * 32767))),
                    max(-32767, min(32767, int(right[i] * gain * 32767))),
                )
            handle.writeframes(frames)
        subprocess.run(
            [args.ffmpeg, "-y", "-v", "error", "-i", str(wav_path),
             "-c:a", "libvorbis", "-q:a", "5",
             "-metadata", "title=DevLoop Jazz Piano Loop",
             "-metadata", "artist=DevLoop (procedural original)",
             "-metadata", "license=CC0-1.0", str(output)],
            check=True,
        )
    print(f"Wrote {output} ({output.stat().st_size} bytes, {SAMPLES / SR:.4f}s, "
          f"mean {20 * math.log10(rms):.1f} dBFS)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

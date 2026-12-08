#!/usr/bin/env python3
"""Build the Astral Age Sprint entry video from the 8 original scene images.

Original work only: the scenes are AI-generated originals (scenes/scene-*.png),
the soundtrack is synthesized here from scratch (detuned sine pads plus soft
chime arpeggios, stdlib wave + math only), and the assembly is ffmpeg
zoompan push-ins with dip-to-black transitions.

Output: video.mp4 (1080x1920, 30 fps, H.264 + AAC, 48 s) and keyframes.jpg
(the 8-still sheet the judge sees, made with the competition's exact commands).

Run: python3 build_video.py  (from this directory)
"""

import math
import os
import random
import struct
import subprocess
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
SCENES = [os.path.join(HERE, "scenes", "scene-%d.png" % (i + 1)) for i in range(8)]
AUDIO_WAV = os.path.join(HERE, "audio.wav")
VIDEO_MP4 = os.path.join(HERE, "video.mp4")

DURATION = 48.0          # 8 scenes x 6 s
SCENE_LEN = 6.0
SAMPLE_RATE = 44100
ZOOM_END = 1.12          # gentle push-in per scene (v2: stronger, reads clearly)


def synth_audio(path):
    """Synthesize a 48 s ambient pad + chime arpeggio, 44.1 kHz stereo."""
    n = int(DURATION * SAMPLE_RATE)
    # Four 12 s chords, slow 80s New Age progression: Am - F - C - G.
    chords = [
        [110.00, 130.81, 164.81],   # A2 C3 E3
        [87.31, 110.00, 130.81],    # F2 A2 C3
        [130.81, 164.81, 196.00],   # C3 E3 G3
        [98.00, 123.47, 146.83],    # G2 B2 D3
    ]
    # Chime notes: A minor pentatonic, sparse and soft.
    pentatonic = [440.00, 523.25, 587.33, 659.25, 783.99, 880.00]
    rng = random.Random(7)
    chimes = []
    t = 2.0
    while t < DURATION - 2.0:
        chimes.append((t, rng.choice(pentatonic)))
        t += rng.uniform(1.6, 3.4)

    frames = bytearray()
    for i in range(n):
        t = i / SAMPLE_RATE
        chord_idx = min(3, int(t // 12.0))
        chord = chords[chord_idx]
        # Crossfade between chords over the last 2 s of each 12 s block.
        local = t % 12.0
        mix = 1.0
        sample = 0.0
        for freq in chord:
            # Detuned trio, slow tremolo, gentle attack/release per chord.
            env = min(1.0, local / 2.0) * min(1.0, (12.0 - local) / 2.0)
            trem = 0.85 + 0.15 * math.sin(2 * math.pi * 0.11 * t + freq)
            sample += env * trem * (
                math.sin(2 * math.pi * freq * t)
                + 0.5 * math.sin(2 * math.pi * freq * 1.003 * t)
                + 0.5 * math.sin(2 * math.pi * freq * 0.997 * t)
            )
        sample *= 0.068
        # Chimes: sine with exponential decay, quiet.
        for start, freq in chimes:
            dt = t - start
            if 0.0 <= dt < 2.5:
                sample += 0.12 * math.exp(-2.2 * dt) * math.sin(2 * math.pi * freq * dt)
        # Overall fade in/out so the video opens and closes softly.
        fade = min(1.0, t / 1.5) * min(1.0, (DURATION - t) / 2.0)
        sample *= fade
        sample = max(-1.0, min(1.0, sample))
        val = int(sample * 32767)
        frames += struct.pack("<hh", val, val)

    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SAMPLE_RATE)
        w.writeframes(bytes(frames))
    print("wrote %s (%.1f s)" % (path, DURATION))


def build_video():
    """Assemble the 8 scenes with ffmpeg: zoompan push-in + dip-to-black."""
    inputs = []
    for scene in SCENES:
        inputs += ["-i", scene]
    inputs += ["-i", AUDIO_WAV]

    filters = []
    for i in range(8):
        filters.append(
            "[%d:v]scale=2160:3840,"
            "zoompan=z='1+%.4f*on/179':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
            ":d=180:s=1080x1920:fps=30,"
            "fade=t=in:st=0:d=0.5,fade=t=out:st=5.5:d=0.5,"
            "format=yuv420p,settb=AVTB[v%d]" % (i, (ZOOM_END - 1.0) / 1.0, i)
        )
    concat = "".join("[v%d]" % i for i in range(8))
    filters.append("%sconcat=n=8:v=1:a=0[vout]" % concat)
    filter_complex = ";".join(filters)

    cmd = [
        "ffmpeg", "-v", "error", "-y",
        *inputs,
        "-filter_complex", filter_complex,
        "-map", "[vout]", "-map", "8:a",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-pix_fmt", "yuv420p", "-r", "30",
        "-c:a", "aac", "-b:a", "128k",
        "-t", str(DURATION),
        VIDEO_MP4,
    ]
    subprocess.run(cmd, check=True)
    print("wrote %s" % VIDEO_MP4)


def build_keyframes():
    """Make keyframes.jpg with the competition's exact commands."""
    os.chdir(HERE)
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", "video.mp4"],
        capture_output=True, text=True, check=True,
    )
    dur = float(probe.stdout.strip())
    for i in range(8):
        t = (i + 0.5) * dur / 8
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-ss", "%.3f" % t,
             "-i", "video.mp4", "-frames:v", "1",
             "-vf", "scale=248:441:force_original_aspect_ratio=decrease,"
                    "pad=248:441:(ow-iw)/2:(oh-ih)/2:black",
             "still-%d.png" % i],
            check=True,
        )
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", "still-%d.png",
         "-vf", "tile=4x2:padding=4:color=black", "-frames:v", "1",
         "-q:v", "3", "keyframes.jpg"],
        check=True,
    )
    for i in range(8):
        os.remove("still-%d.png" % i)
    print("wrote keyframes.jpg")


if __name__ == "__main__":
    synth_audio(AUDIO_WAV)
    build_video()
    build_keyframes()

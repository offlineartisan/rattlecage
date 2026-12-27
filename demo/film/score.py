"""The soundtrack: an original 120 BPM synth bed that steps back whenever the narrator speaks."""

import subprocess
import wave
from pathlib import Path
from typing import NamedTuple

import numpy as np

from .timeline import *  # noqa: F403

SR = 48000
VOICE_FILE = Path(__file__).with_name("voice.flac")
VOICE_LEVEL, MUSIC_LEVEL = 1.15, 0.95
OPEN, UNDER = 0.8, 0.34  # Music level in the gaps, and under the voice.


def _duck():
    """Volume points for the music. It stays down through short pauses and comes up in long ones."""
    points = [(0.0, OPEN)]
    spoken = [(start, start + length) for start, length, *_ in SPOKEN.values()]
    for i, (start, end) in enumerate(spoken):
        if points[-1][1] == OPEN:
            points += [(start - 0.5, OPEN), (start, UNDER)]
        following = spoken[i + 1][0] if i + 1 < len(spoken) else LENGTH
        if following - end > 2.2:
            points += [(end + 0.1, UNDER), (end + 0.9, OPEN)]
    return [*points, (LENGTH - 3.0, OPEN), (LENGTH, 0.0)]


DUCK = _duck()

# Where the drums play and where the mallets do. The rest is pad and bass.
DRUMS = [(SCAN, LIFT), (HURRY, FREEZE), (FOUR, CATCH), (PROVED, CARRY), (TESTS, SHUT)]
MELODY = [(0, SCAN), (KEYED, FIRST), (REST, CATCH), (WALLS, PLANT), (PROVED, TESTS), (MERGED, SHUT)]


class Note(NamedTuple):
    """One note as reaper.py writes it. Only noise uses `ring`."""

    track: str
    voice: str
    start: float
    length: float
    pitch: int
    level: float
    pan: float = 0.0
    ring: float = 0.0


def speech():
    """The narration at the film's sample rate, one long mono track."""
    cmd = ["ffmpeg", "-v", "error", "-i", str(VOICE_FILE), "-ar", str(SR), "-f", "f32le", "-"]
    clips = np.frombuffer(subprocess.run(cmd, check=True, capture_output=True).stdout, "<f4")
    track = np.zeros(int(LENGTH * SR))
    for start, length, first, _ in SPOKEN.values():
        clip = clips[first * SR // RATE :][: int(length * SR)]
        at = round(start * SR)
        track[at : at + len(clip)] = clip
    return track


def soundtrack(path, notes=None):
    """Write the soundtrack to a WAV file, and add its notes to the list if there is one."""
    rng = np.random.default_rng(20)
    size = int(LENGTH * SR)
    music = np.zeros((size, 2))
    track = ""
    clock_cache = {}
    pan_cache = {}
    pad_cache = {}
    bass_cache = {}
    mallet_cache = {}
    brush_env_cache = {}
    kick_wave = None

    def log(*note):
        if notes is not None:
            notes.append(Note(track, *note))

    def add(start, audio, pan=0.0):
        at = round(start * SR)
        audio = audio[: size - at]
        if not len(audio):
            return
        gains = pan_cache.get(pan)
        if gains is None:
            gains = np.sqrt([1 - pan, 1 + pan])
            pan_cache[pan] = gains
        music[at : at + len(audio), 0] += audio * gains[0]
        music[at : at + len(audio), 1] += audio * gains[1]

    def clock(d):
        t = clock_cache.get(d)
        if t is None:
            t = np.arange(int(SR * d)) / SR
            clock_cache[d] = t
        return t

    def osc(t):
        return np.sin(2 * np.pi * t)

    def note(m):
        return 440 * 2 ** ((m - 69) / 12)

    def mallet(start, m, level, pan):
        log("mallet", start, 0.25, m, level, pan)
        key = (m, level)
        v = mallet_cache.get(key)
        if v is None:
            t, f = clock(1.65), note(m)
            v = (
                osc(f * t + 0.12 * osc(2 * f * t) * np.exp(-12 * t))
                + 0.32 * osc(2.006 * f * t) * np.exp(-5 * t)
                + 0.16 * osc(3 * f * t) * np.exp(-10 * t)
            )
            v *= level * np.exp(-4.6 * t) * (1 - np.exp(-260 * t))
            mallet_cache[key] = v
        for delay, gain, side in ((0, 1, pan), (0.375, 0.24, -pan), (0.75, 0.095, pan)):
            add(start + delay, gain * v, side)

    def brush(start, d, amp, pan, m):
        log("brush", start, d, m, amp, pan, d)
        env = brush_env_cache.get(d)
        if env is None:
            t = clock(d)
            env = np.exp(-7 * t / d) * (1 - np.exp(-1500 * t))
            brush_env_cache[d] = env
        n = np.diff(rng.normal(size=len(env)), prepend=0)
        add(start, amp * n * env, pan)

    def during(spans, b):
        """Parts come and go on whole bars."""
        return any(round(start / 2) * 2 <= b < round(end / 2) * 2 for start, end in spans)

    # D major / B minor, resolving to a major ninth.
    chords = [[38, 57, 61, 64, 66], [33, 52, 59, 61, 64], [35, 54, 57, 61, 66], [31, 50, 57, 59, 66]]
    last = int(LENGTH / 2)
    t_pad = clock(2.7)
    pad_env = 0.03 * (1 - np.exp(-5 * t_pad)) * np.clip((2.65 - t_pad) * 1.5, 0, 1)
    t_bass = clock(1.12)
    bass_env = 0.2 * np.exp(-2.8 * t_bass) * np.minimum(1, t_bass * 38)
    for bar in range(last):
        b = bar * 2
        bass, *ch = chords[bar % 4 if bar < last - 2 else 0]
        drums = during(DRUMS, b)
        track = "Pad"
        for j, m in enumerate(ch):
            pan = [-0.6, 0.38, -0.25, 0.63][j]
            log("pad", b, 2.65 - 1 / 1.5, m, 0.03, pan)
            pw = pad_cache.get(m)
            if pw is None:
                f = note(m)
                pad = osc(t_pad * f) + 0.55 * osc(t_pad * f * 1.003) + 0.25 * osc(t_pad * f * 1.997)
                pw = pad * pad_env
                pad_cache[m] = pw
            add(b, pw, pan)
        track = "Bass"
        for off in [0, 1.25] if drums else [0]:
            m = bass - 12 if bass >= 36 else bass
            log("bass", b + off, 1.12, m, 0.2)
            bw = bass_cache.get(m)
            if bw is None:
                f = note(m)
                v = osc(f * t_bass) + 0.32 * osc(2 * f * t_bass) + 0.08 * osc(3 * f * t_bass)
                bw = v * bass_env
                bass_cache[m] = bw
            add(b + off, bw)
        if drums:
            track = "Kick"
            if kick_wave is None:
                t_kick = clock(0.48)
                kick_wave = 0.25 * osc(49 * t_kick + 2.05 * (1 - np.exp(-43 * t_kick))) * np.exp(-10 * t_kick) * np.minimum(1, t_kick * 800)
            for beat in [0, 1.5] if bar % 4 == 3 else [0, 1, 1.75]:
                log("kick", b + beat, 0.25, 31, 0.25)
                add(b + beat, kick_wave)
            track = "Hats"
            for j in range(8):
                d, level, m = (0.13, 0.02, 46) if j % 2 else (0.052, 0.008, 42)
                brush(b + j / 4, d, level, 0.33 * (-1) ** j, m)
            track = "Snare"
            for off in (0.5, 1.5):
                brush(b + off, 0.16, 0.036, -0.2, 38)
                brush(b + off + 0.014, 0.12, 0.03, 0.25, 40)
        if during(MELODY, b):
            track = "Melody"
            pattern = [(0.25, 2), (0.625, 1), (1.25, 0)] if bar % 2 else [(0, 1), (0.375, 2), (0.75, 3), (1.5, 0)]
            for j, (off, i) in enumerate(pattern):
                mallet(b + off, ch[i] + 12, 0.08 if j == 0 else 0.058, (-1) ** j * 0.38)

    music *= np.interp(np.arange(size) / SR, *zip(*DUCK))[:, None]
    mix = MUSIC_LEVEL * music + VOICE_LEVEL * speech()[:, None]
    assert np.abs(mix).max() < 0.95, "The mix clips"
    with wave.open(str(path), "wb") as wav:
        wav.setparams((2, 2, SR, 0, "NONE", ""))
        wav.writeframes((mix * 32767).astype("<i2").tobytes())

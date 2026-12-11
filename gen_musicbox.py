"""Synthesize 5 crystal-clear Swiss celesta/music-box Christmas melodies (100% public domain)
and cute desktop-pet sound effects for SnowBunny Desktop (pure stdlib + numpy).
"""
import math
import wave
from pathlib import Path
import numpy as np

SR = 44100

# Standard equal-temperament note frequencies
NOTE_SEMITONES = {
    "C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4,
    "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9,
    "A#": 10, "Bb": 10, "B": 11,
}


def note_freq(name: str) -> float:
    if not name or name == "R":
        return 0.0
    if len(name) >= 2 and name[1] in ("#", "b"):
        pitch, octave = name[:2], int(name[2:])
    else:
        pitch, octave = name[0], int(name[1:])
    midi = 12 * (octave + 1) + NOTE_SEMITONES[pitch]
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))


def _save_wav(path: Path, samples: np.ndarray):
    path.parent.mkdir(parents=True, exist_ok=True)
    peak = float(np.max(np.abs(samples))) if len(samples) else 1.0
    if peak > 0.92:
        samples = samples * (0.90 / peak)
    pcm = (np.clip(samples, -0.98, 0.98) * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def render_music_box_track(notes: list[tuple[str, float, str | None]], bpm: float, out_path: Path):
    """Render a warm Swiss mechanical music-box track (melody + gentle harmony bass)."""
    beat_sec = 60.0 / bpm
    total_beats = sum(dur for _, dur, _ in notes) + 2.2
    n_samples = int(total_beats * beat_sec * SR)
    buf = np.zeros(n_samples, dtype=np.float64)

    def _add_tine(start_sec: float, freq: float, amp: float, decay_rate: float = 2.6):
        if freq <= 0.0:
            return
        ring = min(2.4, (n_samples / SR) - start_sec)
        if ring <= 0.02:
            return
        i0 = int(start_sec * SR)
        m = int(ring * SR)
        t = np.arange(m, dtype=np.float64) / SR
        # Swiss music-box tine: silky fundamental + crystal harmonic overtone + gentle metallic pluck
        attack = 1.0 - np.exp(-t * 280.0)
        sig = (
            1.00 * np.sin(2.0 * np.pi * freq * t) * np.exp(-t * decay_rate)
            + 0.30 * np.sin(2.0 * np.pi * (freq * 2.0) * t) * np.exp(-t * (decay_rate * 2.2))
            + 0.14 * np.sin(2.0 * np.pi * (freq * 3.0) * t) * np.exp(-t * (decay_rate * 4.5))
            + 0.09 * np.sin(2.0 * np.pi * (freq * 5.4) * t) * np.exp(-t * 28.0)
        ) * attack * amp
        end = min(n_samples, i0 + m)
        buf[i0:end] += sig[: end - i0]

    cur_beat = 0.15
    for mel, dur, harm in notes:
        t0 = cur_beat * beat_sec
        _add_tine(t0, note_freq(mel), 0.34, decay_rate=2.3)
        if harm:
            _add_tine(t0 + 0.012, note_freq(harm), 0.19, decay_rate=1.8)
        cur_beat += dur

    # Warm gentle wooden-box reverb (two soft short taps)
    for delay_ms, gain in ((58, 0.20), (115, 0.12), (185, 0.07)):
        shift = int(SR * delay_ms / 1000.0)
        if shift < len(buf):
            buf[shift:] += buf[:-shift] * gain

    # Soft fade-out at the very end for clean looping
    fade_n = int(SR * 0.35)
    if fade_n < len(buf):
        buf[-fade_n:] *= np.linspace(1.0, 0.0, fade_n)

    _save_wav(out_path, buf * 0.72)


def build_all_music_tracks(music_dir: Path):
    # 1. We Wish You a Merry Christmas (18th c. English carol - public domain)
    t1 = [
        ("D5", 1, "G4"), ("G5", 1, "B4"), ("G5", 0.5, None), ("A5", 0.5, None), ("G5", 0.5, None), ("F#5", 0.5, None),
        ("E5", 1, "C4"), ("E5", 1, None), ("E5", 1, "C5"),
        ("A5", 1, "A4"), ("A5", 0.5, None), ("B5", 0.5, None), ("A5", 0.5, None), ("G5", 0.5, None),
        ("F#5", 1, "D4"), ("D5", 1, None), ("D5", 1, "A4"),
        ("B5", 1, "B4"), ("B5", 0.5, None), ("C6", 0.5, None), ("B5", 0.5, None), ("A5", 0.5, None),
        ("G5", 1, "E4"), ("E5", 1, None), ("D5", 0.5, None), ("D5", 0.5, None),
        ("E5", 1, "C4"), ("A5", 1, "D4"), ("F#5", 1, "D4"), ("G5", 2, "G4"),
        ("D5", 1, "G4"), ("G5", 1, "B4"), ("G5", 1, None), ("G5", 1, "B4"),
        ("F#5", 2, "D4"), ("F#5", 1, None), ("G5", 1, "E4"), ("F#5", 1, None), ("E5", 1, "C4"),
        ("D5", 2, "G4"), ("A5", 1, "D4"), ("B5", 1, "G4"), ("A5", 1, "D4"), ("G5", 1, "B4"),
        ("D6", 1, "D5"), ("D5", 1, "G4"), ("D5", 0.5, None), ("D5", 0.5, None),
        ("E5", 1, "C4"), ("A5", 1, "D4"), ("F#5", 1, "D4"), ("G5", 3, "G4"),
    ]
    render_music_box_track(t1, bpm=132, out_path=music_dir / "01_we_wish.wav")

    # 2. Jingle Bells (James Lord Pierpont, 1857 - public domain)
    t2 = [
        ("E5", 1, "C4"), ("E5", 1, None), ("E5", 2, "G4"),
        ("E5", 1, "C4"), ("E5", 1, None), ("E5", 2, "G4"),
        ("E5", 1, "C4"), ("G5", 1, None), ("C5", 1.5, "E4"), ("D5", 0.5, None), ("E5", 4, "C4"),
        ("F5", 1, "F4"), ("F5", 1, None), ("F5", 1.5, "A4"), ("F5", 0.5, None),
        ("F5", 1, "C4"), ("E5", 1, None), ("E5", 1, "G4"), ("E5", 0.5, None), ("E5", 0.5, None),
        ("E5", 1, "D4"), ("D5", 1, None), ("D5", 1, "G4"), ("E5", 1, None), ("D5", 2, "G4"), ("G5", 2, "B4"),
        ("E5", 1, "C4"), ("E5", 1, None), ("E5", 2, "G4"),
        ("E5", 1, "C4"), ("E5", 1, None), ("E5", 2, "G4"),
        ("E5", 1, "C4"), ("G5", 1, None), ("C5", 1.5, "E4"), ("D5", 0.5, None), ("E5", 4, "C4"),
        ("F5", 1, "F4"), ("F5", 1, None), ("F5", 1.5, "A4"), ("F5", 0.5, None),
        ("F5", 1, "C4"), ("E5", 1, None), ("E5", 1, "G4"), ("E5", 0.5, None), ("E5", 0.5, None),
        ("G5", 1, "G4"), ("G5", 1, None), ("F5", 1, "D4"), ("D5", 1, "G4"), ("C5", 4, "C4"),
    ]
    render_music_box_track(t2, bpm=146, out_path=music_dir / "02_jingle_bells.wav")

    # 3. Deck the Halls (Traditional Welsh, 16th c. - public domain)
    t3 = [
        ("C6", 1.5, "F4"), ("Bb5", 0.5, None), ("A5", 1, "C5"), ("G5", 1, None),
        ("F5", 1, "F4"), ("G5", 1, None), ("A5", 1, "C5"), ("F5", 1, None),
        ("G5", 0.5, "C4"), ("A5", 0.5, None), ("Bb5", 0.5, None), ("G5", 0.5, None),
        ("A5", 1.5, "F4"), ("G5", 0.5, None), ("F5", 1, "C4"), ("E5", 1, None), ("F5", 2, "F4"),
        ("C6", 1.5, "F4"), ("Bb5", 0.5, None), ("A5", 1, "C5"), ("G5", 1, None),
        ("F5", 1, "F4"), ("G5", 1, None), ("A5", 1, "C5"), ("F5", 1, None),
        ("G5", 0.5, "C4"), ("A5", 0.5, None), ("Bb5", 0.5, None), ("G5", 0.5, None),
        ("A5", 1.5, "F4"), ("G5", 0.5, None), ("F5", 1, "C4"), ("E5", 1, None), ("F5", 2, "F4"),
        ("G5", 1.5, "C4"), ("A5", 0.5, None), ("Bb5", 1, "G4"), ("G5", 1, None),
        ("A5", 1.5, "F4"), ("Bb5", 0.5, None), ("C6", 1, "A4"), ("G5", 1, None),
        ("A5", 0.5, "F4"), ("Bb5", 0.5, None), ("C6", 1, None), ("D6", 0.5, "Bb4"), ("C6", 0.5, None),
        ("Bb5", 1, "C5"), ("A5", 1, "F4"), ("G5", 1, "C4"), ("F5", 3, "F4"),
    ]
    render_music_box_track(t3, bpm=138, out_path=music_dir / "03_deck_the_halls.wav")

    # 4. Silent Night (Franz Xaver Gruber, 1818 - public domain)
    t4 = [
        ("G5", 1.5, "C4"), ("A5", 0.5, None), ("G5", 1, "E4"), ("E5", 3, "C4"),
        ("G5", 1.5, "C4"), ("A5", 0.5, None), ("G5", 1, "E4"), ("E5", 3, "C4"),
        ("D6", 2, "G4"), ("D6", 1, None), ("B5", 3, "G4"),
        ("C6", 2, "C4"), ("C6", 1, None), ("G5", 3, "E4"),
        ("A5", 2, "F4"), ("A5", 1, None), ("C6", 1.5, "A4"), ("B5", 0.5, None), ("A5", 1, "F4"),
        ("G5", 1.5, "C4"), ("A5", 0.5, None), ("G5", 1, "E4"), ("E5", 3, "C4"),
        ("D6", 2, "G4"), ("D6", 1, None), ("F6", 1.5, "B4"), ("D6", 0.5, None), ("B5", 1, "G4"),
        ("C6", 3, "C4"), ("E6", 3, "G4"),
        ("C6", 1.5, "C4"), ("G5", 0.5, None), ("E5", 1, "C4"),
        ("G5", 1.5, "G4"), ("F5", 0.5, None), ("D5", 1, "G4"), ("C5", 4, "C4"),
    ]
    render_music_box_track(t4, bpm=94, out_path=music_dir / "04_silent_night.wav")

    # 5. Dance of the Sugar Plum Fairy (Tchaikovsky, 1892 - public domain)
    t5 = [
        ("R", 1, "E4"), ("G5", 0.5, None), ("E5", 0.5, None), ("G5", 1, "B4"), ("F#5", 1, "B4"),
        ("D#5", 1, "B4"), ("E5", 1, "G4"), ("D5", 0.5, None), ("D5", 0.5, None), ("D5", 1, "G4"),
        ("C#5", 0.5, None), ("C#5", 0.5, None), ("C#5", 1, "A4"), ("C5", 0.5, None), ("C5", 0.5, None), ("C5", 1, "A4"),
        ("B4", 0.5, "E4"), ("E5", 0.5, None), ("C5", 0.5, None), ("E5", 0.5, None), ("B4", 2, "B3"),
        ("R", 1, "E4"), ("G5", 0.5, None), ("E5", 0.5, None), ("G5", 1, "B4"), ("F#5", 1, "B4"),
        ("A5", 1, "C5"), ("G5", 1, "B4"), ("B5", 0.5, None), ("B5", 0.5, None), ("B5", 1, "E5"),
        ("C6", 0.5, None), ("C6", 0.5, None), ("C6", 1, "E5"), ("A#5", 0.5, None), ("A#5", 0.5, None), ("A#5", 1, "F#4"),
        ("B5", 1, "B4"), ("G5", 1, "E4"), ("E5", 2, "E4"),
    ]
    render_music_box_track(t5, bpm=108, out_path=music_dir / "05_sugar_plum.wav")


def build_sfx(sfx_dir: Path):
    rng = np.random.default_rng(108)
    # 1. Soft snowy poof (snowball hit!)
    t = np.linspace(0, 0.22, int(SR * 0.22), endpoint=False)
    noise = np.convolve(rng.normal(0, 1, len(t)), np.ones(10) / 10.0, mode="same")
    poof = noise * np.exp(-t * 22.0) * 0.45 + 0.35 * np.sin(2 * np.pi * (170 - 90 * t / 0.22) * t) * np.exp(-t * 18.0)
    _save_wav(sfx_dir / "snowball_poof.wav", poof)

    # 2. Cute rubbery bunny boing (pick up / drop bounce!)
    t = np.linspace(0, 0.24, int(SR * 0.24), endpoint=False)
    f = 340.0 + 360.0 * np.sin(np.pi * np.minimum(1.0, t / 0.16))
    ph = 2 * np.pi * np.cumsum(f) / SR
    boing = 0.42 * np.sin(ph) * np.exp(-t * 11.5)
    _save_wav(sfx_dir / "bunny_boing.wav", boing)

    # 3. Gift pop sparkle!
    t = np.linspace(0, 0.36, int(SR * 0.36), endpoint=False)
    pop = (
        0.35 * np.sin(2 * np.pi * 880 * t) * np.exp(-t * 14.0)
        + 0.30 * np.sin(2 * np.pi * 1318.5 * np.maximum(0, t - 0.06)) * np.exp(-np.maximum(0, t - 0.06) * 12.0) * (t >= 0.06)
        + 0.25 * np.sin(2 * np.pi * 1760 * np.maximum(0, t - 0.12)) * np.exp(-np.maximum(0, t - 0.12) * 10.0) * (t >= 0.12)
    )
    _save_wav(sfx_dir / "gift_pop.wav", pop)

    # 4. Sleigh jingle shimmer!
    t = np.linspace(0, 0.65, int(SR * 0.65), endpoint=False)
    bells = np.zeros_like(t)
    for k, dt_s in enumerate((0.0, 0.12, 0.24, 0.36)):
        dt = np.maximum(0, t - dt_s)
        mask = (t >= dt_s).astype(float)
        bells += mask * (
            0.16 * np.sin(2 * np.pi * (2480 + k * 90) * dt)
            + 0.12 * np.sin(2 * np.pi * (3720 + k * 110) * dt)
            + 0.08 * np.sin(2 * np.pi * (5120 + k * 70) * dt)
        ) * np.exp(-dt * 14.0)
    _save_wav(sfx_dir / "sleigh_bells.wav", bells)


def ensure_audio(base_dir: Path | None = None) -> tuple[Path, Path]:
    root = Path(base_dir) if base_dir else Path(__file__).resolve().parent
    music_dir = root / "assets" / "music"
    sfx_dir = root / "assets" / "sfx"
    if not (music_dir / "05_sugar_plum.wav").exists():
        build_all_music_tracks(music_dir)
    if not (sfx_dir / "sleigh_bells.wav").exists():
        build_sfx(sfx_dir)
    return music_dir, sfx_dir


if __name__ == "__main__":
    md, sd = ensure_audio()
    print("Music tracks:", [f.name for f in sorted(md.glob("*.wav"))])
    print("SFX files:", [f.name for f in sorted(sd.glob("*.wav"))])

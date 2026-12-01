"""Original melancholic piano piece in E minor (royalty-free), in the mood of a slow prelude.

Left hand: soft repeated chords (eighth notes) with a slowly descending bass.
Right hand: a sparse, sighing melody. ~60 bpm.
Usage: python3 make_piano.py <seconds> <out.wav>
"""
import sys, wave
import numpy as np

SR = 44100
dur = float(sys.argv[1]) if len(sys.argv) > 1 else 40
out = sys.argv[2] if len(sys.argv) > 2 else "piano.wav"
n = int(SR * (dur + 4))
L = np.zeros(n); R = np.zeros(n)
rng = np.random.default_rng(3)
BEAT = 1.0  # seconds per quarter note (60 bpm)


def hz(m):
    return 440 * 2 ** ((m - 69) / 12)


def note(m, t0, length, vel, pan=0.5):
    """Simple piano-like tone: decaying harmonics, slight inharmonicity, soft attack."""
    f = hz(m)
    T = min(length + 1.8, 7.0)
    s = int(t0 * SR); e = min(n, s + int(T * SR))
    if s >= n:
        return
    t = np.arange(e - s) / SR
    decay = 0.9 + 0.012 * (m - 40)  # higher notes decay faster
    y = np.zeros_like(t)
    for k, a in enumerate([1.0, 0.45, 0.22, 0.12, 0.06, 0.03], start=1):
        fk = f * k * (1 + 0.0004 * k * k)
        y += a * np.sin(2 * np.pi * fk * t) * np.exp(-t * decay * (1 + 0.35 * k))
    env = (1 - np.exp(-t * 180))
    rel = np.clip((length + 0.25 - t) / 0.6, 0, 1) * 0.85 + 0.15  # damper after release
    y *= env * rel * vel
    L[s:e] += y * (1 - pan); R[s:e] += y * pan


# Chords per bar (4 beats each): left-hand voicing, bass note
bars = [
    ([55, 59, 64], 40),  # Em
    ([55, 59, 63], 40),  # Em(maj7) colour, D# sighing
    ([55, 57, 63], 47),  # B7-ish
    ([54, 57, 62], 45),  # D/A -> Am7 feel
    ([52, 57, 60], 45),  # Am
    ([52, 55, 60], 48),  # C
    ([51, 54, 59], 47),  # B
    ([51, 54, 57], 47),  # B7
    ([55, 59, 64], 40),  # Em
    ([55, 60, 64], 48),  # C
    ([54, 57, 60], 45),  # Am6
    ([51, 54, 59], 47),  # B
]
# Melody (midi, start beat within piece, length in beats)
mel = [
    (71, 0, 3), (72, 3, 0.5), (71, 3.5, 0.5),
    (71, 4, 3), (72, 7, 0.5), (71, 7.5, 0.5),
    (71, 8, 2), (69, 10, 2),
    (69, 12, 3), (71, 15, 0.5), (69, 15.5, 0.5),
    (69, 16, 2), (67, 18, 2),
    (67, 20, 3), (69, 23, 0.5), (67, 23.5, 0.5),
    (66, 24, 2), (71, 26, 2),
    (75, 28, 2), (72, 30, 1), (71, 31, 1),
    (71, 32, 3), (72, 35, 0.5), (76, 35.5, 0.5),
    (76, 36, 2), (72, 38, 2),
    (72, 40, 2), (71, 42, 1), (69, 43, 1),
    (71, 44, 4),
]

total_beats = int(dur / BEAT)
for b in range(0, total_beats, 4):
    chord, bass = bars[(b // 4) % len(bars)]
    note(bass, b * BEAT, 4 * BEAT, 0.22, 0.4)
    for e8 in range(8):
        tb = b + e8 * 0.5
        if tb >= total_beats:
            break
        v = 0.07 + 0.015 * np.sin(e8 / 8 * np.pi) + rng.uniform(-0.008, 0.008)
        for j, m in enumerate(chord):
            note(m, tb * BEAT + j * 0.004, 0.5 * BEAT, v, 0.35 + 0.1 * j)

for m, sb, lb in mel:
    if sb >= total_beats:
        break
    note(m, sb * BEAT + 0.02, lb * BEAT, 0.26, 0.6)

# Reverb (convolution with decaying noise)
ir_len = int(2.6 * SR); it = np.arange(ir_len) / SR
def reverb(x, seed):
    ir = np.random.default_rng(seed).standard_normal(ir_len) * np.exp(-it * 2.4)
    ir[0] = 0; ir /= np.sqrt((ir ** 2).sum())
    size = 1 << int(np.ceil(np.log2(len(x) + ir_len)))
    y = np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(ir, size), size)[: len(x)]
    return 0.7 * x + 0.3 * y
L = reverb(L, 1); R = reverb(R, 2)
L = L[: int(SR * dur)]; R = R[: int(SR * dur)]
t = np.arange(len(L)) / SR
fade = np.minimum(1, np.minimum(t / 1.5, (dur - t) / 4.0)).clip(0, 1)
L *= fade; R *= fade
peak = max(np.abs(L).max(), np.abs(R).max())
st = (np.stack([L, R], 1) / peak * 0.89 * 32767).astype(np.int16)
with wave.open(out, "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes(st.tobytes())
print("wrote", out)

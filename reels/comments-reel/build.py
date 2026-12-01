"""Build the comments reel: video/photo backgrounds + timed text overlays + piano.

Text PNGs come from text.html (t-00 is the vignette, t-01.. are cards).
Usage: python3 build.py <audio.wav>  (rain + fire ambience)
"""
import subprocess, sys

FADE = 0.6       # background crossfade
TF = 0.35        # text fade in/out
cards = [1.9] * 16 + [2.8, 3.2, 5.4]   # durations of text cards
starts = [sum(cards[:i]) for i in range(len(cards))]
TOTAL = sum(cards)

# background segments: (source, card index where it starts, source start time)
# optional 4th value: playback speed (<1 = slower)
segs = [("clouds.mp4", 0, 0), ("hands1.mp4", 3, 1), ("clouds.mp4", 6, 9),
        ("hands2.mp4", 9, 0), ("hands1.mp4", 12, 10), ("road.mp4", 16, 0, 0.85)]
bounds = [starts[s[1]] for s in segs] + [TOTAL]

grade = "eq=saturation=0.8:brightness=-0.04,colorbalance=rs=0.05:bs=-0.05:rm=0.03:bm=-0.03"
inputs, f = [], []
for i, seg in enumerate(segs):
    src, _, ss = seg[:3]; speed = seg[3] if len(seg) > 3 else 1.0
    a = bounds[i] - (FADE / 2 if i else 0)
    b = bounds[i + 1] + (FADE / 2 if i < len(segs) - 1 else 0)
    L = b - a
    fr = int(L * 30) + 1
    if src.endswith(".jpg"):
        path = src if src == "candles.jpg" else f"bg/{src}"
        inputs += ["-loop", "1", "-framerate", "30", "-t", f"{L:.3f}", "-i", path]
        f.append(f"[{i}:v]scale=1188:2112:force_original_aspect_ratio=increase,crop=1188:2112,"
                 f"zoompan=z='1+0.06*on/{fr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1080x1920:fps=30,"
                 f"{grade},format=yuv420p,setsar=1[b{i}]")
    else:
        inputs += ["-ss", str(ss), "-t", f"{L*speed+0.1:.3f}", "-i", f"bg/{src}"]
        f.append(f"[{i}:v]setpts=PTS/{speed},fps=30,scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
                 f"trim=duration={L:.3f},setpts=PTS-STARTPTS,{grade},format=yuv420p,setsar=1[b{i}]")
last = "b0"
for i in range(1, len(segs)):
    f.append(f"[{last}][b{i}]xfade=transition=fade:duration={FADE}:offset={bounds[i]-FADE/2:.3f}[bx{i}]")
    last = f"bx{i}"

n_bg = len(segs)
inputs += ["-loop", "1", "-framerate", "30", "-t", f"{TOTAL:.3f}", "-i", "text/t-00.png"]
f.append(f"[{last}][{n_bg}:v]overlay=0:0:format=auto[v0]")
last = "v0"
for k, (st, d) in enumerate(zip(starts, cards)):
    idx = n_bg + 1 + k
    inputs += ["-loop", "1", "-framerate", "30", "-t", f"{d:.3f}", "-i", f"text/t-{k+1:02d}.png"]
    out_fade = "" if k == len(cards) - 1 else f",fade=t=out:st={d-TF:.3f}:d={TF}:alpha=1"
    f.append(f"[{idx}:v]format=rgba,fade=t=in:st=0:d={TF}:alpha=1{out_fade},setpts=PTS+{st:.3f}/TB[t{k}]")
    f.append(f"[{last}][t{k}]overlay=0:0:eof_action=pass:format=auto[v{k+1}]")
    last = f"v{k+1}"
f.append(f"[{last}]format=yuv420p[vout]")

piano = sys.argv[1]
inputs += ["-i", piano]
aidx = n_bg + 1 + len(cards)
f.append(f"[{aidx}:a]atrim=duration={TOTAL:.3f},loudnorm=I=-20:TP=-2:LRA=7,afade=t=out:st={TOTAL-3.5:.3f}:d=3.5[a]")

subprocess.run(["ffmpeg", "-y", "-loglevel", "error"] + inputs +
               ["-filter_complex", ";".join(f), "-map", "[vout]", "-map", "[a]", "-t", f"{TOTAL:.3f}",
                "-r", "30", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "comments-reel.mp4"], check=True)
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", "comments-reel.mp4", "-an", "-c:v", "copy",
                "comments-reel-silent.mp4"], check=True)
print("total", TOTAL)

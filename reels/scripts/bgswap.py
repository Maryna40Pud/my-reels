"""Replace the room behind the speaker with Kyiv footage for the first seconds.
Usage: bgswap.py main.mp4 kyiv.mp4 model.tflite out_intro.mp4 [seconds]
Writes a silent video of the first `seconds` of main with the background swapped,
fading back to the original room over the last 1.5 s. Burned-in captions are kept."""
import subprocess
import sys

import cv2
import mediapipe as mp
import numpy as np

main, kyiv, model, out = sys.argv[1:5]
SECS = float(sys.argv[5]) if len(sys.argv) > 5 else 9.0
W, H, FPS = 1080, 1920, 30
N = int(SECS * FPS)
FADE = int(1.5 * FPS)


def reader(path, vf):
    cmd = ["ffmpeg", "-v", "error", "-i", path, "-t", str(SECS), "-vf", vf,
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    return subprocess.Popen(cmd, stdout=subprocess.PIPE)


rm = reader(main, f"scale={W}:{H},fps={FPS}")
# cover-scale Kyiv clip, slow push-in for a bit of life
rk = reader(kyiv, f"scale=-2:{H},crop={W}:{H},fps={FPS}")
wr = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                       "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264",
                       "-crf", "14", "-preset", "medium", "-pix_fmt", "yuv420p", out],
                      stdin=subprocess.PIPE)

opts = mp.tasks.vision.ImageSegmenterOptions(
    base_options=mp.tasks.BaseOptions(model_asset_path=model),
    running_mode=mp.tasks.vision.RunningMode.VIDEO,
    output_confidence_masks=True)
seg = mp.tasks.vision.ImageSegmenter.create_from_options(opts)

big = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13))
grow = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))
shrink = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))
box = cv2.getStructuringElement(cv2.MORPH_RECT, (61, 61))
near = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
prev = None
last_k = None
for i in range(N):
    buf = rm.stdout.read(W * H * 3)
    if len(buf) < W * H * 3:
        break
    f = np.frombuffer(buf, np.uint8).reshape(H, W, 3)
    kb = rk.stdout.read(W * H * 3)
    if len(kb) == W * H * 3:
        last_k = np.frombuffer(kb, np.uint8).reshape(H, W, 3)
    k = last_k

    res = seg.segment_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=f.copy()),
                                int(i * 1000 / FPS))
    person = 1.0 - res.confidence_masks[0].numpy_view().squeeze()
    person = cv2.resize(person, (W, H), interpolation=cv2.INTER_LINEAR)
    person = cv2.GaussianBlur(person, (0, 0), 2.5)
    person = np.clip((person - 0.35) / 0.4, 0, 1)  # tighten the edge
    person = cv2.erode(person, shrink)
    # bright bluish TV glow is never her (warm skin, coral top, dark hair)
    fi = f.astype(np.int16)
    blue = ((fi[..., 2] - fi[..., 0] > 25) & (fi[..., 2] > 110)).astype(np.float32)
    blue = cv2.GaussianBlur(cv2.dilate(blue, near), (0, 0), 2.0)
    person = person * (1 - np.clip(blue, 0, 1))
    if prev is not None:
        person = 0.6 * person + 0.4 * prev  # calm frame-to-frame flicker
    prev = person

    # burned-in captions: thin white strokes (+ their dark outline)
    # pure-white strokes that sit right next to the black caption outline,
    # only in the band where captions are drawn
    mn = f.min(axis=2)
    white = ((mn > 232) & (f.max(axis=2).astype(int) - mn < 30)).astype(np.uint8)
    dark = cv2.dilate((f.max(axis=2) < 45).astype(np.uint8), near)
    white &= dark
    white[:300] = 0
    white[820:] = 0
    blobs = cv2.morphologyEx(white, cv2.MORPH_OPEN, big)
    strokes = white & (1 - blobs)
    # drop isolated specks: keep components only if the band has lots of strokes nearby
    dens = cv2.blur(strokes.astype(np.float32), (61, 31))
    strokes = strokes & (dens > 0.06).astype(np.uint8)
    text = cv2.dilate(strokes, grow).astype(np.float32)
    text = cv2.GaussianBlur(text, (0, 0), 1.0)

    # pink title card at the very start: keep the whole box with its text
    pink = ((fi[..., 0] > 190) & (fi[..., 1] < 90) & (fi[..., 2] > 90)).astype(np.uint8)
    if pink.sum() > 5000:
        pink = cv2.morphologyEx(pink, cv2.MORPH_CLOSE, box)
        pink = cv2.morphologyEx(pink, cv2.MORPH_OPEN, near)
        text = np.maximum(text, cv2.GaussianBlur(cv2.dilate(pink, near).astype(np.float32), (0, 0), 1.5))
    keep = np.maximum(person, text)[..., None]
    bg = cv2.GaussianBlur(k, (0, 0), 1.5).astype(np.float32) * 0.8
    comp = f.astype(np.float32) * keep + bg * (1 - keep)

    a = 1.0 if i < N - FADE else (N - i) / FADE  # fade back to the real room
    a = a * a * (3 - 2 * a)
    outf = comp * a + f.astype(np.float32) * (1 - a)
    wr.stdin.write(np.clip(outf, 0, 255).astype(np.uint8).tobytes())
    if i % 60 == 0:
        print("frame", i, flush=True)

wr.stdin.close()
wr.wait()
rm.kill()
rk.kill()
print("done", i + 1)

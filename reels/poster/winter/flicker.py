"""Make a looping video where candle flames and fairy lights flicker.
usage: python3 flicker.py <poster.png> <bg_offset_y> <out.mp4> [seconds]
The mask is taken from xmas_bg.png (background only), so text is not affected."""
import sys, subprocess, numpy as np
from PIL import Image, ImageFilter
poster, off, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
SEC = float(sys.argv[4]) if len(sys.argv) > 4 else 8
FPS = 25; N = int(SEC*FPS)
base = np.asarray(Image.open(poster).convert('RGB')).astype(np.float32)
H, W, _ = base.shape
bg = Image.open('xmas_bg.png').convert('RGB')
bgc = np.asarray(bg.crop((0, off, W, off+H))).astype(np.float32)
r, g, b = bgc[..., 0], bgc[..., 1], bgc[..., 2]
lum = (r+g+b)/3
core = np.clip((lum-185)/50, 0, 1) * np.clip((r-b-40)/60, 0, 1)      # bright warm pixels
inner = np.zeros((H, W), np.float32); inner[66:H-66, 66:W-66] = 1        # inside the snowy frame
core *= inner
cimg = Image.fromarray((core*255).astype(np.uint8))
halo = np.asarray(cimg.filter(ImageFilter.GaussianBlur(14))).astype(np.float32)/255
halo2 = np.asarray(cimg.filter(ImageFilter.GaussianBlur(40))).astype(np.float32)/255
warm = np.array([255, 190, 110], np.float32)
# smooth flicker field: per-cell oscillators, bilinear-upscaled (no hard cell edges)
rng = np.random.default_rng(7)
cs = 40; gh, gw = H//cs+2, W//cs+2
ph = rng.random((3, gh, gw))*2*np.pi
fr = rng.integers(1, 4, (3, gh, gw))
def f(t):
    a = 2*np.pi*t/N
    v = np.sin(fr[0]*a*4+ph[0])*.5 + np.sin(fr[1]*a*7+ph[1])*.3 + np.sin(fr[2]*a*13+ph[2])*.2
    im = Image.fromarray(((v+1)*127.5).astype(np.uint8)).resize((gw*cs, gh*cs), Image.BILINEAR)
    return np.asarray(im).astype(np.float32)[:H, :W]/127.5-1
proc = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                         '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', '-preset', 'medium', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
for t in range(N):
    v = f(t)                                   # -1..1
    img = base*(1 + 0.18*core[..., None]*v[..., None])
    img += warm*(halo*(0.55+0.45*v))[..., None]*0.55
    img += warm*(halo2*(0.5+0.5*v))[..., None]*0.22
    proc.stdin.write(np.clip(img, 0, 255).astype(np.uint8).tobytes())
proc.stdin.close(); proc.wait()
print('ok', out, N, 'frames')

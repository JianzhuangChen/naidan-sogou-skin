import sys, os
from PIL import Image, ImageDraw
src, idx, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
im = Image.open(src); im.seek(idx); im = im.convert('RGB')
W, H = im.size
k = 640 / max(W, H)
big = im.resize((int(W*k), int(H*k)), Image.LANCZOS)
d = ImageDraw.Draw(big)
step = 10 if max(W,H) < 200 else 20
for x in range(0, W, step):
    d.line((x*k, 0, x*k, big.height), fill=(0,255,255) if x % (step*5)==0 else (90,90,90), width=1)
    if x % (step*5) == 0: d.text((x*k+2, 2), str(x), fill=(0,255,255))
for y in range(0, H, step):
    d.line((0, y*k, big.width, y*k), fill=(0,255,255) if y % (step*5)==0 else (90,90,90), width=1)
    if y % (step*5) == 0: d.text((2, y*k+2), str(y), fill=(0,255,255))
big.save(out); print(out, W, H)

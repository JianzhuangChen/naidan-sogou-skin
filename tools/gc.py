"""GrabCut 抠图：用人工标注的外/内多边形初始化。用法: gc.py spec.json outdir"""
import sys, os, json
import numpy as np, cv2
from PIL import Image, ImageDraw

def run(spec, outdir, K=3):
    im = Image.open(spec['src']); im.seek(spec['frame']); rgb = im.convert('RGB')
    W, H = rgb.size
    big = rgb.resize((W*K, H*K), Image.LANCZOS)
    img = cv2.cvtColor(np.asarray(big), cv2.COLOR_RGB2BGR)
    mask = np.full((H*K, W*K), cv2.GC_BGD, np.uint8)
    sc = lambda poly: np.array([[x*K, y*K] for x, y in poly], np.int32)
    cv2.fillPoly(mask, [sc(spec['outer'])], cv2.GC_PR_FGD)
    for p in spec.get('bg', []): cv2.fillPoly(mask, [sc(p)], cv2.GC_BGD)
    cv2.fillPoly(mask, [sc(spec['inner'])], cv2.GC_FGD)
    for p in spec.get('fg', []): cv2.fillPoly(mask, [sc(p)], cv2.GC_FGD)
    bgd = np.zeros((1, 65), np.float64); fgd = np.zeros((1, 65), np.float64)
    cv2.grabCut(img, mask, None, bgd, fgd, 6, cv2.GC_INIT_WITH_MASK)
    m = np.where((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)
    # 只保留最大连通块 + 填洞 + 平滑
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    if n > 1:
        keep = 1 + np.argmax(st[1:, cv2.CC_STAT_AREA]); m = np.where(lab == keep, 255, 0).astype(np.uint8)
    cnts, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    m = np.zeros_like(m); cv2.drawContours(m, cnts, -1, 255, -1)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
    m = cv2.GaussianBlur(m, (0, 0), 1.6)
    m = np.clip((m.astype(float) - 128) * 2.2 + 128, 0, 255).astype(np.uint8)  # 收紧羽化，留一点抗锯齿
    rgba = np.dstack([np.asarray(big), m])
    out = Image.fromarray(rgba, 'RGBA')
    bb = out.getchannel('A').point(lambda v: 255 if v > 8 else 0).getbbox()
    out = out.crop(bb)
    out.save(os.path.join(outdir, f"cut_{spec['name']}.png"))
    # 检查图：粉底 + 绿线标注
    chk = Image.new('RGBA', big.size, (255, 105, 180, 255)); chk.alpha_composite(Image.fromarray(rgba, 'RGBA'))
    d = ImageDraw.Draw(chk)
    d.line([(x*K, y*K) for x, y in spec['outer'] + spec['outer'][:1]], fill=(0, 200, 0, 255), width=2)
    d.line([(x*K, y*K) for x, y in spec['inner'] + spec['inner'][:1]], fill=(0, 0, 255, 255), width=2)
    chk.thumbnail((520, 520)); return chk

if __name__ == '__main__':
    specs = json.load(open(sys.argv[1])); outdir = sys.argv[2]
    only = sys.argv[3:]
    chks = [run(s, outdir) for s in specs if not only or s['name'] in only]
    cols = min(3, len(chks)); rows = (len(chks) + cols - 1) // cols
    sheet = Image.new('RGB', (cols*525, rows*525), 'white')
    for i, c in enumerate(chks): sheet.paste(c.convert('RGB'), ((i % cols)*525, (i // cols)*525))
    sheet.save(os.path.join(outdir, 'check.png'))

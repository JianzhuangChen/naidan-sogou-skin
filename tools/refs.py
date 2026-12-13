#!/usr/bin/env python3
"""参考帧预处理：从奶蛋原版 GIF 中逐帧提取轮廓、"不计分"区域（背后的柱子）、眼睛和嘴的位置。

用法：python3 tools/refs.py <GIF 目录> <输出 npz>
GIF 目录中放原始表情动图（不入库），文件名前缀对应 GIFS 里的键。
"""
import os, sys, glob
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

GIFS = {  # 前缀 -> 表情类别（决定用哪组表情参数去拟合）
    "community-naiwa-402289cf0cd2": "walk",     # 往前探 / 走路
    "dot-naiwa-1079": "laugh",                  # 抱肚大笑
    "github-naiwa-803c3f01fceb": "angry",       # 生气叉腰
    "community-naiwa-e6e840bc03bd": "glance",   # 偷偷瞄
    "community-naiwa-32bb5bf44bcd": "frown",    # 歪头皱眉
    "dot-naiwa-1076": "wiggle",                 # 左右扭动
    "dot-naiwa-1081": "turn",                   # 摇晃转身
}
H_WORK = 120  # 对比用的工作分辨率（高度）


def pick_file(src, prefix):
    fs = sorted(glob.glob(os.path.join(src, prefix + "*")))
    fs = [f for f in fs if "poster" not in f]
    # 取像素最多的版本
    return max(fs, key=lambda f: Image.open(f).size[0] * Image.open(f).size[1])


def body_mask(rgb):
    hsv = np.asarray(Image.fromarray(rgb).convert("HSV")).astype(int)
    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    m = (h >= 12) & (h <= 42) & (s >= 70) & (v >= 55)
    m = ndi.binary_opening(m, iterations=1)
    m = ndi.binary_closing(m, iterations=2)
    lab, n = ndi.label(m)
    if n == 0:
        return m
    Hh, W = m.shape
    sizes = ndi.sum(m, lab, range(1, n + 1))
    keep = 1 + int(np.argmax(sizes))
    m = lab == keep
    return ndi.binary_fill_holes(m)


def pillar_dontcare(m):
    """背后柱子：顶部几行里的黄色列范围；往下直到头部比柱子宽为止，这段区域不计分。"""
    Hh, W = m.shape
    top = m[:3].any(0)
    care = np.ones_like(m)
    if top.sum() < 3:
        return care
    xs = np.nonzero(top)[0]
    x0, x1 = xs.min(), xs.max()
    pad = max(2, int(0.03 * W))
    ycut = 0
    for y in range(Hh):
        row = np.nonzero(m[y])[0]
        if row.size and row.min() < x0 - pad and row.max() > x1 + pad:
            ycut = y
            break
    care[:ycut + 2, max(0, x0 - pad):x1 + pad + 1] = False
    return care


def features(rgb, m):
    """眼睛：轮廓内两个大小相近、高度相近的深色圆斑；嘴：两眼之间下方的深色区域。"""
    v = np.asarray(Image.fromarray(rgb).convert("HSV"))[..., 2].astype(float)
    inner = ndi.binary_erosion(m, iterations=3)
    if inner.sum() < 50:
        return None, None
    med = np.median(v[inner])
    dark = inner & (v < 0.55 * med)
    lab, n = ndi.label(dark)
    if n == 0:
        return None, None
    ys, xs = np.nonzero(m)
    by0, by1, bx0, bx1 = ys.min(), ys.max(), xs.min(), xs.max()
    bh, bw = by1 - by0 + 1, bx1 - bx0 + 1
    comps = []
    for i, sl in enumerate(ndi.find_objects(lab), 1):
        area = int((lab[sl] == i).sum())
        if area < 3:
            continue
        cy, cx = ndi.center_of_mass(lab == i)
        hgt = sl[0].stop - sl[0].start; wid = sl[1].stop - sl[1].start
        comps.append(dict(cx=cx, cy=cy, area=area, w=wid, h=hgt))
    def open_mouth():
        """眼睛看不到时（大笑），把身体上部最大的深色区域当作张开的嘴。"""
        cand = [c for c in comps if c["cy"] < by0 + 0.75 * bh and c["w"] > 0.15 * bw and c["area"] > 0.004 * bw * bh]
        if not cand:
            return None
        c = max(cand, key=lambda c: c["area"])
        return (c["cx"], c["cy"], c["w"], c["h"])

    best, eyes = None, None
    for i in range(len(comps)):
        for j in range(i + 1, len(comps)):
            a, b = comps[i], comps[j]
            if a["cx"] > b["cx"]:
                a, b = b, a
            dx = b["cx"] - a["cx"]; dy = abs(b["cy"] - a["cy"])
            if not (0.12 * bw < dx < 0.6 * bw and dy < 0.12 * bh):
                continue
            ratio = min(a["area"], b["area"]) / max(a["area"], b["area"])
            round_ = min(a["w"], a["h"]) / max(a["w"], a["h"]) + min(b["w"], b["h"]) / max(b["w"], b["h"])
            if ratio < 0.3 or round_ < 0.8:
                continue
            score = ratio + 0.5 * round_ + 0.002 * (a["area"] + b["area"]) - dy / bh
            if best is None or score > best:
                best, eyes = score, (a, b)
    mouth = None
    if not eyes:
        return None, open_mouth()
    if eyes:
        a, b = eyes
        if (a["cy"] + b["cy"]) / 2 > by0 + 0.7 * bh:   # 眼睛不可能在身体下部，判为误检
            return None, open_mouth()
        ey = (a["cy"] + b["cy"]) / 2
        sp = b["cx"] - a["cx"]
        # 嘴：两眼下方的窄带里“比周围暗”的区域（嘴是浅沟，不一定是深色）
        y0, y1 = int(ey + 0.15 * sp), int(min(by1, ey + 0.95 * sp))
        x0, x1 = int(a["cx"]), int(b["cx"]) + 1
        if y1 > y0 + 2 and x1 > x0 + 2:
            dv = ndi.gaussian_filter(v, 3 + sp * 0.06) - v
            band = np.zeros_like(m)
            band[y0:y1, x0:x1] = True
            cand = band & inner & (dv > 0.06 * med)
            labm, nm = ndi.label(cand)
            if nm:
                sizes = ndi.sum(cand, labm, range(1, nm + 1))
                k = 1 + int(np.argmax(sizes))
                if sizes[k - 1] >= 4:
                    yy, xx = np.nonzero(labm == k)
                    if xx.max() - xx.min() >= 0.25 * sp:
                        mouth = (float(xx.mean()), float(yy.mean()), float(xx.max() - xx.min() + 1), float(yy.max() - yy.min() + 1))
        eyes = [(a["cx"], a["cy"], np.sqrt(a["area"] / np.pi)), (b["cx"], b["cy"], np.sqrt(b["area"] / np.pi))]
    return eyes, mouth


def main(src, out):
    recs = []
    for prefix, kind in GIFS.items():
        f = pick_file(src, prefix)
        im = Image.open(f)
        for i in range(im.n_frames):
            im.seek(i)
            rgb0 = np.asarray(im.convert("RGB"))
            k = H_WORK / rgb0.shape[0]
            W = round(rgb0.shape[1] * k)
            m0 = body_mask(rgb0)
            care0 = pillar_dontcare(m0)
            eyes, mouth = features(rgb0, m0)
            rgb = np.asarray(Image.fromarray(rgb0).resize((W, H_WORK), Image.LANCZOS))
            m = np.asarray(Image.fromarray(m0.astype(np.uint8) * 255).resize((W, H_WORK), Image.BOX)) > 127
            care = np.asarray(Image.fromarray(care0.astype(np.uint8) * 255).resize((W, H_WORK), Image.NEAREST)) > 127
            sc = lambda t: None if t is None else [tuple(float(x) * k for x in e) for e in t] if isinstance(t, list) else tuple(float(x) * k for x in t)
            recs.append(dict(gif=prefix, kind=kind, frame=i, rgb=rgb, mask=m, care=care, eyes=sc(eyes), mouth=sc(mouth)))
        print(prefix, kind, im.n_frames, "frames")
    np.save(out, np.array(recs, dtype=object), allow_pickle=True)
    n_eye = sum(r["eyes"] is not None for r in recs)
    n_mouth = sum(r["mouth"] is not None for r in recs)
    print(f"total {len(recs)} frames, eyes found {n_eye}, mouth found {n_mouth}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

#!/usr/bin/env python3
"""逐帧对比图：左 = 原版 GIF 帧，右 = 按拟合姿态渲染的奶蛋模型。

用法：python3 tools/compare_frames.py <refs.npy> <fits.npy> <shape.json|-> <输出目录> [每 N 帧取一帧]
"""
import os, sys, json
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from naidan_model import Naidan, DEFAULT, render_view
import fit

KIND_FACE = {  # 表情类别 -> 渲染时用的五官参数
    "walk": {}, "wiggle": {}, "turn": {},
    "glance": dict(gaze=(-1.5, 0.1), sclera=True, iris_size=0.72, eye_r=0.11, mouth="line"),
    "frown": dict(mouth="crooked", gaze=(-0.4, 0.3)),
    "angry": dict(eye_mode="angry", mouth="frown", mouth_curve=1.5, mouth_w=0.19, eye_r=0.095),
    "laugh": dict(mouth="open", eye_mode="none", mouth_y=0.40, open_hw=0.31, open_depth=0.42,
                  open_lip=0.05, open_corner=0.45, cheeks=0.08),
}


def main(refs_path, fits_path, shape_path, outdir, every=1):
    recs = list(np.load(refs_path, allow_pickle=True))
    fits = list(np.load(fits_path, allow_pickle=True))
    shape = {k: DEFAULT[k] for k in DEFAULT}
    if shape_path != "-":
        sh = json.load(open(shape_path))["shape"]
        shape.update({k: tuple(v) if isinstance(v, list) else v for k, v in sh.items()})
    os.makedirs(outdir, exist_ok=True)
    by_gif = {}
    for r, f in zip(recs, fits):
        if r["frame"] % every:
            continue
        by_gif.setdefault(r["gif"], []).append((r, f))
    for gif, items in by_gif.items():
        tiles = []
        for r, f in items:
            H, W = r["mask"].shape
            k = H / fit.H_FIT
            pose = np.array(f["pose"])
            kw = dict(shape); kw.update(fit.KIND_EXPR.get(r["kind"], {})); kw.update(KIND_FACE.get(r["kind"], {}))
            if r["kind"] == "laugh" and r["eyes"]:
                # 大笑 GIF 首尾是闭嘴微笑
                kw.update(mouth="smile", eye_mode="open", mouth_y=DEFAULT["mouth_y"] if "mouth_y" not in shape else shape["mouth_y"])
            kw.update(roll=pose[3], yaw=pose[4], pitch=pose[5], squash=float(np.clip(pose[6], 0.75, 1.15)), arm_angle=pose[7])
            m = Naidan(**kw)
            ren = render_view(m, W, H, pose[0] * k, pose[1] * k, pose[2] * k, ss=2)
            ref = Image.fromarray(r["rgb"]).convert("RGBA")
            bg = Image.new("RGBA", (W, H), (60, 60, 70, 255)); bg.alpha_composite(ren)
            tile = Image.new("RGB", (2 * W + 4, H + 14), "white")
            tile.paste(ref.convert("RGB"), (0, 14)); tile.paste(bg.convert("RGB"), (W + 4, 14))
            ImageDraw.Draw(tile).text((2, 1), f"#{r['frame']} IoU {f['iou']:.2f}", fill=(0, 0, 0))
            tiles.append(tile)
        cols = 4
        tw, th = max(t.width for t in tiles), max(t.height for t in tiles)
        rows = (len(tiles) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * (tw + 6), rows * (th + 6)), "white")
        for i, t in enumerate(tiles):
            sheet.paste(t, ((i % cols) * (tw + 6), (i // cols) * (th + 6)))
        kind = items[0][0]["kind"]
        sheet.save(os.path.join(outdir, f"cmp_{kind}.png"))
        print("saved", kind, len(tiles), flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5]) if len(sys.argv) > 5 else 1)

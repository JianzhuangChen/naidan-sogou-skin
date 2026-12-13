#!/usr/bin/env python3
"""用原版 GIF 的每一帧拟合奶蛋模型。

  1. 每帧拟合姿态（缩放、位置、歪头、转身、俯仰、压扁、小手角度）
  2. 在训练子集上交替优化共享的体型/五官位置参数
  3. 用最终体型拟合全部帧，输出指标（轮廓 IoU、五官位置误差）和逐帧对比数据

用法：
  python3 tools/fit.py shape  <refs.npy> <out.json>     # 优化体型参数
  python3 tools/fit.py frames <refs.npy> <shape.json> <out.npy>   # 用给定体型拟合全部帧
"""
import os, sys, json, math, time
import numpy as np
from PIL import Image
from scipy.optimize import minimize

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from naidan_model import Naidan, DEFAULT, F, EXPRESSIONS

H_FIT = 60

# 表情类别 -> 固定的表情参数（只影响轮廓的部分：手的姿势等）
KIND_EXPR = {
    "walk": {}, "wiggle": {}, "glance": {}, "frown": {}, "turn": {},
    "angry": dict(arm_pose="hips"),
    "laugh": dict(arm_pose="belly", mouth="open", eye_mode="none", mouth_y=0.40, open_hw=0.31, open_depth=0.42),
}

# 共享体型参数：名称、初值来源、下界、上界
SHAPE_KEYS = [
    ("body_lo_y", -0.40, 0.0), ("body_lo_r.0", 0.7, 1.2), ("body_lo_r.1", 0.5, 1.0), ("body_lo_r.2", 0.6, 1.1),
    ("body_up_y", 0.05, 0.45), ("body_up_r.0", 0.55, 1.0), ("body_up_r.1", 0.5, 1.0), ("body_up_r.2", 0.5, 1.0),
    ("body_k", 0.2, 0.7), ("body_lo_rb", 0.35, 1.0),
    ("arm_x", 0.65, 1.0), ("arm_thick", 0.07, 0.2), ("arm_len", 0.15, 0.4), ("arm_y", -0.3, 0.3),
    ("feet_x", 0.22, 0.42), ("feet_y", -1.0, -0.8), ("feet_r.0", 0.12, 0.22), ("feet_r.1", 0.08, 0.14),
    ("eye_y", 0.25, 0.6), ("eye_dx", 0.2, 0.45), ("mouth_y", 0.05, 0.4),
]


def get_shape(p):
    out = []
    for k, lo, hi in SHAPE_KEYS:
        if "." in k:
            name, i = k.split("."); out.append(p[name][int(i)])
        else:
            out.append(p[k])
    return np.array(out, float)


def set_shape(vec):
    p = {}
    for (k, lo, hi), v in zip(SHAPE_KEYS, vec):
        v = float(np.clip(v, lo, hi))
        if "." in k:
            name, i = k.split(".")
            arr = list(p.get(name, DEFAULT[name])); arr[int(i)] = v; p[name] = tuple(arr)
        else:
            p[k] = v
    return p


# ---------------- 轮廓渲染（软边缘） ----------------
def silhouette(model, W, H, s, tx, ty, nz=20):
    """正交投影轮廓：沿 z 均匀采样取 SDF 最小值（一次向量化算完），再转成软边覆盖度。"""
    us, vs = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5)
    x = ((us - tx) / s).ravel().astype(F)
    y = ((ty - vs) / s).ravel().astype(F)
    cov = np.zeros(x.size, F)
    sel = np.nonzero((np.abs(x) < 1.6) & (np.abs(y) < 1.5))[0]
    if sel.size:
        zs = np.linspace(-1.25, 1.25, nz).astype(F)
        n = sel.size
        p = np.empty((nz, n, 3), F)
        p[..., 0] = x[sel]; p[..., 1] = y[sel]; p[..., 2] = zs[:, None]
        d = model.body_world(p.reshape(-1, 3)).reshape(nz, n)
        k = d.argmin(0)
        mind = d[k, np.arange(n)]
        # 在最近采样点附近再细化一次（黄金分割式的三点抛物线近似）
        z0 = zs[k]
        step = zs[1] - zs[0]
        q = np.stack([np.stack([x[sel], y[sel], z0 + o], -1) for o in (-step / 2, step / 2)], 0)
        d2 = model.body_world(q.reshape(-1, 3)).reshape(2, n)
        mind = np.minimum(mind, d2.min(0))
        cov[sel] = np.clip(0.5 - mind * s, 0, 1)
    return cov.reshape(H, W)


def frame_targets(rec):
    H0 = rec["mask"].shape[0]
    k = H_FIT / H0
    W = round(rec["mask"].shape[1] * k)
    m = np.asarray(Image.fromarray(rec["mask"].astype(np.uint8) * 255).resize((W, H_FIT), Image.BOX)).astype(float) / 255
    care = np.asarray(Image.fromarray(rec["care"].astype(np.uint8) * 255).resize((W, H_FIT), Image.BOX)).astype(float) / 255 > 0.99
    eyes = [(e[0] * k, e[1] * k) for e in rec["eyes"]] if rec["eyes"] else None
    mouth = (rec["mouth"][0] * k, rec["mouth"][1] * k) if rec["mouth"] else None
    return dict(m=m, care=care, eyes=eyes, mouth=mouth, W=W, H=H_FIT)


POSE_KEYS = ["s", "tx", "ty", "roll", "yaw", "pitch", "squash", "arm_angle"]


_ANCHORS = {}


def make_model(shape, kind, pose):
    kw = dict(shape)
    kw.update(KIND_EXPR.get(kind, {}))
    key = tuple(sorted((k, str(v)) for k, v in kw.items()))
    kw.update(roll=pose[3], yaw=pose[4], pitch=pose[5], squash=float(np.clip(pose[6], 0.75, 1.15)),
              arm_angle=pose[7])
    if key not in _ANCHORS:
        if len(_ANCHORS) > 64:
            _ANCHORS.clear()
        m = Naidan(lite=True, **kw)
        _ANCHORS[key] = (m.eyes, m._mz)
        return m
    return Naidan(lite=True, anchors=_ANCHORS[key], **kw)


def frame_loss(shape, kind, pose, tg, detail=False):
    s, tx, ty = pose[0], pose[1], pose[2]
    if s <= 5:
        return 9.0
    model = make_model(shape, kind, pose)
    cov = silhouette(model, tg["W"], tg["H"], s, tx, ty)
    c = tg["care"]
    a, b = cov[c], tg["m"][c]
    iou = np.minimum(a, b).sum() / max(np.maximum(a, b).sum(), 1e-6)
    loss = 1 - iou
    lm = model.landmarks()
    eye_err = mouth_err = None
    if tg["eyes"]:
        (e0, v0), (e1, v1) = lm[0], lm[1]
        sp = abs(tg["eyes"][1][0] - tg["eyes"][0][0]) + 1e-6
        if v0 and v1:
            pe = [(tx + s * e0[0], ty - s * e0[1]), (tx + s * e1[0], ty - s * e1[1])]
            pe.sort()
            eye_err = sum(math.dist(p, q) for p, q in zip(pe, tg["eyes"])) / 2 / sp
        else:
            eye_err = 1.0
        loss += 0.5 * min(eye_err, 1.5)
    elif lm[0][1] and lm[1][1] and kind in ("turn", "walk"):
        loss += 0.08   # 原图看不到眼睛，模型却正脸朝前
    if kind != "turn":
        loss += 0.3 * (pose[4] ** 2 + pose[5] ** 2)   # 姿态先验：除转身外，不该大幅转身/俯仰
    if tg["mouth"]:
        sp = abs(tg["eyes"][1][0] - tg["eyes"][0][0]) + 1e-6 if tg["eyes"] else s * 0.6
        if lm[2][1]:
            mpt = lm[2][0]
            mouth_err = math.dist((tx + s * mpt[0], ty - s * mpt[1]), tg["mouth"]) / sp
            loss += (0.3 if tg["eyes"] else 0.6) * min(mouth_err, 1.5)
        elif not tg["eyes"]:
            mouth_err = 1.0
            loss += 0.6
    if detail:
        return loss, dict(iou=float(iou), eye_err=eye_err, mouth_err=mouth_err, cov=cov)
    return loss


def init_pose(tg):
    ys, xs = np.nonzero(tg["m"] > 0.5)
    if xs.size == 0:
        return np.array([tg["H"] / 2.2, tg["W"] / 2, tg["H"] / 2, 0, 0, 0, 1, -0.6])
    s = (xs.max() - xs.min() + 1) / 2.3
    return np.array([s, (xs.max() + xs.min()) / 2, ys.min() + s * 0.98, 0, 0, 0, 1.0, -0.6])


def fit_pose(shape, kind, tg, start, maxfev=140, restarts=()):
    best = None
    for st in [start] + list(restarts):
        st = np.array(st, float)
        scale = np.array([st[0] * 0.08, 3, 3, 0.15, 0.3, 0.15, 0.05, 0.3])
        f = lambda z: frame_loss(shape, kind, st + z * scale, tg)
        simplex = np.vstack([np.zeros(8), np.eye(8)])
        r = minimize(f, np.zeros(8), method="Nelder-Mead",
                     options=dict(maxfev=maxfev, xatol=1e-2, fatol=1e-4, initial_simplex=simplex))
        cand = (r.fun, st + r.x * scale)
        if best is None or cand[0] < best[0]:
            best = cand
    return best[1], best[0]


def fit_sequence(shape, recs, tgs, maxfev=140, log=None):
    poses, losses = [], []
    prev_gif, prev = None, None
    for rec, tg in zip(recs, tgs):
        start = prev if (prev is not None and rec["gif"] == prev_gif) else init_pose(tg)
        restarts = []
        if rec["kind"] == "turn":
            base = init_pose(tg)
            restarts = [np.r_[base[:4], y, base[5:]] for y in (math.pi / 2, math.pi, -math.pi / 2)]
        pose, l = fit_pose(shape, rec["kind"], tg, start, maxfev, restarts)
        if l > 0.15 and prev is not None and rec["gif"] == prev_gif:
            # 沿用上一帧姿态陷入局部最优时，从本帧轮廓估计的姿态重来一次
            p2, l2 = fit_pose(shape, rec["kind"], tg, init_pose(tg), maxfev)
            if l2 < l:
                pose, l = p2, l2
        poses.append(pose); losses.append(l)
        prev, prev_gif = pose, rec["gif"]
        if log:
            log(rec, l)
    return poses, losses


def cmd_shape(refs_path, out_path):
    recs = list(np.load(refs_path, allow_pickle=True))
    every = dict(walk=4, wiggle=5, glance=8, angry=10, frown=6, turn=10)
    train = [r for r in recs if r["kind"] in every and r["frame"] % every[r["kind"]] == 0]
    tgs = [frame_targets(r) for r in train]
    print(f"train frames: {len(train)}", flush=True)
    shape = {k: DEFAULT[k] for k in DEFAULT}
    init = os.environ.get("SHAPE_INIT")
    if init:
        sh = json.load(open(init))["shape"]
        shape.update({k: tuple(v) if isinstance(v, list) else v for k, v in sh.items()})
        shape.update(set_shape(get_shape(shape)))   # 夹到新的上下界内
    hist = []
    best = None
    poses, losses = fit_sequence(shape, train, tgs, maxfev=160)
    base = float(np.mean(losses))
    print(f"baseline loss {base:.4f}", flush=True)
    hist.append(base)
    for rnd in range(int(os.environ.get("SHAPE_ROUNDS", 2))):
        x0 = get_shape(shape)
        scale = np.array([(hi - lo) * 0.08 for k, lo, hi in SHAPE_KEYS])
        t0 = time.time()

        def total(z):
            sh = dict(shape); sh.update(set_shape(x0 + z * scale))
            return float(np.mean([frame_loss(sh, r["kind"], p, tg) for r, p, tg in zip(train, poses, tgs)]))
        r = minimize(total, np.zeros(len(x0)), method="Powell",
                     options=dict(maxfev=int(os.environ.get("SHAPE_FEV", 500)), xtol=0.05, ftol=1e-4))
        shape.update(set_shape(x0 + r.x * scale))
        print(f"round {rnd}: shape loss {r.fun:.4f} ({time.time() - t0:.0f}s)", flush=True)
        poses, losses = fit_sequence(shape, train, tgs, maxfev=120)
        l = float(np.mean(losses))
        print(f"round {rnd}: refit poses loss {l:.4f}", flush=True)
        hist.append(l)
        names = sorted(set(k.split(".")[0] for k, *_ in SHAPE_KEYS))
        if best is None or l < best[0]:
            best = (l, {k: shape[k] for k in names})
        json.dump(dict(shape=best[1], best_loss=best[0], baseline=base, history=hist),
                  open(out_path, "w"), indent=1, ensure_ascii=False)


def cmd_frames(refs_path, shape_path, out_path):
    recs = list(np.load(refs_path, allow_pickle=True))
    shape = {k: DEFAULT[k] for k in DEFAULT}
    if shape_path != "-":
        sh = json.load(open(shape_path))["shape"]
        shape.update({k: tuple(v) if isinstance(v, list) else v for k, v in sh.items()})
    only = [k for k in os.environ.get("FIT_ONLY", "").split(",") if k]
    old = {}
    if only and os.path.exists(out_path):
        old = {(x["gif"], x["frame"]): x for x in np.load(out_path, allow_pickle=True)}
    todo = [r for r in recs if not only or r["kind"] in only]
    tgs = [frame_targets(r) for r in todo]
    t0 = time.time()
    poses, losses = fit_sequence(shape, todo, tgs, maxfev=140)
    res = []
    for r, p, tg in zip(todo, poses, tgs):
        l, d = frame_loss(shape, r["kind"], p, tg, detail=True)
        res.append(dict(gif=r["gif"], kind=r["kind"], frame=r["frame"], pose=p.tolist(), loss=l,
                        iou=d["iou"], eye_err=d["eye_err"], mouth_err=d["mouth_err"]))
    new = {(x["gif"], x["frame"]): x for x in res}
    old.update(new)
    res = [old[(r["gif"], r["frame"])] for r in recs if (r["gif"], r["frame"]) in old]
    np.save(out_path, np.array(res, dtype=object), allow_pickle=True)
    ious = [x["iou"] for x in res]
    ee = [x["eye_err"] for x in res if x["eye_err"] is not None]
    me = [x["mouth_err"] for x in res if x["mouth_err"] is not None]
    print(f"{len(res)} frames in {time.time() - t0:.0f}s | IoU mean {np.mean(ious):.3f} median {np.median(ious):.3f} "
          f"| eye err {np.mean(ee):.3f} | mouth err {np.mean(me):.3f}", flush=True)
    for kind in sorted(set(x["kind"] for x in res)):
        sub = [x for x in res if x["kind"] == kind]
        print(f"  {kind:7s} IoU {np.mean([x['iou'] for x in sub]):.3f}", flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "shape":
        cmd_shape(sys.argv[2], sys.argv[3])
    else:
        cmd_frames(sys.argv[2], sys.argv[3], sys.argv[4])

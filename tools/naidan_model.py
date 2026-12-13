#!/usr/bin/env python3
"""奶蛋参数化 3D 模型 + 软件光线步进渲染器（纯 numpy，无 AI 模型）。

模型参数是从参考表情图中量出来的核心特征：
  - 体型：上窄下宽的团子，最宽处约在自上而下 55%，宽高比约 1.05
  - 五官：眼睛在自上而下约 30%、两眼各距中线约 15% 身宽；嘴在约 40%，宽约 20% 身宽
  - 小部件：两侧斜向下的小短手、底部两只小圆脚
  - 材质：哑光芥末黄，柔和顶光，暗部偏暖
用法：python3 tools/naidan_model.py [输出目录]   -> 渲染全部表情为透明 PNG
"""
import os, sys, math
import numpy as np
from PIL import Image, ImageFilter

F = np.float32

# ---------------- 颜色（取自参考图） ----------------
C_SHADOW = np.array([122, 82, 14], F)
C_MID = np.array([206, 156, 44], F)
C_LIT = np.array([232, 188, 88], F)
C_HI = np.array([250, 222, 150], F)
C_BOUNCE = np.array([170, 120, 40], F)
C_PUPIL = np.array([16, 24, 20], F)
C_IRIS = np.array([84, 124, 80], F)
C_IRIS_EDGE = np.array([44, 70, 40], F)
C_MOUTH = np.array([96, 60, 22], F)
C_MOUTH_IN = np.array([92, 30, 30], F)
C_TONGUE = np.array([196, 110, 110], F)


# ---------------- SDF 基元 ----------------
def sd_ellipsoid(p, c, r):
    q = (p - np.asarray(c, F)) / np.asarray(r, F)
    k0 = np.linalg.norm(q, axis=-1)
    k1 = np.linalg.norm(q / np.asarray(r, F), axis=-1)
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-6)


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b + (a - b) * h - k * h * (1.0 - h)


def rot_z(p, ang, center):
    c, s = math.cos(ang), math.sin(ang)
    q = p - np.asarray(center, F)
    x = q[..., 0] * c - q[..., 1] * s
    y = q[..., 0] * s + q[..., 1] * c
    return np.stack([x, y, q[..., 2]], -1) + np.asarray(center, F)


DEFAULT = dict(
    squash=1.0,        # 竖向压缩（大笑蹲下时 <1）
    arm_angle=-0.55,   # 小手角度（弧度，负值=斜向下）
    arm_pos=(0.90, -0.08, 0.12),
    arm_in=0.0,        # 小手向身体前方收（叉腰/抱肚子）
    feet=True,
    yaw=0.0, roll=0.0, pitch=0.0,
    # 五官
    eye_y=0.44, eye_dx=0.33, eye_r=0.115, pupil=(0.0, 0.0),
    eye_mode="open",   # open / closed / angry / squint
    mouth="smile",     # smile / line / frown / open / crooked / o
    mouth_y=0.30, mouth_w=0.17, mouth_curve=0.8,
    tail=True,
)


class Naidan:
    def __init__(self, **kw):
        self.p = dict(DEFAULT, **kw)

    # 模型空间 SDF
    def sdf(self, p):
        P = self.p
        q = p.copy()
        q[..., 1] = q[..., 1] / P["squash"]
        lower = sd_ellipsoid(q, (0, -0.20, 0), (0.98, 0.74, 0.84))
        upper = sd_ellipsoid(q, (0, 0.22, 0), (0.86, 0.76, 0.74))
        d = smin(lower, upper, 0.45)
        ax, ay, az = P["arm_pos"]
        for sgn in (-1, 1):
            c = (sgn * ax, ay, az + P["arm_in"] * 0.25)
            qa = rot_z(q, -sgn * P["arm_angle"], c)
            arm = sd_ellipsoid(qa, c, (0.27 - 0.07 * P["arm_in"], 0.15, 0.16))
            d = smin(d, arm, 0.10)
        if P["feet"]:
            for sgn in (-1, 1):
                foot = sd_ellipsoid(q, (sgn * 0.40, -0.90, 0.22), (0.16, 0.13, 0.16))
                d = smin(d, foot, 0.10)
        if P["tail"]:
            d = smin(d, sd_ellipsoid(q, (0, -0.05, -0.84), (0.13, 0.11, 0.10)), 0.06)
        return d * min(1.0, P["squash"])

    def to_model(self, p):
        """世界坐标 -> 模型坐标（先 roll，再 pitch，再 yaw 的逆变换）。"""
        P = self.p
        x, y, z = p[..., 0], p[..., 1], p[..., 2]
        a = -P["yaw"]
        x, z = x * math.cos(a) + z * math.sin(a), -x * math.sin(a) + z * math.cos(a)
        a = -P["pitch"]
        y, z = y * math.cos(a) - z * math.sin(a), y * math.sin(a) + z * math.cos(a)
        a = -P["roll"]
        x, y = x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)
        return np.stack([x, y, z], -1).astype(F)

    def sdf_world(self, p):
        return self.sdf(self.to_model(p))


# ---------------- 五官贴花（在模型空间的正面上绘制） ----------------
def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def face_decal(m, front, P, aa):
    """返回 (颜色, 覆盖度, 阴影系数)；m 为模型空间命中点。"""
    x, y = m[..., 0], m[..., 1] / P["squash"]
    col = np.zeros(m.shape[:-1] + (3,), F)
    cov = np.zeros(m.shape[:-1], F)
    shade = np.ones(m.shape[:-1], F)

    def put(mask_cov, color):
        nonlocal col, cov
        mask_cov = mask_cov * front
        col = col * (1 - mask_cov[..., None]) + color * mask_cov[..., None]
        cov = np.maximum(cov, mask_cov)

    er, ey, edx = P["eye_r"], P["eye_y"], P["eye_dx"]
    px, py = P["pupil"]
    for sgn in (-1, 1):
        ex = sgn * edx
        dx, dy = x - ex, y - ey
        dist = np.sqrt(dx * dx + dy * dy)
        mode = P["eye_mode"]
        # 眼窝：轻微凹陷，睁眼时才有
        if mode in ("open", "squint"):
            shade *= 1 - 0.12 * front * (1 - smoothstep(er * 1.0, er * 1.7, dist))
        if mode in ("closed", "happy"):
            # closed：向下弯的眼皮线 ∪；happy：笑眯眯的 ∩
            k = 1.0 if mode == "happy" else -1.0
            cy = -k * er * 0.9
            arc = np.abs(np.sqrt(dx ** 2 + (dy - cy) ** 2) - er * 1.1)
            side = (k * (dy - cy) > er * 0.55)
            tw = 0.018 * (1 - 0.5 * np.clip(np.abs(dx) / er, 0, 1))
            put((1 - smoothstep(tw, tw + aa, arc)) * side * (np.abs(dx) < er * 1.05), C_PUPIL)
            continue
        if mode == "angry":
            # 斜着的细长黑眼缝（内低外高），上面压一道眉肉褶
            a = sgn * 0.42
            ca, sa = math.cos(a), math.sin(a)
            u = dx * ca + dy * sa
            v = -dx * sa + dy * ca
            slit = np.sqrt((u / (er * 1.05)) ** 2 + (v / (er * 0.42)) ** 2)
            put(1 - smoothstep(1 - aa / er * 1.5, 1 + aa / er * 1.5, slit), C_PUPIL)
            hl = np.sqrt(((u + er * 0.35) / (er * 0.16)) ** 2 + ((v - er * 0.08) / (er * 0.10)) ** 2)
            put((1 - smoothstep(1 - aa / er * 4, 1 + aa / er * 4, hl)) * 0.6, np.array([230, 230, 220], F))
            brow_v = v - er * 0.75
            fold = np.exp(-(brow_v / (er * 0.28)) ** 2) * np.exp(-(u / (er * 1.6)) ** 2)
            shade *= 1 - 0.30 * front * fold
            lift = np.exp(-((v - er * 1.25) / (er * 0.35)) ** 2) * np.exp(-(u / (er * 1.6)) ** 2)
            shade *= 1 + 0.10 * front * lift
            continue
        eye = 1 - smoothstep(er - aa, er + aa, dist)
        if mode == "squint":
            eye = eye * smoothstep(-aa, aa, -(dy - 0.35 * er))
        ix, iy = dx - px * er * 0.42, dy - py * er * 0.42
        idist = np.sqrt(ix * ix + iy * iy)
        # 柔和的绿色虹膜：中间亮、向外渐暗，没有硬边
        iris_col = C_IRIS + (C_IRIS_EDGE - C_IRIS) * smoothstep(er * 0.62, er * 1.0, idist)[..., None]
        pupil = 1 - smoothstep(er * 0.58 - aa * 1.5, er * 0.58 + aa * 1.5, idist)
        eye_col = iris_col * (1 - pupil[..., None]) + C_PUPIL * pupil[..., None]
        hd = np.sqrt((ix + er * 0.28) ** 2 + (iy - er * 0.30) ** 2)
        hi = (1 - smoothstep(er * 0.12 - aa, er * 0.12 + aa, hd)) * 0.7
        hd2 = np.sqrt((ix - er * 0.25) ** 2 + (iy + er * 0.28) ** 2)
        hi2 = (1 - smoothstep(er * 0.07 - aa, er * 0.07 + aa, hd2)) * 0.7
        eye_col = eye_col + (np.array([255, 255, 255], F) - eye_col) * np.maximum(hi, hi2)[..., None] * 0.95
        eye_soft = eye * (1 - 0.30 * smoothstep(er * 0.8, er, dist))
        put(eye_soft, eye_col)
        glow = (1 - smoothstep(er * 0.95, er * 1.4, dist)) * (1 - eye) * 0.15
        put(glow, C_IRIS)

    mx, my, mw, mc = 0.0, P["mouth_y"], P["mouth_w"], P["mouth_curve"]
    dx = x - mx
    t = 0.014
    if P["mouth"] in ("smile", "frown", "line", "crooked"):
        c = {"smile": mc, "frown": -mc, "line": 0.25, "crooked": 0.0}[P["mouth"]]
        tilt = -0.55 if P["mouth"] == "crooked" else 0.0
        cy = my + c * dx * dx + tilt * dx
        # 线宽向两端变细
        tt = t * (1 - 0.55 * (np.abs(dx) / mw) ** 2)
        line = (1 - smoothstep(tt, tt + aa, np.abs(y - cy))) * (1 - smoothstep(mw - aa, mw + aa, np.abs(dx)))
        put(line, C_MOUTH)
    elif P["mouth"] == "open":
        # 大笑：上沿平缓、下沿深弧的 D 形嘴
        w = mw * 1.9
        top = my + 0.04 + 0.35 * dx * dx
        bot = my - 0.30 * np.sqrt(np.clip(1 - (dx / w) ** 2, 0, 1)) + 0.04
        inside = smoothstep(-aa, aa, top - y) * smoothstep(-aa, aa, y - bot) * (1 - smoothstep(w - aa, w + aa, np.abs(dx)))
        tongue_d = np.sqrt((dx / (w * 0.55)) ** 2 + ((y - (bot + 0.03)) / 0.10) ** 2)
        tongue = 1 - smoothstep(1 - aa * 8, 1 + aa * 8, tongue_d)
        col_in = C_MOUTH_IN[None] * (1 - tongue[..., None]) + C_TONGUE * tongue[..., None]
        put(inside, col_in.reshape(inside.shape + (3,)))
        # 嘴上沿的肉褶阴影
        shade *= 1 - 0.18 * front * (1 - smoothstep(0, 0.05, np.abs(y - top - 0.03))) * (np.abs(dx) < w)
    elif P["mouth"] == "o":
        d = np.sqrt((dx / 0.045) ** 2 + ((y - my) / 0.035) ** 2)
        put(1 - smoothstep(1 - aa * 20, 1 + aa * 20, d), C_MOUTH)
    return col, cov, shade


# ---------------- 渲染 ----------------
def render(model, size=512, ss=3, chunk=60000):
    P = model.p
    N = size * ss
    span = 2.6  # 世界坐标可视范围 [-1.3, 1.3]
    px = span / N
    aa = px * 1.2
    ys, xs = np.mgrid[0:N, 0:N].astype(F)
    wx = (xs + 0.5) * px - span / 2
    wy = span / 2 - (ys + 0.5) * px - 0.02
    wx, wy = wx.ravel(), wy.ravel()
    rgb = np.zeros((N * N, 3), F)
    alpha = np.zeros(N * N, F)
    L = np.array([-0.45, 0.70, 0.55], F); L /= np.linalg.norm(L)
    L2 = np.array([0.6, -0.1, 0.8], F); L2 /= np.linalg.norm(L2)
    rng = np.random.default_rng(7)

    for s in range(0, N * N, chunk):
        e = min(s + chunk, N * N)
        n = e - s
        o = np.stack([wx[s:e], wy[s:e], np.full(n, 2.0, F)], -1)
        t = np.zeros(n, F)
        hit = np.zeros(n, bool)
        active = np.ones(n, bool)
        for _ in range(90):
            idx = np.nonzero(active)[0]
            if idx.size == 0:
                break
            p = o[idx].copy(); p[:, 2] -= t[idx]
            d = model.sdf_world(p)
            t[idx] += d * 0.9
            h = d < 2e-4
            hit[idx[h]] = True
            gone = (t[idx] > 4.0)
            active[idx[h | gone]] = False
        # 覆盖度：用离轮廓最近的距离做软边（在超采样基础上再做一层平滑）
        p = o.copy(); p[:, 2] -= t
        idx = np.nonzero(hit)[0]
        if idx.size == 0:
            continue
        p = p[idx]
        eps = 1e-3
        dx = np.array([eps, 0, 0], F); dy = np.array([0, eps, 0], F); dz = np.array([0, 0, eps], F)
        nrm = np.stack([
            model.sdf_world(p + dx) - model.sdf_world(p - dx),
            model.sdf_world(p + dy) - model.sdf_world(p - dy),
            model.sdf_world(p + dz) - model.sdf_world(p - dz)], -1)
        nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True) + 1e-9
        # 环境光遮蔽
        ao = np.ones(len(idx), F)
        for k, w in ((0.05, 1.0), (0.12, 0.6), (0.25, 0.35)):
            ao -= w * np.clip(k - model.sdf_world(p + nrm * k), 0, None) / k * 0.5
        ao = np.clip(ao, 0.35, 1)
        diff = np.clip((nrm @ L + 0.30) / 1.30, 0, 1)
        fill = np.clip(nrm @ L2, 0, 1) * 0.25
        bounce = np.clip(-nrm[:, 1], 0, 1) * 0.25
        lum = np.clip(diff * 0.85 + fill, 0, 1)
        col = np.where(lum[:, None] < 0.5,
                       C_SHADOW + (C_MID - C_SHADOW) * (lum[:, None] / 0.5),
                       C_MID + (C_LIT - C_MID) * ((lum[:, None] - 0.5) / 0.5))
        col = col + (C_BOUNCE - col) * bounce[:, None] * 0.5
        spec = np.clip(nrm @ ((L + np.array([0, 0, 1], F)) / np.linalg.norm(L + np.array([0, 0, 1], F))), 0, 1) ** 18
        col = col + (C_HI - col) * spec[:, None] * 0.35
        col *= ao[:, None]
        # 细微的哑光颗粒感
        col *= (1 + rng.normal(0, 0.012, len(idx)).astype(F))[:, None]
        # 五官
        m = model.to_model(p)
        front = smoothstep(0.15, 0.45, m[:, 2] / (np.abs(m[:, 2]) + 0.3) * 1.0) * (m[:, 2] > 0)
        fcol, fcov, fshade = face_decal(m, front.astype(F), P, aa)
        col = col * fshade[:, None]
        fcol = fcol * (0.75 + 0.25 * diff[:, None]) * (0.6 + 0.4 * ao[:, None])
        col = col * (1 - fcov[:, None]) + fcol * fcov[:, None]
        rgb[s + idx] = col
        alpha[s + idx] = 1.0

    rgb = np.clip(rgb, 0, 255).reshape(N, N, 3)
    alpha = alpha.reshape(N, N)
    # 预乘后下采样，保证边缘不发黑
    pre = np.concatenate([rgb * alpha[..., None], alpha[..., None] * 255], -1).astype(np.float32)
    img = Image.fromarray(pre[..., :3].astype(np.uint8), "RGB")
    a_img = Image.fromarray((alpha * 255).astype(np.uint8), "L")
    rgb_s = np.asarray(img.resize((size, size), Image.BOX)).astype(F)
    a_s = np.asarray(a_img.resize((size, size), Image.BOX)).astype(F)
    a_s = np.asarray(Image.fromarray(a_s.astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.35))).astype(F)
    rgb_s = rgb_s / np.maximum(a_s[..., None] / 255, 1e-3)
    rgb_s = np.clip(rgb_s, 0, 255)
    out = np.dstack([rgb_s, a_s]).astype(np.uint8)
    im = Image.fromarray(out, "RGBA")
    bb = im.getchannel("A").getbbox()
    return im.crop(bb) if bb else im


EXPRESSIONS = {
    "smile":    dict(),
    "laugh":    dict(mouth="open", eye_mode="happy", mouth_y=0.26, squash=0.93, arm_angle=-0.15, arm_in=0.6,
                     arm_pos=(0.80, -0.30, 0.30)),
    "angry":    dict(eye_mode="angry", mouth="frown", mouth_curve=2.2, mouth_w=0.15, eye_y=0.42, arm_angle=0.35, arm_in=0.3,
                     arm_pos=(0.90, -0.15, 0.05)),
    "glance":   dict(pupil=(1.0, 0.1), eye_r=0.125, mouth="line", yaw=-0.18),
    "frown":    dict(roll=0.30, mouth="crooked", pupil=(-0.4, 0.3), eye_r=0.10),
    "sleepy":   dict(eye_mode="closed", mouth="o", squash=0.97),
    "curious":  dict(pitch=-0.18, pupil=(0.0, 0.5), mouth="line", arm_angle=-0.2, arm_pos=(0.90, -0.05, 0.30)),
    "back":     dict(yaw=math.pi),
}


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "model")
    only = sys.argv[2:]
    os.makedirs(out, exist_ok=True)
    for name, kw in EXPRESSIONS.items():
        if only and name not in only:
            continue
        im = render(Naidan(**kw), size=int(os.environ.get("NAIDAN_SIZE", 480)), ss=int(os.environ.get("NAIDAN_SS", 3)))
        im.save(os.path.join(out, f"naidan_{name}.png"))
        print("rendered", name, im.size)

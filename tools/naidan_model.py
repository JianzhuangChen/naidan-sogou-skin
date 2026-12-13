#!/usr/bin/env python3
"""奶蛋参数化 3D 模型 + 软件光线步进渲染器（纯 numpy，无 AI 模型）。

所有部件都是真实几何体（SDF），不是贴图：
  - 身体：两个椭球平滑融合成上窄下宽的软糖形
  - 手：两侧斜向下的扁平小短鳍；脚：藏在身体下方略靠前的小圆墩
  - 眼睛：嵌在身体里的玻璃珠（黑瞳孔 + 浅绿虹膜 + 镜面高光），周围有一圈肉褶
  - 嘴：在身体上雕出来的浅沟；大笑时挖出嘴腔并放入舌头
  - 生气：斜向下压的眉肉；闭眼/笑眼：雕出来的弧形眼缝
用法：python3 tools/naidan_model.py [输出目录] [表情名...]
"""
import os, sys, math
import numpy as np
from PIL import Image, ImageFilter

F = np.float32

# ---------------- 颜色（取自参考图） ----------------
C_SHADOW = np.array([122, 82, 14], F)
C_MID = np.array([206, 156, 44], F)
C_LIT = np.array([234, 190, 90], F)
C_HI = np.array([250, 222, 150], F)
C_BOUNCE = np.array([170, 120, 40], F)
C_PUPIL = np.array([12, 16, 14], F)
C_IRIS = np.array([150, 176, 132], F)    # 浅绿偏白的虹膜外圈
C_IRIS_IN = np.array([70, 104, 72], F)   # 靠近瞳孔的深绿
C_SCLERA = np.array([228, 226, 210], F)
C_GROOVE = np.array([120, 74, 20], F)
C_MOUTH_IN = np.array([110, 34, 30], F)
C_TONGUE = np.array([178, 100, 102], F)


# ---------------- SDF 基元 ----------------
def sd_ellipsoid(p, c, r):
    # 按分量计算，比 np.linalg.norm(axis=-1) 快得多
    rx, ry, rz = float(r[0]), float(r[1]), float(r[2])
    qx = (p[..., 0] - float(c[0])) / rx
    qy = (p[..., 1] - float(c[1])) / ry
    qz = (p[..., 2] - float(c[2])) / rz
    k0 = np.sqrt(qx * qx + qy * qy + qz * qz)
    k1 = np.sqrt((qx / rx) ** 2 + (qy / ry) ** 2 + (qz / rz) ** 2)
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-6)


def sd_sphere(p, c, r):
    dx = p[..., 0] - float(c[0]); dy = p[..., 1] - float(c[1]); dz = p[..., 2] - float(c[2])
    return np.sqrt(dx * dx + dy * dy + dz * dz) - r


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b + (a - b) * h - k * h * (1.0 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


def rot(p, center, ax="z", ang=0.0):
    c, s = math.cos(ang), math.sin(ang)
    q = p - np.asarray(center, F)
    x, y, z = q[..., 0], q[..., 1], q[..., 2]
    if ax == "z":
        x, y = x * c - y * s, x * s + y * c
    elif ax == "y":
        x, z = x * c + z * s, -x * s + z * c
    else:
        y, z = y * c - z * s, y * s + z * c
    return np.stack([x, y, z], -1) + np.asarray(center, F)


def sd_polyline(p, pts, radii):
    """到一串胶囊（折线，每段半径线性变化）的距离。"""
    best = None
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        ba = b - a
        pa = p - a
        h = np.clip((pa @ ba) / float(ba @ ba), 0, 1)
        d = np.linalg.norm(pa - h[..., None] * ba, axis=-1) - (radii[i] + (radii[i + 1] - radii[i]) * h)
        best = d if best is None else np.minimum(best, d)
    return best


DEFAULT = dict(
    # 体型：由 tools/fit.py 用 7 个原版 GIF 的参考帧拟合得到
    body_lo_y=-0.188, body_lo_r=(0.989, 0.724, 0.776), body_lo_rb=0.74,   # rb：下半身底部的竖向半径（越小底越平）
    body_up_y=0.217, body_up_r=(0.803, 0.755, 0.755), body_k=0.439,
    arm_x=0.842, arm_thick=0.136,
    feet_x=0.42, feet_y=-0.8, feet_r=(0.204, 0.14, 0.19),
    squash=1.0,
    yaw=0.0, roll=0.0, pitch=0.0,
    # 手：附着高度、朝向（绕 z 轴，负=向下）、前后摆（绕 y 轴）、长度、姿势
    arm_y=0.072, arm_angle=-0.62, arm_swing=0.15, arm_len=0.19,
    arm_pose="side",   # side / hips / belly
    feet=True, feet_forward=0.30,
    # 眼睛
    eye_y=0.422, eye_dx=0.315, eye_r=0.10, gaze=(0.0, 0.0), iris_size=1.0,
    eye_mode="open",   # open / happy / closed / angry / none
    sclera=False,
    # 嘴
    mouth="smile",     # smile / line / frown / crooked / grin / open / o
    mouth_y=0.244, mouth_w=0.19, mouth_curve=0.9,
    open_hw=0.40, open_depth=0.40, open_corner=0.35, open_lip=0.07,   # 张嘴：半宽、深度、嘴角上翘、上唇厚度
    cheeks=0.0,
    tail=True,
)


class Naidan:
    def __init__(self, lite=False, anchors=None, **kw):
        """lite=True：只算轮廓和五官定位点（拟合用），跳过嘴沟、眼缝曲线。
        anchors：预先算好的 (eyes, mouth_z)，体型不变时可复用。"""
        self.p = P = dict(DEFAULT, **kw)
        # 先在“无五官的身体”上找正面表面点，把五官贴合到曲面上
        self._prep = True
        if anchors is not None:
            self.eyes, self._mz = anchors
        else:
            self.eyes = []
            for sgn in (-1, 1):
                x, y = sgn * P["eye_dx"], P["eye_y"]
                z = self._surface_z(x, y)
                n = self._normal(np.array([x, y, z], F))
                self.eyes.append((np.array([x, y, z], F), n))
            self._mz = self._surface_z(0.0, P["mouth_y"])
        self.mouth_pts, self.mouth_r = (None, None) if lite else self._mouth_curve()
        self.lip_pts, self.lip_r = (None, None) if (lite or P["mouth"] not in ("open", "grin") or P["open_lip"] <= 0) else self._lip_curve()
        self.lid_curves = []
        if P["eye_mode"] in ("happy", "closed") and not lite:
            for (c, n) in self.eyes:
                self.lid_curves.append(self._lid_curve(c, happy=P["eye_mode"] == "happy"))
        self._prep = False

    # ---------- 身体（不含五官） ----------
    def body(self, q):
        P = self.p
        # 下半身：上下两半用不同的竖向半径，底部可以单独压平
        qq = q.copy()
        below = q[..., 1] < P["body_lo_y"]
        k = P["body_lo_r"][1] / P["body_lo_rb"]
        qq[..., 1] = np.where(below, P["body_lo_y"] + (q[..., 1] - P["body_lo_y"]) * k, q[..., 1])
        lower = sd_ellipsoid(qq, (0, P["body_lo_y"], 0), P["body_lo_r"]) / np.where(below, max(k, 1.0), 1.0)
        upper = sd_ellipsoid(q, (0, P["body_up_y"], 0), P["body_up_r"])
        d = smin(lower, upper, P["body_k"])
        for sgn in (-1, 1):
            if P["arm_pose"] == "side":
                # 扁平小短鳍：从身体两侧中段斜向下伸出
                ax = P["arm_x"]
                c = (sgn * ax, P["arm_y"], 0.05)
                qa = rot(q, c, "z", -sgn * P["arm_angle"])
                qa = rot(qa, c, "y", sgn * P["arm_swing"])
                cc = (sgn * (ax + P["arm_len"] * 0.55), P["arm_y"], 0.05)
                arm = sd_ellipsoid(qa, cc, (P["arm_len"], P["arm_thick"], P["arm_thick"] * 0.76))
                d = smin(d, arm, 0.14)
            elif P["arm_pose"] == "hips":
                # 叉腰：手肘外撑，手尖收回贴在腰上
                c = (sgn * 0.88, -0.02, -0.02)
                qa = rot(q, c, "z", sgn * 0.55)
                arm = sd_ellipsoid(qa, (sgn * 0.98, -0.02, -0.02), (0.20, 0.12, 0.10))
                d = smin(d, arm, 0.12)
            else:
                # 抱肚子：小手收到肚子前面
                c = (sgn * 0.72, -0.30, 0.42)
                qa = rot(q, c, "y", -sgn * 0.75)
                qa = rot(qa, c, "z", sgn * 0.25)
                arm = sd_ellipsoid(qa, c, (0.22, 0.11, 0.09))
                d = smin(d, arm, 0.07)
        if P["feet"]:
            for sgn in (-1, 1):
                foot = sd_ellipsoid(q, (sgn * P["feet_x"], P["feet_y"], P["feet_forward"]), P["feet_r"])
                d = smin(d, foot, 0.14)
        if P["tail"]:
            d = smin(d, sd_ellipsoid(q, (0, -0.10, -0.82), (0.12, 0.10, 0.09)), 0.07)
        if P["cheeks"] > 0:
            # 大笑时被挤上去的两颊
            for sgn in (-1, 1):
                cc = (sgn * 0.33, P["mouth_y"] + 0.10, 0.54)
                d = smin(d, sd_ellipsoid(q, cc, (0.17, 0.11, 0.14)), P["cheeks"])
        if P["eye_mode"] == "angry" and not self._prep:
            # 斜向下压的眉肉：内低外高
            for sgn, (c, n) in zip((-1, 1), self.eyes):
                er = P["eye_r"]
                bc = c + np.array([-sgn * 0.035, er * 0.55, -0.01], F)
                qb = rot(q, bc, "z", -sgn * 0.50)
                d = smin(d, sd_ellipsoid(qb, bc, (er * 2.1, er * 0.72, er * 0.85)), 0.05)
        return d

    def _surface_z(self, x, y):
        z = 1.5
        for _ in range(40):
            d = float(self.body(np.array([[x, y, z]], F))[0])
            z -= d
            if abs(d) < 1e-5:
                break
        return z

    def _normal(self, p):
        e = 1e-3
        f = lambda v: float(self.body(np.array([v], F))[0])
        g = np.array([f(p + [e, 0, 0]) - f(p - [e, 0, 0]),
                      f(p + [0, e, 0]) - f(p - [0, e, 0]),
                      f(p + [0, 0, e]) - f(p - [0, 0, e])], F)
        return g / np.linalg.norm(g)

    def _mouth_curve(self):
        P = self.p
        kind = P["mouth"]
        if kind in ("open", "grin", "o"):
            return None, None
        mw, my, mc = P["mouth_w"], P["mouth_y"], P["mouth_curve"]
        c = {"smile": mc, "frown": -mc * 1.3, "line": 0.25, "crooked": 0.0}[kind]
        tilt = -0.28 if kind == "crooked" else 0.0
        pts, rr = [], []
        for t in np.linspace(-1, 1, 13):
            x = t * mw
            y = my + c * x * x + tilt * x
            pts.append(np.array([x, y, self._surface_z(x, y) + 0.004], F))
            rr.append(0.020 * (1 - 0.6 * t * t) + 0.006)
        return pts, rr

    def _lip_curve(self):
        P = self.p
        hw, top, th = P["open_hw"], P["mouth_y"], P["open_lip"]
        pts, rr = [], []
        for t in np.linspace(-1.08, 1.08, 15):
            x = t * hw
            y = top + P["open_corner"] * x * x + th * 0.25
            pts.append(np.array([x, y, self._surface_z(x, y) - th * 0.55], F))
            rr.append(th * (1 - 0.7 * min(1, abs(t)) ** 2))
        return pts, rr

    def _lid_curve(self, c, happy):
        er = self.p["eye_r"]
        pts, rr = [], []
        for t in np.linspace(-1, 1, 11):
            x = c[0] + t * er * 1.05
            y = c[1] + (1 if happy else -1) * (0.55 * er * (1 - t * t)) - (0.15 * er if happy else -0.1 * er)
            pts.append(np.array([x, y, self._surface_z(x, y) + 0.003], F))
            rr.append(0.017 * (1 - 0.55 * t * t) + 0.005)
        return pts, rr

    # ---------- 五官部件 ----------
    def eye_centers(self):
        er = self.p["eye_r"]
        return [(c - n * er * 0.55, n) for (c, n) in self.eyes]

    def parts(self, q):
        P = self.p
        q = q.copy()
        q[..., 1] = q[..., 1] / P["squash"]
        body = self.body(q)
        res = {}
        er = P["eye_r"]
        if P["eye_mode"] in ("open", "angry"):
            eye = sock = None
            for ce, n in self.eye_centers():
                e = sd_sphere(q, ce, er)
                s = sd_sphere(q, ce, er * 1.12)  # 眼窝：比眼球略大，形成一圈肉褶
                eye = e if eye is None else np.minimum(eye, e)
                sock = s if sock is None else np.minimum(sock, s)
            body = smax(body, -sock, 0.035)
            res["eye"] = eye
        g = None
        if self.mouth_pts is not None:
            g = sd_polyline(q, self.mouth_pts, self.mouth_r)
        for pts, rr in self.lid_curves:
            gl = sd_polyline(q, pts, rr)
            g = gl if g is None else np.minimum(g, gl)
        if g is not None:
            body = smax(body, -g, 0.012)
            res["groove"] = g
        if P["mouth"] in ("open", "grin"):
            hw, dep, top = P["open_hw"], P["open_depth"], P["mouth_y"]
            mz = self._mz
            # 嘴腔：上沿是中间平、嘴角上翘的弧线，下沿是深圆弧
            c = np.array([0, top, mz - 0.10], F)
            cav = sd_ellipsoid(q, c, (hw, dep, 0.26))
            cav = smax(cav, q[..., 1] - (top + P["open_corner"] * q[..., 0] ** 2), 0.02)
            if self.lip_pts is not None:
                # 上唇：沿上沿走的一条肉卷，两端收细，向前凸出盖住嘴腔上沿
                body = smin(body, sd_polyline(q, self.lip_pts, self.lip_r), 0.05)
            body = smax(body, -cav, 0.035)
            res["cavity"] = cav
            tg = sd_ellipsoid(q, (0, top - dep * 0.80, mz - 0.20), (hw * 0.58, dep * 0.26, 0.16))
            res["tongue"] = smax(tg, cav + 0.004, 0.01)
        elif P["mouth"] == "o":
            cav = sd_ellipsoid(q, (0, P["mouth_y"], self._mz), (0.04, 0.032, 0.05))
            body = smax(body, -cav, 0.01)
            res["cavity"] = cav
        d = body
        if "eye" in res:
            d = np.minimum(d, res["eye"])
        if "tongue" in res:
            d = np.minimum(d, res["tongue"])
        res["all"] = d * min(1.0, P["squash"])
        return res

    def sdf(self, q):
        return self.parts(q)["all"]

    def to_model(self, p):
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

    def body_world(self, p):
        """只有身体轮廓（不含五官）的世界坐标 SDF，拟合轮廓时用，速度快。"""
        q = self.to_model(p)
        q[..., 1] = q[..., 1] / self.p["squash"]
        return self.body(q) * min(1.0, self.p["squash"])

    def to_world(self, m):
        """模型坐标 -> 世界坐标（to_model 的逆变换）。"""
        P = self.p
        x, y, z = m[..., 0], m[..., 1], m[..., 2]
        a = P["roll"]
        x, y = x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)
        a = P["pitch"]
        y, z = y * math.cos(a) - z * math.sin(a), y * math.sin(a) + z * math.cos(a)
        a = P["yaw"]
        x, z = x * math.cos(a) + z * math.sin(a), -x * math.sin(a) + z * math.cos(a)
        return np.stack([x, y, z], -1).astype(F)

    def landmarks(self):
        """眼睛中心、嘴中心在世界坐标中的位置，以及是否朝向镜头。"""
        P = self.p
        my = P["mouth_y"] - (P["open_depth"] * 0.5 if P["mouth"] in ("open", "grin") else 0.0)
        pts = [c.copy() for (c, n) in self.eyes] + [np.array([0, my, self._mz], F)]
        nrm = [n for (c, n) in self.eyes] + [np.array([0, 0, 1], F)]
        out = []
        for pt, n in zip(pts, nrm):
            pt = pt.copy(); pt[1] *= P["squash"]
            w = self.to_world(pt[None])[0]
            wn = self.to_world(n[None])[0]
            out.append((w, wn[2] > 0.25))
        return out


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


# ---------------- 着色 ----------------
def shade(model, p, nrm, view, L, L2, rng):
    P = model.p
    m = model.to_model(p)
    parts = model.parts(m)
    mq = m.copy(); mq[:, 1] /= P["squash"]
    n = len(p)
    ao = np.ones(n, F)
    for k, w in ((0.04, 1.0), (0.10, 0.7), (0.22, 0.4)):
        ao -= w * np.clip(k - model.sdf_world(p + nrm * k), 0, None) / k * 0.45
    ao = np.clip(ao, 0.30, 1)
    diff = np.clip((nrm @ L + 0.30) / 1.30, 0, 1)
    fill = np.clip(nrm @ L2, 0, 1) * 0.25
    bounce = np.clip(-nrm[:, 1], 0, 1) * 0.25
    lum = np.clip(diff * 0.85 + fill, 0, 1)
    col = np.where(lum[:, None] < 0.5,
                   C_SHADOW + (C_MID - C_SHADOW) * (lum[:, None] / 0.5),
                   C_MID + (C_LIT - C_MID) * ((lum[:, None] - 0.5) / 0.5))
    col = col + (C_BOUNCE - col) * bounce[:, None] * 0.5
    H = L + view; H /= np.linalg.norm(H)
    col = col + (C_HI - col) * (np.clip(nrm @ H, 0, 1) ** 18)[:, None] * 0.30
    col *= (1 + rng.normal(0, 0.010, n).astype(F))[:, None]

    # 嘴沟 / 眼缝：沟底颜色加深
    if "groove" in parts:
        w = 1 - smoothstep(-0.004, 0.006, parts["groove"])
        col = col * (1 - w[:, None]) + (C_GROOVE * (0.6 + 0.4 * diff[:, None])) * w[:, None]
    if "cavity" in parts:
        w = 1 - smoothstep(-0.006, 0.004, parts["cavity"])
        col = col * (1 - w[:, None]) + (C_MOUTH_IN * (0.45 + 0.55 * ao[:, None]) / np.maximum(ao[:, None], 0.5)) * w[:, None]
    if "tongue" in parts:
        w = 1 - smoothstep(0.0, 0.004, parts["tongue"])
        col = col * (1 - w[:, None]) + (C_TONGUE * (0.7 + 0.3 * diff[:, None]) / np.maximum(ao[:, None], 0.5)) * w[:, None]
    col *= ao[:, None]

    # 眼睛：玻璃珠
    if "eye" in parts:
        we = 1 - smoothstep(0.0, 0.004, parts["eye"])
        if we.max() > 0:
            er = P["eye_r"]
            gx, gy = P["gaze"]
            ecol = np.zeros((n, 3), F)
            for ce, nn in model.eye_centers():
                rel = mq - ce
                dist = np.linalg.norm(rel, axis=-1)
                dn = rel / (dist[:, None] + 1e-9)
                gdir = nn + np.array([gx * 0.45, gy * 0.45, 0], F)
                gdir /= np.linalg.norm(gdir)
                ang = np.arccos(np.clip(dn @ gdir, -1, 1))
                isz = P["iris_size"]
                pupil = 1 - smoothstep(0.50 * isz, 0.58 * isz, ang)
                iris = 1 - smoothstep(0.80 * isz, 0.98 * isz, ang)
                base = C_SCLERA if P["sclera"] else C_IRIS * 0.8
                ic = C_IRIS_IN + (C_IRIS - C_IRIS_IN) * smoothstep(0.55 * isz, 0.85 * isz, ang)[:, None]
                if P["eye_mode"] == "angry":
                    ic = ic * 0.35; base = base * 0.35
                c1 = base * (1 - iris[:, None]) + ic * iris[:, None]
                c1 = c1 * (1 - pupil[:, None]) + C_PUPIL * pupil[:, None]
                ecol = np.where((dist < er * 1.3)[:, None], c1, ecol)
            ecol = ecol * (0.55 + 0.45 * np.clip(nrm @ L, 0, 1))[:, None] * (0.5 + 0.5 * ao[:, None])
            Hf = L2 + view; Hf /= np.linalg.norm(Hf)
            gloss = (np.clip(nrm @ H, 0, 1) ** 140
                     + 0.5 * np.clip(nrm @ Hf, 0, 1) ** 220
                     + 0.25 * (1 - np.clip(nrm @ view, 0, 1)) ** 3)
            ecol = ecol + (255 - ecol) * np.clip(gloss, 0, 1)[:, None]
            col = col * (1 - we[:, None]) + ecol * we[:, None]
    return col


# ---------------- 渲染 ----------------
def _trace(model, wx, wy, chunk=40000):
    """对一批正交光线（世界坐标 x, y）做光线步进并着色，返回 (rgb, alpha)。"""
    n_all = wx.size
    rgb = np.zeros((n_all, 3), F)
    alpha = np.zeros(n_all, F)
    L = np.array([-0.45, 0.70, 0.55], F); L /= np.linalg.norm(L)
    L2 = np.array([0.6, -0.1, 0.8], F); L2 /= np.linalg.norm(L2)
    view = np.array([0, 0, 1], F)
    rng = np.random.default_rng(7)
    for s in range(0, n_all, chunk):
        e = min(s + chunk, n_all)
        n = e - s
        o = np.stack([wx[s:e], wy[s:e], np.full(n, 1.6, F)], -1)
        t = np.zeros(n, F)
        hit = np.zeros(n, bool)
        active = (np.abs(o[:, 0]) < 1.7) & (np.abs(o[:, 1]) < 1.6)
        for _ in range(110):
            idx = np.nonzero(active)[0]
            if idx.size == 0:
                break
            p = o[idx].copy(); p[:, 2] -= t[idx]
            d = model.sdf_world(p)
            t[idx] += d * 0.85
            h = d < 2e-4
            hit[idx[h]] = True
            active[idx[h | (t[idx] > 3.2)]] = False
        idx = np.nonzero(hit)[0]
        if idx.size == 0:
            continue
        p = o[idx].copy(); p[:, 2] -= t[idx]
        eps = 8e-4
        nrm = np.stack([
            model.sdf_world(p + [eps, 0, 0]) - model.sdf_world(p - [eps, 0, 0]),
            model.sdf_world(p + [0, eps, 0]) - model.sdf_world(p - [0, eps, 0]),
            model.sdf_world(p + [0, 0, eps]) - model.sdf_world(p - [0, 0, eps])], -1).astype(F)
        nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True) + 1e-9
        rgb[s + idx] = shade(model, p.astype(F), nrm, view, L, L2, rng)
        alpha[s + idx] = 1.0
    return rgb, alpha


def _resolve(rgb, alpha, W, H, ss):
    """超采样结果按预乘 alpha 缩小，保证边缘不发黑。"""
    rgb = np.clip(rgb, 0, 255).reshape(H * ss, W * ss, 3)
    alpha = alpha.reshape(H * ss, W * ss)
    pre = (rgb * alpha[..., None]).astype(np.uint8)
    rgb_s = np.asarray(Image.fromarray(pre, "RGB").resize((W, H), Image.BOX)).astype(F)
    a_s = np.asarray(Image.fromarray((alpha * 255).astype(np.uint8), "L").resize((W, H), Image.BOX)).astype(F)
    a_s = np.asarray(Image.fromarray(a_s.astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.35))).astype(F)
    rgb_s = np.clip(rgb_s / np.maximum(a_s[..., None] / 255, 1e-3), 0, 255)
    return Image.fromarray(np.dstack([rgb_s, a_s]).astype(np.uint8), "RGBA")


def render(model, size=512, ss=3):
    """居中渲染（贴纸/皮肤素材用），自动裁掉透明边。"""
    N = size * ss
    span = 2.6
    px = span / N
    ys, xs = np.mgrid[0:N, 0:N].astype(F)
    wx = ((xs + 0.5) * px - span / 2).ravel()
    wy = (span / 2 - (ys + 0.5) * px - 0.02).ravel()
    del xs, ys
    im = _resolve(*_trace(model, wx, wy), size, size, ss)
    bb = im.getchannel("A").getbbox()
    return im.crop(bb) if bb else im


def render_view(model, W, H, s, tx, ty, ss=2):
    """按参考帧的像素坐标渲染：像素 (u, v) 对应世界坐标 ((u - tx) / s, (ty - v) / s)。"""
    vs, us = np.mgrid[0:H * ss, 0:W * ss].astype(F)
    wx = (((us + 0.5) / ss - tx) / s).ravel()
    wy = ((ty - (vs + 0.5) / ss) / s).ravel()
    return _resolve(*_trace(model, wx, wy), W, H, ss)


EXPRESSIONS = {
    "smile":   dict(),
    "laugh":   dict(mouth="open", eye_mode="none", squash=0.94, arm_pose="belly", mouth_y=0.40,
                    open_hw=0.31, open_depth=0.42, open_lip=0.05, open_corner=0.45, cheeks=0.08),
    "grin":    dict(mouth="grin", mouth_y=0.27, open_hw=0.24, open_depth=0.07, open_corner=1.5, open_lip=0.0),
    "angry":   dict(eye_mode="angry", mouth="frown", mouth_curve=1.5, mouth_w=0.19, arm_pose="hips", eye_r=0.095),
    "glance":  dict(gaze=(-1.5, 0.1), sclera=True, iris_size=0.72, eye_r=0.11, mouth="line", yaw=-0.12),
    "frown":   dict(roll=0.30, mouth="crooked", gaze=(-0.4, 0.3)),
    "sleepy":  dict(eye_mode="closed", mouth="o", squash=0.97, arm_angle=-0.85),
    "curious": dict(pitch=-0.18, gaze=(0.0, 0.6), mouth="line", arm_angle=-0.25, arm_swing=0.45),
    "back":    dict(yaw=math.pi),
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
        print("rendered", name, im.size, flush=True)

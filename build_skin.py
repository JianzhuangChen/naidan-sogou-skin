#!/usr/bin/env python3
"""生成「奶蛋」搜狗输入法(PC)皮肤：PNG 素材 + skin.ini + .ssf 打包。

奶蛋形象来自 assets/cutouts/ 下的抠图（由 tools/gc.py 从原始表情动图中抠出）。
"""
import os, math, struct, zlib, zipfile, random
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.abspath(__file__))
CUT = os.path.join(ROOT, "assets", "cutouts")
OUT = os.path.join(ROOT, "dist")
SRC = os.path.join(OUT, "naidan_skin")
STICK = os.path.join(OUT, "stickers")
for d in (SRC, STICK):
    os.makedirs(d, exist_ok=True)

SS = 4  # 超采样倍数，绘制后缩小以抗锯齿

# 配色：取自奶蛋原图（芥末黄身体、蓝绿色眼睛）
CREAM = (255, 248, 226, 255)
CREAM2 = (250, 236, 196, 255)
BORDER = (214, 178, 92, 255)
MUSTARD = (196, 160, 80, 255)
DASH = (230, 205, 140, 255)
EYE = (62, 128, 96, 255)
BROWN = (110, 78, 36, 255)
PINK = (236, 140, 150, 255)

EXPRESSIONS = {  # 文件名 -> 中文说明
    "lean": "往前探",
    "laugh": "嘿嘿笑",
    "biglaugh": "抱肚大笑",
    "angry": "生气叉腰",
    "glance": "偷偷瞄",
    "frown": "歪头皱眉",
    "back": "转身背影",
}


def canvas(w, h):
    return Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))


def down(img, w, h):
    return img.resize((w, h), Image.LANCZOS)


def _defringe(rgb, core, radius=6):
    """去毛边：边缘像素改用身体内侧颜色的归一化模糊（向外“渗色”），去掉混进来的灰色背景。"""
    import numpy as np
    c = np.asarray(core).astype(float)[..., None] / 255
    num = np.asarray(Image.fromarray((np.asarray(rgb) * c).astype("uint8")).filter(ImageFilter.GaussianBlur(radius))).astype(float)
    den = np.asarray(core.filter(ImageFilter.GaussianBlur(radius))).astype(float)[..., None] / 255
    est = np.clip(num / np.maximum(den, 1e-3), 0, 255)
    out = np.asarray(rgb).astype(float) * c + est * (1 - c)
    return Image.fromarray(out.astype("uint8"), "RGB")


def naidan(name, height=None, width=None):
    """读取一张奶蛋抠图：收边、去毛边、略提亮，按高或宽缩放。"""
    im = Image.open(os.path.join(CUT, f"cut_{name}.png")).convert("RGBA")
    alpha = im.getchannel("A")
    a = alpha.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.GaussianBlur(0.8))
    core = alpha.point(lambda v: 255 if v > 250 else 0).filter(ImageFilter.MinFilter(7))
    rgb = _defringe(im.convert("RGB"), core)
    rgb = ImageEnhance.Brightness(rgb).enhance(1.12)
    rgb = ImageEnhance.Color(rgb).enhance(1.08)
    im = Image.merge("RGBA", (*rgb.split(), a))
    if height:
        w = round(im.width * height / im.height)
        im = im.resize((w, height), Image.LANCZOS)
    elif width:
        h = round(im.height * width / im.width)
        im = im.resize((width, h), Image.LANCZOS)
    return im


def soft_shadow(size, box, alpha=60, blur=3):
    sh = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse(box, fill=(90, 60, 20, alpha))
    return sh.filter(ImageFilter.GaussianBlur(blur))


def star(d, cx, cy, r, fill, points=5):
    pts = []
    for i in range(points * 2):
        a = -math.pi / 2 + i * math.pi / points
        rr = r if i % 2 == 0 else r * 0.45
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    d.polygon(pts, fill=fill)


def heart(d, cx, cy, r, fill):
    d.ellipse((cx - r, cy - r * 0.7, cx, cy + r * 0.3), fill=fill)
    d.ellipse((cx, cy - r * 0.7, cx + r, cy + r * 0.3), fill=fill)
    d.polygon([(cx - r * 0.97, cy - r * 0.05), (cx + r * 0.97, cy - r * 0.05), (cx, cy + r)], fill=fill)


def panel(w, h, radius=14, seed=1):
    """奶油色圆角面板，芥末黄描边，散落小圆点。"""
    img = canvas(w, h)
    d = ImageDraw.Draw(img)
    r, b = radius * SS, 2 * SS
    d.rounded_rectangle((0, 0, w * SS - 1, h * SS - 1), r, fill=BORDER)
    d.rounded_rectangle((b, b, w * SS - 1 - b, h * SS - 1 - b), r - b, fill=CREAM)
    rnd = random.Random(seed)
    for _ in range(int(w * h / 900)):
        x = rnd.uniform(radius, w - radius) * SS
        y = rnd.uniform(6, h - 6) * SS
        rr = rnd.uniform(1.5, 3) * SS
        d.ellipse((x - rr, y - rr, x + rr, y + rr), fill=CREAM2)
    return img


def dashed(d, x0, x1, y):
    for x in range(x0, x1, 8):
        d.line((x * SS, y * SS, (x + 4) * SS, y * SS), fill=DASH, width=SS)


def clip_to(img, mask_img):
    """把贴在面板上的内容裁进面板的圆角范围。"""
    a = Image.composite(img.getchannel("A"), Image.new("L", img.size, 0), mask_img.getchannel("A"))
    img.putalpha(a)
    return img


def paste(dst, src, x, y):
    dst.alpha_composite(src, (int(x), int(y)))


# ---------- 横排候选栏 ----------
def make_horizontal():
    W, H = 380, 80
    base = panel(W, H, seed=3)
    dashed(ImageDraw.Draw(base), 14, W - 96, 34)
    img = down(base, W, H)
    # 右侧：完整的奶蛋（往前探），站在面板底边
    egg = naidan("lean", height=70)
    ex, ey = W - egg.width - 10, H - egg.height - 4
    paste(img, soft_shadow(img.size, (ex + 8, H - 12, ex + egg.width - 8, H - 3)), 0, 0)
    paste(img, egg, ex, ey)
    d = ImageDraw.Draw(img)
    star(d, ex - 6, 14, 4.5, MUSTARD)
    heart(d, W - 10, 14, 3.5, PINK)
    img.save(os.path.join(SRC, "bg_h.png"))
    return W, H


# ---------- 竖排候选框 ----------
def make_vertical():
    W, H = 210, 280
    base = panel(W, H, seed=7)
    dashed(ImageDraw.Draw(base), 14, W - 14, 34)
    img = down(base, W, H)
    shape = img.copy()
    # 右下角：抱肚大笑的奶蛋从底边探出来
    egg = naidan("biglaugh", width=98)
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    paste(layer, egg, W - egg.width - 6, H - egg.height + 8)
    paste(img, clip_to(layer, shape), 0, 0)
    d = ImageDraw.Draw(img)
    star(d, W - 112, H - 70, 4.5, MUSTARD)
    heart(d, W - 14, H - 96, 3.5, PINK)
    img.save(os.path.join(SRC, "bg_v.png"))
    return W, H


# ---------- 状态栏 ----------
ICON = 22


def icon_base():
    img = Image.new("RGBA", (ICON * SS, ICON * SS), (0, 0, 0, 0))
    return img, ImageDraw.Draw(img)


def font(sz):
    try:
        return ImageFont.load_default(sz)
    except TypeError:
        return ImageFont.load_default()


def icon_text(txt, fg, bg):
    img, d = icon_base()
    d.rounded_rectangle((SS, SS, ICON * SS - SS, ICON * SS - SS), 6 * SS, fill=bg)
    f = font(int(ICON * SS * (0.55 if len(txt) == 1 else 0.42)))
    bb = d.textbbox((0, 0), txt, font=f)
    d.text(((ICON * SS - (bb[2] - bb[0])) / 2 - bb[0], (ICON * SS - (bb[3] - bb[1])) / 2 - bb[1]), txt, font=f, fill=fg)
    return down(img, ICON, ICON)


def icon_moon(full):
    img, d = icon_base()
    c, r = ICON * SS / 2, ICON * SS * 0.36
    d.ellipse((c - r, c - r, c + r, c + r), fill=BROWN)
    if not full:
        d.ellipse((c - r * 0.4, c - r * 1.1, c + r * 1.5, c + r * 0.8), fill=(0, 0, 0, 0))
    return down(img, ICON, ICON)


def icon_punct(cn):
    img, d = icon_base()
    s = SS
    if cn:
        d.ellipse((5 * s, 12 * s, 11 * s, 18 * s), outline=BROWN, width=2 * s)
        d.ellipse((14 * s, 13 * s, 18 * s, 17 * s), fill=BROWN)
        d.line((17 * s, 16 * s, 15 * s, 20 * s), fill=BROWN, width=2 * s)
    else:
        d.ellipse((6 * s, 14 * s, 9 * s, 17 * s), fill=BROWN)
        d.ellipse((14 * s, 14 * s, 17 * s, 17 * s), fill=BROWN)
        d.line((16 * s, 16 * s, 14 * s, 20 * s), fill=BROWN, width=2 * s)
    return down(img, ICON, ICON)


def icon_keyboard():
    img, d = icon_base()
    s = SS
    d.rounded_rectangle((3 * s, 6 * s, 19 * s, 17 * s), 3 * s, outline=BROWN, width=2 * s)
    for y in (9, 12):
        for x in range(6, 17, 3):
            d.rectangle((x * s, y * s, (x + 1.5) * s, (y + 1.5) * s), fill=BROWN)
    d.rectangle((8 * s, 14.5 * s, 14 * s, 15.5 * s), fill=BROWN)
    return down(img, ICON, ICON)


def icon_menu():
    img, d = icon_base()
    s = SS
    for y in (7, 11, 15):
        d.rounded_rectangle((5 * s, y * s, 17 * s, (y + 2) * s), s, fill=BROWN)
    return down(img, ICON, ICON)


def icon_skin():
    img, d = icon_base()
    heart(d, ICON * SS / 2, ICON * SS * 0.48, ICON * SS * 0.34, PINK)
    return down(img, ICON, ICON)


STATUS_ICONS = {
    "cn_en": ("cn.png", "en.png"),
    "biaodian": ("punct_cn.png", "punct_en.png"),
    "quan_ban": ("full.png", "half.png"),
    "softkeyboard": ("keyboard.png",),
    "skinmanager": ("skin.png",),
    "menu": ("menu.png",),
}


def make_statusbar():
    icons = {
        "cn.png": icon_text("C", (255, 255, 255, 255), EYE),
        "en.png": icon_text("EN", (255, 255, 255, 255), BROWN),
        "punct_cn.png": icon_punct(True),
        "punct_en.png": icon_punct(False),
        "full.png": icon_moon(True),
        "half.png": icon_moon(False),
        "keyboard.png": icon_keyboard(),
        "menu.png": icon_menu(),
        "skin.png": icon_skin(),
    }
    for n, im in icons.items():
        im.save(os.path.join(SRC, n))

    H, head_w = 36, 50
    W = head_w + len(STATUS_ICONS) * (ICON + 4) + 10
    base = canvas(W, H)
    d = ImageDraw.Draw(base)
    d.rounded_rectangle((0, 0, W * SS - 1, H * SS - 1), 18 * SS, fill=BORDER)
    d.rounded_rectangle((2 * SS, 2 * SS, W * SS - 1 - 2 * SS, H * SS - 1 - 2 * SS), 16 * SS, fill=CREAM)
    img = down(base, W, H)
    shape = img.copy()
    # 左端：嘿嘿笑的奶蛋脸
    egg = naidan("laugh", width=40)
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    paste(layer, egg, 5, H - egg.height)
    paste(img, clip_to(layer, shape), 0, 0)
    img.save(os.path.join(SRC, "status.png"))

    pos, x, y = {}, head_w, (H - ICON) // 2
    for key in STATUS_ICONS:
        pos[key] = (x, y)
        x += ICON + 4
    return W, H, pos


# ---------- 表情贴纸 & 预览 ----------
def make_stickers():
    for name in EXPRESSIONS:
        egg = naidan(name, height=240)
        egg.save(os.path.join(STICK, f"naidan_{name}.png"))


def make_preview(hw, hh, sw, sh, pos):
    W, H = 640, 400
    img = Image.new("RGBA", (W, H), (255, 252, 242, 255))
    d = ImageDraw.Draw(img)
    rnd = random.Random(42)
    for _ in range(22):
        star(d, rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(3, 6), (240, 215, 150, 255))
    # 上排：表情一字排开
    eggs = [naidan(n, height=84 if n != "back" else 70) for n in EXPRESSIONS]
    gap = (W - 40 - sum(e.width for e in eggs)) / (len(eggs) - 1)
    x = 20
    for e in eggs:
        paste(img, e, x, 120 - e.height)
        x += e.width + gap
    d.text((20, 140), "NaiDan · Sogou IME Skin", font=font(20), fill=BROWN)
    # 横排候选栏
    h = Image.open(os.path.join(SRC, "bg_h.png"))
    paste(img, h, 20, 180)
    # 状态栏（叠上按钮）
    s = Image.open(os.path.join(SRC, "status.png"))
    for k, files in STATUS_ICONS.items():
        paste(s, Image.open(os.path.join(SRC, files[0])), *pos[k])
    paste(img, s, 20, 180 + hh + 16)
    # 竖排候选框
    v = Image.open(os.path.join(SRC, "bg_v.png")).resize((int(210 * 0.72), int(280 * 0.72)), Image.LANCZOS)
    paste(img, v, W - v.width - 24, 180)
    img = img.convert("RGB")
    img.save(os.path.join(SRC, "preview.png"))
    img.save(os.path.join(OUT, "preview.png"))


def bgr(r, g, b):
    return "0x%02x%02x%02x" % (b, g, r)


def make_ini(pos):
    sb = []
    for key, files in STATUS_ICONS.items():
        sb += [f"{key}={','.join(files)}", f"{key}_display=1", f"{key}_pos={pos[key][0]},{pos[key][1]}"]
    sb = "\n".join(sb)
    ini = f"""[General]
skin_name=奶蛋
skin_version=2.0
skin_author=JianzhuangChen
skin_email=
skin_info=芥末黄的奶蛋陪你打字～ 我没法解释，因为我只是一只奶蛋
skin_type=0

[Display]
font_ch=微软雅黑
font_en=Segoe UI
font_size=17
pinyin_color={bgr(140, 100, 40)}
zhongwen_color={bgr(90, 64, 28)}
zhongwen_first_color={bgr(*EYE[:3])}
comphint_color={bgr(*MUSTARD[:3])}

[Scheme_H1]
pic=bg_h.png
layout_horizontal=0,24,110
layout_vertical=0,30,30
pinyin_marge=10,4,16,100
zhongwen_marge=8,10,16,100
separator=

[Scheme_V1]
pic=bg_v.png
layout_horizontal=0,20,20
layout_vertical=0,40,110
pinyin_marge=10,4,16,16
zhongwen_marge=8,100,16,16
separator=

[StatusBar]
pic=status.png
{sb}
"""
    # 搜狗的 skin.ini 为 UTF-16 LE（带 BOM），CRLF 换行
    with open(os.path.join(SRC, "skin.ini"), "wb") as fp:
        fp.write(ini.replace("\n", "\r\n").encode("utf-16"))


# ---------- 打包 ----------
AES_KEY = bytes.fromhex("5236461AD385036690451628790336" "23DDBE6F03FF04E3CAD57FFCA350E49ED9")
AES_IV = bytes.fromhex("E07AAD35E090AA038A51FD05DF8C5D0F")


def files():
    return sorted(f for f in os.listdir(SRC) if not f.startswith("."))


def pack_zip(path):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files():
            z.write(os.path.join(SRC, f), f)


def pack_encrypted(path):
    from Crypto.Cipher import AES
    entries = []
    for f in files():
        name = f.encode("utf-16-le")
        data = open(os.path.join(SRC, f), "rb").read()
        entries.append(struct.pack("<I", len(name)) + name + struct.pack("<I", len(data)) + data)
    table_len = 4 * len(entries)
    off = 8 + table_len
    offsets = []
    for e in entries:
        offsets.append(off)
        off += len(e)
    body = struct.pack("<II", off, table_len) + struct.pack("<%dI" % len(offsets), *offsets) + b"".join(entries)
    plain = struct.pack("<I", len(body)) + zlib.compress(body, 9)
    pad = 16 - len(plain) % 16
    plain += bytes([pad]) * pad
    enc = AES.new(AES_KEY, AES.MODE_CBC, AES_IV).encrypt(plain)
    with open(path, "wb") as fp:
        fp.write(b"Skin" + struct.pack("<I", 2) + enc)


def verify_encrypted(path):
    """按 ssfconv 的解包逻辑回读一遍，确认结构正确。"""
    from Crypto.Cipher import AES
    b = open(path, "rb").read()
    assert b[:4] == b"Skin"
    dec = AES.new(AES_KEY, AES.MODE_CBC, AES_IV).decrypt(b[8:])
    data = zlib.decompress(dec[4:])
    ru = lambda o: struct.unpack("<I", data[o:o + 4])[0]
    n = ru(4)
    names = []
    for o in struct.unpack("I" * (n // 4), data[8:8 + n]):
        nl = ru(o)
        names.append(data[o + 4:o + 4 + nl].decode("utf-16"))
    assert names == files(), names
    return names


if __name__ == "__main__":
    hw, hh = make_horizontal()
    make_vertical()
    sw, sh, pos = make_statusbar()
    make_stickers()
    make_preview(hw, hh, sw, sh, pos)
    make_ini(pos)
    pack_zip(os.path.join(OUT, "奶蛋.ssf"))
    pack_encrypted(os.path.join(OUT, "奶蛋_新版格式.ssf"))
    print("verified:", verify_encrypted(os.path.join(OUT, "奶蛋_新版格式.ssf")))
    print("done ->", OUT)

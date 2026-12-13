#!/usr/bin/env python3
"""生成「奶蛋」搜狗输入法(PC)皮肤：PNG 素材 + skin.ini + .ssf 打包。"""
import os, io, math, struct, zlib, zipfile, random
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dist")
SRC = os.path.join(OUT, "naidan_skin")
os.makedirs(SRC, exist_ok=True)

SS = 4  # 超采样倍数，绘制后缩小以抗锯齿

# 配色
CREAM = (255, 249, 228, 255)
CREAM2 = (255, 240, 196, 255)
BORDER = (246, 200, 80, 255)
EGG = (255, 214, 64, 255)
EGG_DARK = (240, 178, 30, 255)
EGG_HI = (255, 240, 170, 255)
EYE = (46, 170, 90, 255)
EYE_DARK = (20, 90, 50, 255)
MOUTH = (120, 70, 20, 255)
BLUSH = (255, 150, 140, 150)
PINK = (255, 140, 160, 255)
BROWN = (130, 80, 25, 255)


def canvas(w, h):
    return Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))


def down(img, w, h):
    return img.resize((w, h), Image.LANCZOS)


def egg_polygon(cx, cy, w, h, n=200):
    """蛋形：上窄下宽。"""
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        x = math.cos(t)
        y = math.sin(t)
        # y<0 为上半部，收窄
        k = 0.82 if y < 0 else 1.0
        k2 = 1.12 if y < 0 else 0.92
        pts.append((cx + x * w / 2 * (k + (1 - k) * (1 - abs(y))), cy + y * h / 2 * k2))
    return pts


def draw_naidan(size, mood="smile", shadow=True):
    """画一只奶蛋，返回 size x size 的 RGBA。mood: smile / laugh / sleepy / wink"""
    S = size * SS
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    cx, cy = S / 2, S * 0.53
    ew, eh = S * 0.70, S * 0.80

    if shadow:
        sh = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        ImageDraw.Draw(sh).ellipse(
            (cx - ew * 0.42, cy + eh * 0.38, cx + ew * 0.42, cy + eh * 0.50), fill=(160, 110, 20, 70))
        img = Image.alpha_composite(img, sh)

    d = ImageDraw.Draw(img)
    # 描边 + 身体
    d.polygon(egg_polygon(cx, cy, ew + S * 0.03, eh + S * 0.03), fill=EGG_DARK)
    d.polygon(egg_polygon(cx, cy, ew, eh), fill=EGG)
    # 下半部阴影
    shade = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    sd.polygon(egg_polygon(cx + ew * 0.06, cy + eh * 0.08, ew * 0.92, eh * 0.86), fill=(0, 0, 0, 0))
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).polygon(egg_polygon(cx, cy, ew, eh), fill=255)
    inner = Image.new("L", (S, S), 0)
    ImageDraw.Draw(inner).polygon(egg_polygon(cx - ew * 0.05, cy - eh * 0.05, ew * 0.98, eh * 0.96), fill=255)
    rim = Image.eval(Image.composite(Image.new("L", (S, S), 0), mask, inner), lambda v: v * 0.35)
    rim = rim.filter(ImageFilter.GaussianBlur(S * 0.02))
    img = Image.composite(Image.new("RGBA", (S, S), EGG_DARK), img, rim)
    d = ImageDraw.Draw(img)
    # 高光
    hl = Image.new("L", (S, S), 0)
    ImageDraw.Draw(hl).ellipse(
        (cx - ew * 0.28, cy - eh * 0.38, cx - ew * 0.12, cy - eh * 0.22), fill=200)
    hl = hl.rotate(-25, center=(cx - ew * 0.2, cy - eh * 0.3)).filter(ImageFilter.GaussianBlur(S * 0.012))
    img = Image.composite(Image.new("RGBA", (S, S), EGG_HI), img, hl)
    d = ImageDraw.Draw(img)

    # 眼睛
    ey = cy - eh * 0.02
    ex = ew * 0.17
    er = S * 0.072
    for sx in (-1, 1):
        x = cx + sx * ex
        if mood == "sleepy" or (mood == "wink" and sx == 1) or mood == "laugh":
            # 弯弯眼
            lw = max(2, int(S * 0.022))
            if mood == "laugh":
                d.arc((x - er, ey - er * 0.6, x + er, ey + er * 1.2), 200, 340, fill=EYE_DARK, width=lw)
            else:
                d.arc((x - er, ey - er * 1.1, x + er, ey + er * 0.7), 20, 160, fill=EYE_DARK, width=lw)
        else:
            d.ellipse((x - er, ey - er * 1.08, x + er, ey + er * 1.08), fill=EYE_DARK)
            d.ellipse((x - er * 0.86, ey - er * 0.94, x + er * 0.86, ey + er * 0.94), fill=EYE)
            d.ellipse((x - er * 0.45, ey - er * 0.55, x + er * 0.45, ey + er * 0.55), fill=EYE_DARK)
            d.ellipse((x - er * 0.55, ey - er * 0.80, x - er * 0.05, ey - er * 0.30), fill=(255, 255, 255, 255))
            d.ellipse((x + er * 0.15, ey + er * 0.20, x + er * 0.40, ey + er * 0.45), fill=(255, 255, 255, 220))

    # 腮红
    bl = Image.new("L", (S, S), 0)
    bd = ImageDraw.Draw(bl)
    for sx in (-1, 1):
        x = cx + sx * ew * 0.30
        bd.ellipse((x - S * 0.055, ey + er * 1.1, x + S * 0.055, ey + er * 1.1 + S * 0.04), fill=150)
    img = Image.composite(Image.new("RGBA", (S, S), BLUSH[:3] + (255,)), img, bl.filter(ImageFilter.GaussianBlur(S * 0.008)))
    d = ImageDraw.Draw(img)

    # 小嘴
    my = ey + er * 1.55
    mw = S * 0.05
    lw = max(2, int(S * 0.016))
    if mood == "laugh":
        d.chord((cx - mw * 1.3, my - mw * 0.6, cx + mw * 1.3, my + mw * 1.6), 0, 180, fill=MOUTH)
        d.chord((cx - mw * 0.7, my + mw * 0.5, cx + mw * 0.7, my + mw * 1.5), 0, 180, fill=PINK)
    elif mood == "sleepy":
        d.ellipse((cx - mw * 0.35, my, cx + mw * 0.35, my + mw * 0.6), fill=MOUTH)
    else:
        d.arc((cx - mw, my - mw * 0.8, cx + mw, my + mw * 0.6), 20, 160, fill=MOUTH, width=lw)
    return down(img, size, size)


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


def panel(w, h, radius=14, deco=True, seed=1):
    """奶油色圆角面板，带蛋黄描边与圆点。"""
    img = canvas(w, h)
    d = ImageDraw.Draw(img)
    r = radius * SS
    b = 2 * SS
    d.rounded_rectangle((0, 0, w * SS - 1, h * SS - 1), r, fill=BORDER)
    d.rounded_rectangle((b, b, w * SS - 1 - b, h * SS - 1 - b), r - b, fill=CREAM)
    if deco:
        rnd = random.Random(seed)
        for _ in range(int(w * h / 900)):
            x = rnd.uniform(radius, w - radius) * SS
            y = rnd.uniform(6, h - 6) * SS
            rr = rnd.uniform(1.5, 3) * SS
            d.ellipse((x - rr, y - rr, x + rr, y + rr), fill=CREAM2)
    return img


def paste(dst, src, x, y):
    dst.alpha_composite(src, (int(x), int(y)))


# ---------- 横排候选栏 ----------
def make_horizontal():
    W, H = 360, 76
    img = panel(W, H, seed=3)
    d = ImageDraw.Draw(img)
    # 拼音区与候选区之间的分隔虚线
    for x in range(14, W - 80, 8):
        d.line(((x) * SS, 33 * SS, (x + 4) * SS, 33 * SS), fill=(246, 210, 120, 255), width=SS)
    img = down(img, W, H)
    # 右侧奶蛋
    egg = draw_naidan(70, "smile")
    paste(img, egg, W - 74, 3)
    d = ImageDraw.Draw(img)
    star(d, W - 82, 14, 5, (255, 200, 60, 255))
    heart(d, W - 12, 60, 4, PINK)
    img.save(os.path.join(SRC, "bg_h.png"))
    return W, H


# ---------- 竖排候选框 ----------
def make_vertical():
    W, H = 200, 260
    img = panel(W, H, seed=7)
    d = ImageDraw.Draw(img)
    for x in range(14, W - 14, 8):
        d.line((x * SS, 34 * SS, (x + 4) * SS, 34 * SS), fill=(246, 210, 120, 255), width=SS)
    img = down(img, W, H)
    egg = draw_naidan(64, "wink")
    paste(img, egg, W - 66, H - 66)
    d = ImageDraw.Draw(img)
    star(d, W - 70, H - 58, 5, (255, 200, 60, 255))
    heart(d, W - 16, H - 70, 4, PINK)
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
    c = ICON * SS / 2
    r = ICON * SS * 0.36
    d.ellipse((c - r, c - r, c + r, c + r), fill=BROWN)
    if not full:
        d.ellipse((c - r * 0.4, c - r * 1.1, c + r * 1.5, c + r * 0.8), fill=(0, 0, 0, 0))
    return down(img, ICON, ICON)


def icon_punct(cn):
    img, d = icon_base()
    s = SS
    if cn:  # 中文句号 + 逗号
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
    for row, y in enumerate((9, 12)):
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

    H = 36
    egg_w = 42
    n_btn = 6
    W = egg_w + n_btn * (ICON + 4) + 10
    img = canvas(W, H)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, W * SS - 1, H * SS - 1), 18 * SS, fill=BORDER)
    d.rounded_rectangle((2 * SS, 2 * SS, W * SS - 1 - 2 * SS, H * SS - 1 - 2 * SS), 16 * SS, fill=CREAM)
    img = down(img, W, H)
    egg = draw_naidan(38, "smile", shadow=False)
    paste(img, egg, 3, -1)
    img.save(os.path.join(SRC, "status.png"))

    pos = {}
    x = egg_w
    y = (H - ICON) // 2
    for key in ("cn_en", "biaodian", "quan_ban", "softkeyboard", "skinmanager", "menu"):
        pos[key] = (x, y)
        x += ICON + 4
    return W, H, pos


# ---------- 皮肤预览图 ----------
def make_preview(hw, hh, sw, sh, pos):
    W, H = 420, 300
    img = Image.new("RGBA", (W, H), (255, 253, 245, 255))
    d = ImageDraw.Draw(img)
    rnd = random.Random(42)
    for _ in range(18):
        star(d, rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(3, 7), (255, 226, 140, 255))
    big = draw_naidan(150, "laugh")
    paste(img, big, 20, 10)
    for m, x in (("smile", 190), ("wink", 260), ("sleepy", 330)):
        paste(img, draw_naidan(66, m), x, 60)
    f = font(22)
    d.text((200, 20), "NaiDan Skin", font=f, fill=BROWN)
    h = Image.open(os.path.join(SRC, "bg_h.png"))
    paste(img, h, (W - hw) // 2, 175)
    s = Image.open(os.path.join(SRC, "status.png"))
    icon_files = {"cn_en": "cn.png", "biaodian": "punct_cn.png", "quan_ban": "half.png",
                  "softkeyboard": "keyboard.png", "skinmanager": "skin.png", "menu": "menu.png"}
    for k, f in icon_files.items():
        paste(s, Image.open(os.path.join(SRC, f)), *pos[k])
    paste(img, s, (W - sw) // 2, 175 + hh + 14)
    img.convert("RGB").save(os.path.join(SRC, "preview.png"))
    img.convert("RGB").save(os.path.join(OUT, "preview.png"))
    # 表情小图，顺便给用户留着用
    for m in ("smile", "laugh", "wink", "sleepy"):
        draw_naidan(256, m).save(os.path.join(OUT, f"naidan_{m}.png"))


def bgr(r, g, b):
    return "0x%02x%02x%02x" % (b, g, r)


def make_ini(hw, hh, vw, vh, sw, sh, pos):
    ini = f"""[General]
skin_name=奶蛋
skin_version=1.0
skin_author=Claude
skin_email=
skin_info=黄澄澄的奶蛋陪你打字～ 我没法解释，因为我只是一只奶蛋
skin_type=0

[Display]
font_ch=微软雅黑
font_en=Segoe UI
font_size=17
pinyin_color={bgr(150, 100, 30)}
zhongwen_color={bgr(90, 60, 20)}
zhongwen_first_color={bgr(46, 150, 80)}
comphint_color={bgr(200, 150, 60)}

[Scheme_H1]
pic=bg_h.png
layout_horizontal=0,24,96
layout_vertical=0,30,30
pinyin_marge=10,4,16,90
zhongwen_marge=8,10,16,90
separator=

[Scheme_V1]
pic=bg_v.png
layout_horizontal=0,20,20
layout_vertical=0,40,72
pinyin_marge=10,4,16,16
zhongwen_marge=8,70,16,16
separator=

[StatusBar]
pic=status.png
cn_en=cn.png,en.png
cn_en_display=1
cn_en_pos={pos['cn_en'][0]},{pos['cn_en'][1]}
biaodian=punct_cn.png,punct_en.png
biaodian_display=1
biaodian_pos={pos['biaodian'][0]},{pos['biaodian'][1]}
quan_ban=full.png,half.png
quan_ban_display=1
quan_ban_pos={pos['quan_ban'][0]},{pos['quan_ban'][1]}
softkeyboard=keyboard.png
softkeyboard_display=1
softkeyboard_pos={pos['softkeyboard'][0]},{pos['softkeyboard'][1]}
skinmanager=skin.png
skinmanager_display=1
skinmanager_pos={pos['skinmanager'][0]},{pos['skinmanager'][1]}
menu=menu.png
menu_display=1
menu_pos={pos['menu'][0]},{pos['menu'][1]}
"""
    # 搜狗的 skin.ini 为 UTF-16 LE(带 BOM)，CRLF 换行
    with open(os.path.join(SRC, "skin.ini"), "wb") as fp:
        fp.write(ini.replace("\n", "\r\n").encode("utf-16"))


# ---------- 打包 ----------
AES_KEY = bytes.fromhex("5236461AD385036690451628790336 23DDBE6F03FF04E3CAD57FFCA350E49ED9".replace(" ", ""))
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
    vw, vh = make_vertical()
    sw, sh, pos = make_statusbar()
    make_preview(hw, hh, sw, sh, pos)
    make_ini(hw, hh, vw, vh, sw, sh, pos)
    pack_zip(os.path.join(OUT, "奶蛋.ssf"))
    pack_encrypted(os.path.join(OUT, "奶蛋_新版格式.ssf"))
    print("verified:", verify_encrypted(os.path.join(OUT, "奶蛋_新版格式.ssf")))
    print("done ->", OUT)

#!/usr/bin/env python3
"""新的主体区填充素材：标题＋图解/流程图/时间线/对比卡。
不依赖 render_full，只负责生成透明主画面图层。
"""
import math
import pathlib
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
ENTITY_DIR = pathlib.Path(r"D:\Model\Analysis\Video\2026-12-12_华为终端预警\entities")

BG = (10, 14, 22)
WHITE = (242, 245, 249)
MUTED = (139, 152, 168)
DIM = (72, 86, 106)
ACCENT = (255, 200, 87)
LINE = (34, 45, 62)
CARD = (14, 21, 35)
CARD_LINE = (36, 49, 72)
BLUE = (113, 171, 255)
RED = (220, 112, 104)

MSYH_B = "C:/Windows/Fonts/msyhbd.ttc"
MSYH_R = "C:/Windows/Fonts/msyh.ttc"
BAHN = "C:/Windows/Fonts/bahnschrift.ttf"

_fonts = {}


def font(path, size):
    key = (path, size)
    if key not in _fonts:
        _fonts[key] = ImageFont.truetype(path, size)
    return _fonts[key]


F_KICKER = font(MSYH_B, 24)
F_TITLE = font(MSYH_B, 44)
F_SECTION = font(MSYH_B, 36)
F_H2 = font(MSYH_B, 30)
F_H3 = font(MSYH_B, 26)
F_BODY = font(MSYH_R, 26)
F_BODY_S = font(MSYH_R, 22)
F_BODY_B = font(MSYH_B, 26)
F_TAG = font(MSYH_B, 22)
F_MIN = font(MSYH_R, 20)
F_NUM = font(BAHN, 86)
F_NUM_M = font(BAHN, 58)
F_BIG = font(MSYH_B, 58)


_logo_cache = {}


def entity_logo(filename):
    """Preload any logo/tile from the case entities folder."""
    if filename not in _logo_cache:
        _logo_cache[filename] = Image.open(ENTITY_DIR / filename).convert("RGBA")
    return _logo_cache[filename]


def brand_logo(name):
    return entity_logo(f"logo_{name}.png")


def paste_brand_logo(layer, name, cx, cy, box_w=104, box_h=47):
    paste_entity_logo(layer, f"logo_{name}.png", cx, cy, box_w, box_h)


def paste_entity_logo(layer, filename, cx, cy, box_w=80, box_h=60):
    logo = entity_logo(filename)
    w, h = logo.size
    k = min(box_w / w, box_h / h)
    nw, nh = max(1, int(round(w * k))), max(1, int(round(h * k)))
    logo = logo.resize((nw, nh), Image.LANCZOS)
    layer.paste(logo, (int(round(cx - nw / 2)), int(round(cy - nh / 2))), logo)


def header_entity_logos(layer, *items):
    """Small logo strip at the top-right of a fill header."""
    for filename, cx, cy, bw, bh in items:
        paste_entity_logo(layer, filename, cx, cy, bw, bh)


def logo_label(layer, d, filename, x, y, label, logo_h=22):
    logo = entity_logo(filename)
    bbox = logo.getchannel("A").getbbox()
    if bbox:
        logo = logo.crop(bbox)
    k = logo_h / logo.height
    logo = logo.resize((max(1, int(round(logo.width * k))), logo_h), Image.LANCZOS)
    layer.paste(logo, (int(round(x)), int(round(y))), logo)
    d.text((x + logo.width + 8, y - 4), label, font=F_BODY_S, fill=MUTED)


def fill_header(d, kicker, title):
    d.rectangle([84, 386, 96, 398], fill=ACCENT)
    d.text((110, 376), kicker, font=F_KICKER, fill=MUTED)
    size = 44
    while size > 30:
        f = font(MSYH_B, size)
        if d.textlength(title, font=f) <= 912:
            break
        size -= 2
    f = font(MSYH_B, size)
    if d.textlength(title, font=f) <= 912:
        d.text((84, 420), title, font=f, fill=WHITE)
    else:
        lines, cur = [], ""
        for ch in title:
            if d.textlength(cur + ch, font=f) > 912 and cur:
                lines.append(cur)
                cur = ch
            else:
                cur += ch
        lines.append(cur)
        y = 420
        for ln in lines[:2]:
            d.text((84, y), ln, font=f, fill=WHITE)
            y += int(size * 1.25)
        d.text((84, 520), kicker, font=F_MIN, fill=DIM)


def card(d, box, fill=CARD, outline=CARD_LINE, radius=24, width=2):
    d.rounded_rectangle(list(box), radius=radius, fill=fill, outline=outline, width=width)


def pill(d, cx, cy, text, f=None, bg=ACCENT, fg=(16, 22, 34), padx=16, pady=8):
    f = f or F_TAG
    w = d.textlength(text, font=f) + padx * 2
    h = f.size + pady * 2
    d.rounded_rectangle([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2],
                        radius=h / 2, fill=bg)
    d.text((cx, cy), text, font=f, fill=fg, anchor="mm")


def arrow(d, p0, p1, color=ACCENT, width=4, head=15):
    x0, y0 = p0
    x1, y1 = p1
    d.line([p0, p1], fill=color, width=width)
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy)
    if L < 1:
        return
    ux, uy = dx / L, dy / L
    bx, by = x1 - ux * head, y1 - uy * head
    px, py = -uy, ux
    hw = head * 0.55
    d.polygon([(x1, y1), (bx + px * hw, by + py * hw), (bx - px * hw, by - py * hw)],
              fill=color)


def check(d, cx, cy, s=26, color=ACCENT, ok=True, width=5):
    if ok:
        d.line([(cx - s * 0.65, cy), (cx - s * 0.15, cy + s * 0.45), (cx + s * 0.7, cy - s * 0.55)],
               fill=color, width=width, joint="curve")
    else:
        d.line([(cx - s * 0.5, cy - s * 0.5), (cx + s * 0.5, cy + s * 0.5)],
               fill=color, width=width)
        d.line([(cx + s * 0.5, cy - s * 0.5), (cx - s * 0.5, cy + s * 0.5)],
               fill=color, width=width)


def warn_triangle(d, cx, cy, s=60, color=ACCENT):
    d.polygon([(cx, cy - s), (cx + s * 0.9, cy + s * 0.72), (cx - s * 0.9, cy + s * 0.72)],
              fill=color)
    d.text((cx, cy + s * 0.20), "!", font=font(BAHN, int(s * 0.95)), fill=BG, anchor="mm")


def clock(d, cx, cy, r=120, color=ACCENT):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=color, width=6)
    for i in range(12):
        a = math.radians(i * 30 - 90)
        x0, y0 = cx + math.cos(a) * r * 0.82, cy + math.sin(a) * r * 0.82
        x1, y1 = cx + math.cos(a) * r * 0.92, cy + math.sin(a) * r * 0.92
        d.line([(x0, y0), (x1, y1)], fill=MUTED, width=3)
    d.line([(cx, cy), (cx, cy - r * 0.58)], fill=WHITE, width=7)
    d.line([(cx, cy), (cx + r * 0.42, cy + r * 0.18)], fill=color, width=7)
    d.ellipse([cx - 9, cy - 9, cx + 9, cy + 9], fill=color)


def chip(d, cx, cy, w=150, h=100, label="内存", accent=True):
    outline = ACCENT if accent else DIM
    d.rounded_rectangle([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2],
                        radius=14, fill=(19, 27, 44), outline=outline, width=3)
    for i in range(4):
        off = -w * 0.30 + i * w * 0.20
        d.line([(cx + off, cy - h / 2 - 10), (cx + off, cy - h / 2)], fill=outline, width=3)
        d.line([(cx + off, cy + h / 2), (cx + off, cy + h / 2 + 10)], fill=outline, width=3)
    if label:
        d.text((cx, cy), label, font=font(MSYH_B, max(18, int(h * 0.27))),
               fill=WHITE if accent else MUTED, anchor="mm")


def phone(d, cx, cy, w=180, h=340, accent=True):
    outline = ACCENT if accent else (150, 163, 182)
    d.rounded_rectangle([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2],
                        radius=28, fill=(9, 13, 22), outline=outline, width=4)
    d.rounded_rectangle([cx - w / 2 + 12, cy - h / 2 + 30, cx + w / 2 - 12, cy + h / 2 - 28],
                        radius=18, outline=(35, 46, 64), width=2)
    d.rounded_rectangle([cx - w * 0.18, cy - h / 2 + 12, cx + w * 0.18, cy - h / 2 + 20],
                        radius=4, fill=outline)


def server(d, cx, cy, w=160, h=260):
    x0, y0 = cx - w / 2, cy - h / 2
    d.rounded_rectangle([x0, y0, x0 + w, y0 + h], radius=18, fill=CARD,
                        outline=CARD_LINE, width=2)
    for i in range(3):
        yy = y0 + 26 + i * (h - 52) / 3
        d.rounded_rectangle([x0 + 16, yy, x0 + w - 16, yy + 52], radius=10,
                            fill=(18, 27, 44), outline=(42, 56, 80), width=2)
        d.ellipse([x0 + w - 48, yy + 18, x0 + w - 34, yy + 32], fill=ACCENT)


def receipt(d, cx, cy, w=150, h=250, label="账单"):
    x0, y0 = cx - w / 2, cy - h / 2
    d.rounded_rectangle([x0, y0, x0 + w, y0 + h], radius=12, fill=(19, 27, 44),
                        outline=ACCENT, width=2)
    for i in range(3):
        yy = y0 + 50 + i * 42
        d.line([(x0 + 24, yy), (x0 + w - 24, yy)], fill=(55, 70, 95), width=3)
    d.text((cx, y0 + h - 44), label, font=F_H3, fill=ACCENT, anchor="mm")


# ---------- scenes ----------
def scene_open1(layer, d):
    fill_header(d, "2026.12.12 · 华为心声社区", "华为终端：提前预警")
    card(d, (84, 600, 340, 1320), fill=(14, 21, 35))
    d.text((212, 760), "12.12", font=font(BAHN, 76), fill=ACCENT, anchor="mm")
    d.text((212, 855), "2026", font=font(BAHN, 44), fill=MUTED, anchor="mm")
    warn_triangle(d, 212, 1050, 68)
    d.text((212, 1220), "一条预警", font=F_BODY, fill=MUTED, anchor="mm")
    card(d, (368, 600, 996, 1320), fill=(17, 24, 38), outline=(44, 58, 82))
    d.text((406, 686), "“", font=font(MSYH_B, 116), fill=ACCENT)
    d.multiline_text((406, 760), "明后年，\n华为终端\n可能遇到暂时困难。",
                     font=font(MSYH_B, 42), fill=WHITE, spacing=18)
    d.text((406, 1190), "徐直军 · 2026 全球核心供应伙伴大会", font=F_BODY_S, fill=MUTED)


def scene_open2(layer, d):
    fill_header(d, "看似普通的一句预警", "企业说困难，不正常吗？")
    card(d, (84, 600, 470, 1320), fill=(14, 21, 35))
    d.text((277, 790), "?", font=font(BAHN, 210), fill=(42, 56, 78), anchor="mm")
    d.text((277, 1080), "企业说困难", font=F_BODY_B, fill=MUTED, anchor="ma")
    d.text((277, 1140), "不稀奇", font=F_BODY_B, fill=WHITE, anchor="ma")
    card(d, (494, 600, 996, 1320), fill=(18, 25, 40), outline=(50, 64, 88))
    clock(d, 745, 800, 140)
    d.text((745, 1020), "有意思的是", font=F_BODY, fill=MUTED, anchor="ma")
    d.text((745, 1080), "时间点", font=font(MSYH_B, 56), fill=ACCENT, anchor="ma")
    d.text((745, 1180), "2026.12.12", font=font(BAHN, 32), fill=MUTED, anchor="ma")


def scene_climb(layer, d):
    fill_header(d, "同一场讲话的落差", "正往上冲的人，突然预警")
    card(d, (84, 600, 996, 1330), fill=(13, 20, 34))
    d.line([(150, 1210), (930, 1210)], fill=LINE, width=2)
    d.line([(150, 1210), (150, 690)], fill=LINE, width=2)
    pts = [(190, 1160), (320, 1080), (460, 980), (600, 890), (740, 810), (900, 750)]
    d.line(pts, fill=ACCENT, width=8, joint="curve")
    warn_triangle(d, 900, 685, 56)
    d.text((885, 610), "提前一年", font=F_BODY_B, fill=WHITE, anchor="ra")
    d.text((185, 620), "正往上冲", font=F_BODY_B, fill=MUTED)
    d.text((190, 1240), "时间 / 示意", font=F_BODY_S, fill=DIM)
    pill(d, 540, 1300, "预警", F_TAG)


def scene_parts(layer, d):
    fill_header(d, "先说涨成什么样", "旗舰手机最贵的零件变了")
    for x0, x1, label, now in [(84, 512, "去年", False), (568, 996, "现在", True)]:
        cx = (x0 + x1) // 2
        card(d, (x0, 600, x1, 1130), fill=(15, 22, 36), outline=ACCENT if now else CARD_LINE,
             width=2)
        d.text((cx, 640), label, font=F_SECTION, fill=ACCENT if now else MUTED, anchor="ma")
        phone(d, cx, 860, 180, 330, accent=now)
        if now:
            d.rounded_rectangle([cx - 67, 790, cx + 67, 858], radius=14, fill=(22, 31, 49),
                                outline=ACCENT, width=3)
            d.text((cx, 824), "内存", font=F_H3, fill=WHITE, anchor="mm")
            d.rounded_rectangle([cx - 48, 890, cx + 48, 942], radius=10, fill=(17, 25, 40),
                                outline=(45, 58, 80), width=2)
            d.text((cx, 916), "芯片", font=font(MSYH_B, 22), fill=MUTED, anchor="mm")
            d.text((cx, 1040), "最贵", font=F_BODY_B, fill=ACCENT, anchor="ma")
        else:
            d.rounded_rectangle([cx - 44, 802, cx + 44, 854], radius=12, fill=(19, 27, 44),
                                outline=DIM, width=2)
            d.text((cx, 828), "内存", font=font(MSYH_B, 22), fill=MUTED, anchor="mm")
            d.rounded_rectangle([cx - 48, 890, cx + 48, 942], radius=10, fill=(17, 25, 40),
                                outline=(45, 58, 80), width=2)
            d.text((cx, 916), "芯片", font=font(MSYH_B, 22), fill=MUTED, anchor="mm")
            d.text((cx, 1040), "不起眼", font=F_BODY_B, fill=MUTED, anchor="ma")
    arrow(d, (450, 860), (520, 860), color=MUTED, width=4, head=16)
    d.text((540, 1190), "不是芯片，是内存", font=font(MSYH_B, 54), fill=WHITE, anchor="mm")
    d.text((996, 1245), "示意", font=F_MIN, fill=DIM, anchor="ra")


def scene_why(layer, d):
    fill_header(d, "到这儿，问题就来了", "内存涨价，全行业一样买")
    chip(d, 540, 660, 210, 104, "内存涨价", accent=True)
    brand_y = [185, 420, 655, 890]
    d.line([(185, 750), (890, 750)], fill=CARD_LINE, width=4)
    arrow(d, (540, 712), (540, 748), color=CARD_LINE, width=3, head=10)
    for i, (cx, name) in enumerate(zip(brand_y, ["小米", "OPPO", "vivo", "华为"])):
        arrow(d, (cx, 752), (cx, 792), color=CARD_LINE, width=3, head=10)
        now = i == 3
        card(d, (cx - 88, 800, cx + 88, 1005), fill=(15, 22, 36),
             outline=ACCENT if now else CARD_LINE, width=2)
        paste_brand_logo(layer, {"小米": "xiaomi", "OPPO": "oppo", "vivo": "vivo", "华为": "huawei"}[name],
                         cx, 832, box_w=104, box_h=44)
        d.text((cx, 900), name, font=font(MSYH_B, 36), fill=WHITE, anchor="mm")
        d.text((cx, 952), "手机厂商", font=F_BODY_S, fill=MUTED, anchor="mm")
        if now:
            d.text((cx, 1025), "提前一年", font=F_BODY_B, fill=ACCENT, anchor="ma")
        else:
            d.text((cx, 1025), "一样得买", font=F_BODY_S, fill=MUTED, anchor="ma")
    d.text((540, 1120), "凭啥只有华为", font=font(MSYH_B, 52), fill=WHITE, anchor="mm")
    d.text((540, 1190), "提前一年预警？", font=font(MSYH_B, 52), fill=ACCENT, anchor="mm")


def scene_half(layer, d):
    fill_header(d, "这话对一半", "差别不在贵不贵，在“靠什么活”")
    card(d, (84, 600, 480, 1120), fill=(15, 22, 36))
    paste_entity_logo(layer, "logo_apple.png", 148, 638, 42, 50)
    d.text((188, 638), "苹果", font=F_BODY_B, fill=MUTED, anchor="lm")
    d.text((282, 735), "贵", font=font(MSYH_B, 110), fill=MUTED, anchor="mm")
    d.text((282, 850), "高端机，内存用得多", font=F_BODY, fill=WHITE, anchor="ma")
    d.text((282, 900), "挨打更狠？", font=F_BODY, fill=MUTED, anchor="ma")
    pill(d, 282, 1020, "只对一半", F_TAG)
    card(d, (506, 600, 996, 1120), fill=(19, 27, 43), outline=ACCENT, width=2)
    d.text((751, 665), "更关键", font=F_BODY_B, fill=MUTED, anchor="ma")
    d.text((751, 760), "靠什么活", font=font(MSYH_B, 54), fill=ACCENT, anchor="mm")
    for i, (name, label) in enumerate([("1", "生态"), ("2", "内存"), ("3", "说给谁听")]):
        yy = 880 + i * 62
        d.ellipse([590, yy - 18, 626, yy + 18], fill=ACCENT)
        d.text((608, yy), name, font=font(BAHN, 23), fill=BG, anchor="mm")
        d.text((648, yy), label, font=F_BODY_B, fill=WHITE, anchor="lm")
    d.text((746, 1230), "下一页，一条一条拆", font=F_BODY_S, fill=DIM, anchor="ma")


def scene_eco(layer, d):
    fill_header(d, "第一条", "华为得养生态")
    header_entity_logos(
        layer,
        ("logo_huawei.png", 955, 425, 64, 64),
        ("logo_harmonyos.png", 835, 425, 154, 38),
    )
    card(d, (84, 600, 524, 800), fill=(15, 22, 36))
    d.text((304, 640), "别人卖手机", font=F_H2, fill=MUTED, anchor="ma")
    d.text((304, 720), "做生意", font=F_SECTION, fill=WHITE, anchor="mm")
    card(d, (556, 600, 996, 800), fill=(19, 27, 43), outline=ACCENT, width=2)
    d.text((776, 640), "华为卖手机", font=F_H2, fill=MUTED, anchor="ma")
    d.text((776, 720), "养鸿蒙", font=F_SECTION, fill=ACCENT, anchor="mm")
    card(d, (84, 840, 996, 1320), fill=(16, 23, 38))
    d.text((540, 900), "生态投入  ÷  销量  =  每台分摊", font=F_H2, fill=WHITE, anchor="mm")
    d.line([(120, 945), (960, 945)], fill=LINE, width=2)
    d.text((120, 985), "销量高", font=F_BODY_B, fill=WHITE)
    d.rounded_rectangle([300, 978, 760, 1032], radius=18, fill=(20, 30, 48), outline=CARD_LINE, width=2)
    arrow(d, (320, 1005), (740, 1005), color=ACCENT, width=5, head=16)
    d.text((820, 1005), "每台薄", font=F_BODY_B, fill=ACCENT, anchor="lm")
    d.text((120, 1110), "销量掉", font=F_BODY_B, fill=WHITE)
    d.rounded_rectangle([300, 1103, 500, 1157], radius=18, fill=(20, 30, 48), outline=CARD_LINE, width=2)
    arrow(d, (320, 1130), (480, 1130), color=MUTED, width=5, head=16)
    d.text((540, 1130), "每台厚 / 摊不平", font=F_BODY_B, fill=WHITE, anchor="lm")
    d.text((540, 1250), "所以它比谁都在乎这个“量”", font=F_BODY, fill=MUTED, anchor="mm")


def scene_power(layer, d):
    fill_header(d, "第二条", "内存这一环，说不上话")
    header_entity_logos(layer, ("logo_huawei.png", 955, 425, 64, 64))
    card(d, (84, 600, 512, 860), fill=(15, 22, 36))
    chip(d, 298, 675, 150, 80, "芯片", accent=True)
    d.text((298, 760), "能自己设计", font=F_H2, fill=WHITE, anchor="ma")
    card(d, (536, 600, 996, 860), fill=(15, 22, 36))
    chip(d, 766, 675, 150, 80, "内存", accent=False)
    d.text((766, 760), "标准件，得外购", font=F_H2, fill=WHITE, anchor="ma")
    card(d, (84, 900, 996, 1320), fill=(16, 23, 38))
    d.text((120, 945), "谁能拿到谈价资格？", font=F_H2, fill=WHITE)
    for i, label in enumerate(["买得多", "现金厚", "供应链稳"]):
        cx = 268 + i * 252
        pill(d, cx, 1030, label, F_TAG, bg=(25, 36, 55), fg=WHITE, padx=20, pady=10)
    d.text((540, 1130), "华为：量、现金不占优；供应链还卡着", font=F_BODY_B, fill=WHITE, anchor="mm")
    d.text((540, 1230), "“主要短板还是供应不足。”", font=font(MSYH_B, 38), fill=ACCENT, anchor="mm")


def scene_audience(layer, d):
    fill_header(d, "第三条，也是最容易被忽略的", "这句话，是说给谁听的？")
    card(d, (84, 590, 996, 700), fill=(17, 24, 39), outline=ACCENT, width=2)
    d.text((540, 645), "2026 全球核心供应伙伴大会", font=F_H2, fill=ACCENT, anchor="mm")
    card(d, (84, 740, 500, 1060), fill=(14, 21, 35))
    d.text((292, 790), "对外界", font=F_SECTION, fill=MUTED, anchor="ma")
    d.text((292, 870), "报个信", font=F_H2, fill=WHITE, anchor="mm")
    d.text((292, 940), "媒体 / 市场", font=F_BODY_S, fill=DIM, anchor="mm")
    card(d, (580, 740, 996, 1060), fill=(19, 27, 43), outline=ACCENT, width=2)
    d.text((788, 790), "台下坐的", font=F_SECTION, fill=ACCENT, anchor="ma")
    d.text((788, 870), "供应商", font=F_BIG, fill=ACCENT, anchor="mm")
    d.text((788, 960), "产能 / 价格，重新聊", font=F_BODY, fill=WHITE, anchor="mm")
    card(d, (84, 1100, 996, 1320), fill=(17, 24, 39))
    d.text((540, 1160), "“我要准备过冬了，", font=font(MSYH_B, 34), fill=WHITE, anchor="mm")
    d.text((540, 1225), "产能和价格，咱得重新聊聊。”", font=font(MSYH_B, 34), fill=WHITE, anchor="mm")
    d.text((540, 1370), "一句话，说给谁听，它就是啥", font=F_BODY_S, fill=MUTED, anchor="mm")


def scene_bridge(layer, d):
    fill_header(d, "那跟咱普通人有啥关系？", "第一反应：手机涨价")
    card(d, (84, 600, 512, 1240), fill=(15, 22, 36))
    phone(d, 298, 870, 180, 360, accent=True)
    pill(d, 298, 1140, "手机涨价", F_TAG)
    card(d, (548, 600, 996, 1240), fill=(19, 27, 43), outline=ACCENT, width=2)
    d.text((772, 720), "但这里头", font=F_BODY_B, fill=MUTED, anchor="ma")
    d.text((772, 860), "反常识", font=F_BIG, fill=ACCENT, anchor="mm")
    d.text((772, 1000), "？", font=font(BAHN, 180), fill=(50, 64, 88), anchor="mm")
    d.text((772, 1150), "先别急着下结论", font=F_BODY, fill=MUTED, anchor="ma")


def scene_margin(layer, d):
    fill_header(d, "成本往上走，售价上不去", "中间这个差额，谁掏？")
    card(d, (84, 600, 996, 1100), fill=(14, 21, 35))
    x0, x1, y0, y1 = 160, 930, 660, 1030
    d.line([(x0, y0), (x0, y1)], fill=LINE, width=2)
    d.line([(x0, y1), (x1, y1)], fill=LINE, width=2)
    d.polygon([(430, 930), (900, 760), (900, 930)], fill=(255, 200, 87, 38))
    d.line([(200, 1040), (900, 760)], fill=ACCENT, width=7)
    d.line([(200, 930), (900, 930)], fill=BLUE, width=6)
    d.text((850, 805), "成本", font=F_BODY_B, fill=ACCENT, anchor="ma")
    d.text((850, 930), "售价", font=F_BODY_B, fill=BLUE, anchor="ma")
    d.text((850, 895), "差额", font=F_BODY_B, fill=ACCENT, anchor="ma")
    d.text((175, 650), "金额", font=F_BODY_S, fill=DIM)
    d.text((920, 1040), "时间", font=F_BODY_S, fill=DIM, anchor="ra")
    d.text((920, 1135), "示意", font=F_MIN, fill=DIM, anchor="ra")
    pill(d, 540, 1170, "差额 = 厂商自己掏", F_TAG)
    d.text((540, 1250), "“困难”不是卖不出去", font=F_BODY_B, fill=WHITE, anchor="ma")
    d.text((540, 1300), "是卖了也不赚钱", font=F_BODY_B, fill=ACCENT, anchor="ma")


def scene_downgrade(layer, d):
    fill_header(d, "啥意思？", "同样的钱，买到的东西变少了")
    card(d, (84, 600, 996, 860), fill=(15, 22, 36))
    d.text((125, 660), "以前", font=F_BODY_S, fill=MUTED)
    d.text((125, 765), "12GB", font=F_NUM_M, fill=WHITE)
    for i in range(12):
        x = 330 + i * 50
        d.rounded_rectangle([x, 725, x + 38, 795], radius=8, fill=(44, 62, 88), outline=CARD_LINE, width=2)
    card(d, (84, 890, 996, 1180), fill=(17, 24, 39), outline=ACCENT, width=2)
    d.text((125, 950), "现在", font=F_BODY_S, fill=MUTED)
    d.text((125, 1055), "8GB", font=F_NUM_M, fill=ACCENT)
    for i in range(12):
        x = 330 + i * 50
        if i < 8:
            d.rounded_rectangle([x, 1015, x + 38, 1085], radius=8, fill=ACCENT, outline=ACCENT, width=2)
        else:
            d.rounded_rectangle([x, 1015, x + 38, 1085], radius=8, outline=DIM, width=2)
    d.text((540, 1140), "少了 4GB", font=F_BODY_B, fill=ACCENT, anchor="ma")
    d.text((540, 1240), "扛不住成本，开始往回退配置", font=F_BODY, fill=MUTED, anchor="ma")


def scene_years(layer, d):
    fill_header(d, "第二条，“暂时”这俩字", "指的是 2027、2028")
    card(d, (140, 680, 500, 1040), fill=(19, 27, 43), outline=ACCENT, width=2)
    card(d, (580, 680, 940, 1040), fill=(19, 27, 43), outline=ACCENT, width=2)
    d.text((320, 860), "2027", font=F_NUM, fill=ACCENT, anchor="mm")
    d.text((760, 860), "2028", font=F_NUM, fill=ACCENT, anchor="mm")
    d.text((540, 1190), "不是“很快就过去”", font=font(MSYH_B, 44), fill=WHITE, anchor="mm")
    check(d, 820, 1190, 30, color=RED, ok=False, width=6)
    d.text((540, 1270), "是明后年", font=F_BODY, fill=MUTED, anchor="mm")


def scene_timetable(layer, d):
    fill_header(d, "上游把两年后的货都锁了", "紧张至少到 2028")
    header_entity_logos(layer, ("logo_skhynix.png", 955, 425, 90, 54))
    card(d, (84, 600, 996, 1010), fill=(15, 22, 36))
    d.line([(180, 880), (930, 880)], fill=LINE, width=4)
    for x, year in [(220, "2026"), (500, "2027"), (780, "2028")]:
        d.ellipse([x - 8, 872, x + 8, 888], fill=ACCENT if year in ("2027", "2028") else MUTED)
        d.text((x, 920), year, font=F_NUM_M, fill=ACCENT if year in ("2027", "2028") else MUTED, anchor="ma")
    d.rounded_rectangle([505, 760, 775, 830], radius=18, fill=(42, 38, 28), outline=ACCENT, width=2)
    d.text((640, 795), "2027–2028 产能锁定", font=F_BODY_B, fill=ACCENT, anchor="mm")
    arrow(d, (505, 795), (430, 795), color=ACCENT, width=3, head=12)
    arrow(d, (795, 880), (930, 880), color=ACCENT, width=4, head=14)
    d.text((850, 835), "至少", font=F_BODY_B, fill=WHITE, anchor="ma")
    d.text((180, 650), "SK海力士已锁定的产能", font=F_BODY_S, fill=MUTED)
    card(d, (84, 1050, 520, 1300), fill=(15, 22, 36))
    check(d, 150, 1120, 26, color=ACCENT, ok=True)
    d.text((200, 1115), "有期限", font=F_H2, fill=WHITE, anchor="lm")
    d.text((120, 1210), "暂时不是安慰，是时间表", font=F_BODY_S, fill=MUTED)
    card(d, (548, 1050, 996, 1300), fill=(19, 27, 43), outline=ACCENT, width=2)
    check(d, 614, 1120, 26, color=RED, ok=False, width=5)
    d.text((664, 1115), "期限短", font=F_H2, fill=MUTED, anchor="lm")
    d.text((594, 1210), "两年，对一个企业来说，不短了", font=F_BODY_S, fill=WHITE)


def scene_condition(layer, d):
    fill_header(d, "那啥情况下我错了？", "一个可验证的判断")
    header_entity_logos(layer, ("logo_huawei.png", 955, 425, 64, 64))
    card(d, (84, 600, 996, 760), fill=(15, 22, 36))
    d.text((120, 640), "① 2027 年 DRAM 合约价", font=F_BODY, fill=MUTED)
    d.text((200, 700), "同比降 20% 以上", font=F_H2, fill=ACCENT)
    card(d, (84, 790, 996, 950), fill=(15, 22, 36))
    d.text((120, 850), "② 华为终端还是难", font=F_H2, fill=WHITE)
    pill(d, 520, 775, "且", F_TAG, bg=(25, 36, 55), fg=ACCENT, padx=16, pady=6)
    arrow(d, (540, 950), (540, 1010), color=ACCENT, width=5, head=18)
    card(d, (84, 1020, 996, 1200), fill=(22, 25, 32), outline=ACCENT, width=2)
    d.text((540, 1080), "→ 主因判断错", font=font(MSYH_B, 46), fill=ACCENT, anchor="mm")
    d.text((540, 1300), "这话我搁这儿，到时候回来对", font=F_BODY, fill=MUTED, anchor="mm")


def scene_support(layer, d):
    fill_header(d, "支持华为的说法也得说", "最硬的一条：从制裁里爬出来")
    header_entity_logos(layer, ("logo_huawei.png", 955, 425, 64, 64))
    card(d, (84, 600, 520, 1240), fill=(15, 22, 36))
    d.text((130, 650), "过去五年", font=F_H2, fill=WHITE)
    pts = [(150, 1080), (220, 1000), (285, 1040), (340, 920), (405, 940), (460, 790)]
    d.line(pts, fill=ACCENT, width=7, joint="curve")
    d.text((130, 720), "更难的都见过", font=F_BODY, fill=MUTED)
    d.text((130, 1140), "这回未必过不去", font=F_BODY_B, fill=WHITE)
    d.text((470, 1120), "示意", font=F_MIN, fill=DIM, anchor="ra")
    card(d, (548, 600, 996, 1240), fill=(19, 27, 43), outline=ACCENT, width=2)
    d.text((584, 650), "提前打招呼", font=F_H2, fill=WHITE)
    d.text((584, 730), "提前说", font=F_BODY_B, fill=WHITE)
    check(d, 850, 742, 28, color=ACCENT, ok=True)
    d.text((584, 830), "捂着等财报", font=F_BODY_B, fill=MUTED)
    check(d, 850, 842, 28, color=RED, ok=False, width=4)
    d.text((584, 930), "这叫负责任", font=F_BODY_B, fill=ACCENT)
    d.text((584, 1020), "多少公司是等财报送上来，", font=F_BODY_S, fill=MUTED, anchor="la")
    d.text((584, 1065), "才承认的。", font=F_BODY_S, fill=MUTED)
    d.text((772, 1340), "提前预警，比捂着强", font=F_BODY, fill=MUTED, anchor="ma")


def scene_halfverdict(layer, d):
    fill_header(d, "这话我认一半", "认一半，不认一半")
    header_entity_logos(layer, ("logo_huawei.png", 955, 425, 64, 64))
    card(d, (84, 600, 520, 1020), fill=(15, 22, 36))
    check(d, 180, 700, 38, color=ACCENT, ok=True, width=7)
    d.text((250, 700), "认", font=F_BIG, fill=ACCENT, anchor="lm")
    d.text((302, 830), "提前说", font=F_H2, fill=WHITE, anchor="ma")
    d.text((302, 885), "确实比捂着强", font=F_BODY, fill=WHITE, anchor="ma")
    card(d, (548, 600, 996, 1020), fill=(19, 27, 43), outline=ACCENT, width=2)
    check(d, 650, 700, 38, color=RED, ok=False, width=7)
    d.text((720, 700), "不认", font=F_BIG, fill=WHITE, anchor="lm")
    d.text((772, 830), "能扛", font=F_H2, fill=WHITE, anchor="ma")
    d.text((772, 885), "不等于好扛", font=F_BODY, fill=ACCENT, anchor="ma")
    card(d, (84, 1060, 996, 1300), fill=(18, 25, 40), outline=ACCENT, width=2)
    d.text((540, 1110), "它自己说的是", font=F_BODY_S, fill=MUTED, anchor="ma")
    d.text((540, 1180), "供应不足是主要短板", font=font(MSYH_B, 40), fill=ACCENT, anchor="mm")
    d.text((540, 1240), "比“暂时困难”重多了", font=F_BODY, fill=WHITE, anchor="mm")


def scene_consumer(layer, d):
    fill_header(d, "最后说句跟你有关的", "接下来一两年，换手机")
    card(d, (84, 600, 512, 1220), fill=(15, 22, 36))
    phone(d, 298, 850, 180, 360, accent=True)
    d.text((298, 740), "¥", font=font(BAHN, 64), fill=ACCENT, anchor="mm")
    d.text((298, 1110), "可能得多掏钱", font=F_H2, fill=WHITE, anchor="ma")
    card(d, (568, 600, 996, 1220), fill=(19, 27, 43), outline=ACCENT, width=2)
    phone(d, 782, 850, 180, 360, accent=False)
    d.text((782, 1090), "或者", font=F_BODY_B, fill=MUTED, anchor="ma")
    d.text((782, 1145), "同样的钱，配置缩一截", font=F_BODY, fill=ACCENT, anchor="ma")
    d.text((540, 1300), "而且，涨价不会一次到位", font=F_BODY, fill=MUTED, anchor="ma")


def scene_wall(layer, d):
    fill_header(d, "说白了，这不是华为一家的事", "整个行业，在替 AI 的热闹买单")
    header_entity_logos(layer, ("logo_huawei.png", 955, 425, 64, 64))
    srcs = [
        ("03_stcn.com.png", (20, 230, 1820, 450), "经济参考报", "source_jjckb.png"),
        ("04_news.qq.com.png", (230, 140, 1150, 520), "中国电子报", "source_china_electronics_news_icon.png"),
        ("07_www.163.com.png", (50, 650, 1800, 980), "财联社", "source_cls.png"),
        ("08_view.inews.qq.com.png", (180, 220, 1400, 480), "经济日报", "source_economic_daily.png"),
    ]
    news_dir = pathlib.Path(r"D:\Model\Analysis\Video\2026-12-12_华为终端预警\news")
    for i, (fn, rect, name, logo_file) in enumerate(srcs):
        col, row = i % 2, i // 2
        x0, y0 = 84 + col * 472, 580 + row * 235
        x1, y1 = x0 + 430, y0 + 205
        card(d, (x0, y0, x1, y1), fill=(18, 25, 40))
        im = Image.open(news_dir / fn).convert("RGB").crop(rect)
        max_w, max_h = x1 - x0 - 12, 150
        s = min(max_w / im.width, max_h / im.height)
        im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)
        layer.paste(im, (x0 + (x1 - x0 - im.width) // 2, y0 + 8))
        logo_label(layer, d, logo_file, x0 + 14, y1 - 36, name, logo_h=24)
    d.text((540, 1080), "多家媒体，指向同一场内存涨价", font=F_BODY_S, fill=MUTED, anchor="ma")


def scene_bill(layer, d):
    fill_header(d, "AI 很热，但热的地方不在你兜里", "账单会拐好几个弯")
    cards = [
        (84, 600, 504, 850, "AI 机房", "算力热", "server"),
        (552, 600, 972, 850, "存储原厂", "产能转向", "chip"),
        (552, 920, 972, 1170, "手机厂商", "成本上升", "phone"),
        (84, 920, 504, 1170, "你的柜台", "价格 / 配置", "receipt"),
    ]
    for x0, y0, x1, y1, name, sub, icon in cards:
        card(d, (x0, y0, x1, y1), fill=(15, 22, 36))
        cx, cy = (x0 + x1) // 2, y0 + 95
        if icon == "server":
            server(d, cx, cy, 140, 160)
        elif icon == "chip":
            chip(d, cx, cy, 150, 95, "", accent=True)
        elif icon == "phone":
            phone(d, cx, cy, 100, 170, accent=True)
        else:
            receipt(d, cx, cy, 115, 150, "")
        d.text((cx, y1 - 72), name, font=F_H2, fill=WHITE, anchor="ma")
        d.text((cx, y1 - 30), sub, font=F_BODY_S, fill=MUTED, anchor="ma")
    arrow(d, (508, 725), (548, 725), color=ACCENT, width=4, head=14)
    arrow(d, (762, 855), (762, 915), color=ACCENT, width=4, head=14)
    arrow(d, (548, 1045), (508, 1045), color=ACCENT, width=4, head=14)
    d.text((540, 1320), "热在机房 · 账单在柜台", font=F_BODY, fill=ACCENT, anchor="mm")


SCENE_SPECS = [
    (0.000, 10.930, "open1"),
    (10.930, 18.680, "open2"),
    (26.184, 39.027, "climb"),
    (75.690, 88.847, "parts"),
    (169.871, 188.710, "why"),
    (188.710, 201.490, "half"),
    (201.490, 219.230, "eco"),
    (219.230, 242.410, "power"),
    (242.410, 272.660, "audience"),
    (272.660, 281.320, "bridge"),
    (289.978, 308.731, "margin"),
    (314.775, 326.260, "downgrade"),
    (338.363, 346.643, "years"),
    (358.898, 380.170, "timetable"),
    (382.740, 399.420, "condition"),
    (399.420, 419.130, "support"),
    (419.130, 436.570, "halfverdict"),
    (436.570, 450.935, "consumer"),
    (463.760, 471.420, "wall"),
    (471.420, 484.811, "bill"),
]

SCENE_FUNCS = {
    "open1": scene_open1, "open2": scene_open2, "climb": scene_climb,
    "parts": scene_parts, "why": scene_why, "half": scene_half,
    "eco": scene_eco, "power": scene_power, "audience": scene_audience,
    "bridge": scene_bridge, "margin": scene_margin, "downgrade": scene_downgrade,
    "years": scene_years, "timetable": scene_timetable, "condition": scene_condition,
    "support": scene_support, "halfverdict": scene_halfverdict, "consumer": scene_consumer,
    "wall": scene_wall, "bill": scene_bill,
}


def build_fill_scenes():
    out = []
    for s, e, name in SCENE_SPECS:
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        SCENE_FUNCS[name](layer, d)
        out.append({"s": s, "e": e, "name": name, "layer": layer})
    return out

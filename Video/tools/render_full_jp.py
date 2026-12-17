#!/usr/bin/env python3
"""劲牌案例成片渲染（v1）：复用 render_full 的通用框架，替换成本案例的章节、数据卡、新闻卡。

用法：python render_full_jp.py [--start 0 --end 30 --out 试渲.mp4]
输入：Audio\2026-12-17_劲牌减时加薪\v11_word\{字幕_v11.srt, 配音_成品_v11.wav}
输出：Video\2026-12-17_劲牌减时加薪\劲牌减时加薪_v1.mp4
"""
import math, pathlib, sys, time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import render_full as R
from PIL import Image, ImageDraw

CASE = "2026-12-17_劲牌减时加薪"
BASE = pathlib.Path(r"D:\Model\Analysis")
OUT = BASE / "Video" / CASE

R.OUT_DIR = OUT
R.ENTITY_DIR = OUT / "entities"
R.PEOPLE_DIR = OUT / "people"
R.SRT = BASE / "Audio" / CASE / "v11_word" / "字幕_v11.srt"
R.AUDIO = BASE / "Audio" / CASE / "v11_word" / "配音_成品_v11.wav"
R.DUR = 504.766875
R.SHOW_HEADLINES = True

R.CHAPTERS = ["开场", "反常", "算账", "细则", "为什么", "刷屏", "判断", "真问题"]
R.SECTION_STARTS = [0, 31.92, 64.68, 139.26, 173.94, 245.19, 339.15, 421.05, R.DUR]

R.KEYWORDS = sorted([
    "四天半", "六千", "不裁员", "涨薪", "一亿零二百万", "一万七千", "红利", "还没有显现",
    "提前享受", "非上市公司", "民主投票", "品牌事件", "金羊网", "一百三十七亿", "不到百分之一",
    "两成", "八成", "门槛", "铁饭碗", "工时", "社保", "分配", "省下来的", "归谁",
    "样本", "答案", "AI",
], key=len, reverse=True)

R.HEADLINE_OVERRIDES = {}

DATA_RANGES = [
    (24, 28, "bill"), (30, 33, "base"), (43, 46, "ai20"), (49, 53, "classes"),
    (86, 89, "contrast"), (100, 108, "gates"), (112, 120, "judge"),
    (144, 146, "policy"), (147, 151, "system"),
]

# ---- 新闻卡 ----
NEWS_CLIPS = [
    {"file": "01_news.qq.com.png",
     "crop": (250, 280, 1160, 4800), "whole": (250, 280, 1160, 780),
     "source": "腾讯新闻 · 湖北日报", "start": 0.15, "focus_at": 5.28, "end": 16.02,
     "chips": [{"start": 0.15, "end": 16.02, "logo": "logo_jinpai.png", "text": "劲牌"}],
     "focus": (250, 1500, 1160, 2100),
     "boxes": [(280, 1730, 1120, 1905)]},
    {"file": "03_tall.png",
     "crop": (300, 150, 1750, 8000), "whole": (300, 190, 1750, 400),
     "source": "新黄河", "start": 44.55, "focus_at": 47.97, "end": 55.98,
     "chips": [{"start": 44.55, "end": 55.98, "logo": "logo_jinpai.png", "text": "劲牌"}],
     "focus": (250, 4550, 1750, 4820),
     "boxes": [(620, 4590, 1680, 4660), (420, 4660, 1220, 4735)]},
    {"file": "04_money.ycwb.com.png",
     "crop": (0, 150, 1760, 4800), "whole": (0, 190, 1750, 340),
     "source": "金羊网", "start": 93.87, "focus_at": 95.73, "end": 103.32,
     "chips": [{"start": 93.87, "end": 103.32, "logo": "logo_jinpai.png", "text": "劲牌"}],
     "focus": (0, 1270, 1760, 1470),
     "boxes": [(430, 1295, 1720, 1355), (120, 1370, 1720, 1430)]},
    {"file": "02b_tall.png",
     "crop": (0, 380, 1800, 8000), "whole": (0, 390, 1800, 620),
     "source": "21世纪经济报道", "start": 103.32, "focus_at": 107.28, "end": 116.19,
     "chips": [{"start": 103.32, "end": 116.19, "logo": "logo_jinpai.png", "text": "劲牌"}],
     "focus": (0, 4980, 1500, 5120),
     "boxes": [(0, 4985, 1460, 5075)]},
    {"file": "05_tall.png",
     "crop": (20, 150, 1750, 8000), "whole": (20, 170, 1700, 600),
     "source": "极目新闻", "start": 215.04, "focus_at": 217.41, "end": 224.25,
     "chips": [{"start": 215.04, "end": 224.25, "logo": "logo_jinpai.png", "text": "劲牌"}],
     "focus": (30, 5270, 1300, 5470),
     "boxes": [(890, 5360, 1280, 5410), (50, 5410, 1150, 5465)]},
]

R.SOURCE_LOGO_FILES = {
    "腾讯新闻": "source_tencent_news_icon.png",
    "湖北日报": "source_hubeidaily.png",
    "新黄河": "source_xinhuanghe.png",
    "21世纪经济报道": "source_21jingji.png",
    "金羊网": "source_ycwb.png",
    "极目新闻": "source_jimu.png",
}
R.NEWS_CLIPS = NEWS_CLIPS

# ---- 顶栏（劲牌） ----
def build_top_layers():
    layers = []
    try:
        top_logo = Image.open(R.ENTITY_DIR / "logo_jinpai.png").convert("RGBA")
        top_logo.thumbnail((54, 54), Image.LANCZOS)
    except Exception:
        top_logo = None
    for sec in range(len(R.CHAPTERS)):
        layer = Image.new("RGBA", (R.W, 250), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        title = "劲牌「减时不减员」"
        d.text((996, 84), title, font=R.F_TOP, fill=R.MUTED + (255,), anchor="ra")
        if top_logo is not None:
            cap_w = d.textlength(title, font=R.F_TOP)
            layer.paste(top_logo, (int(996 - cap_w - top_logo.width - 14), 74), top_logo)
        d.line([(84, 132), (996, 132)], fill=R.LINE + (255,), width=2)
        x = 84
        for i, name in enumerate(R.CHAPTERS):
            lab = f"0{i + 1} {name}"
            f = R.F_CHAP_CUR if i == sec else R.F_CHAP
            col = R.ACCENT if i == sec else R.DIM
            d.text((x, 158), lab, font=f, fill=col + (255,))
            x += d.textlength(lab, font=f) + 14
        layers.append(layer)
    return layers

R.build_top_layers = build_top_layers

# ---- 数据卡 ----
def _box(d, rect, radius=24, fill=None, outline=None, width=2):
    d.rounded_rectangle(rect, radius=radius, fill=R.CARD if fill is None else fill,
                        outline=R.CARD_LINE if outline is None else outline, width=width)

def d_bill(img, d, t, ta):
    R.header(d, "算一笔账", "一亿零二百万，怎么来的")
    rows = [("1.7 万名员工", "×  每人每年涨 6000 元"), ("=  1.02 亿元 / 年", "只算涨薪")]
    _box(d, [84, 620, 996, 900])
    p = R.ease((t - 0.15) / 1.0)
    d.text((540, 700), "1.7 万人  ×  6000 元 / 年", font=R.font(R.MSYH_B, 52),
           fill=R.WHITE, anchor="mm")
    d.text((540, 800), f"≈ {round(1.02 * p * 100) / 100:.2f} 亿元 / 年", font=R.font(R.MSYH_B, 64),
           fill=R.ACCENT, anchor="mm")
    d.text((84, 960), "还只是涨薪：退休员工也在调整范围，生产岗位还要增员。", font=R.F_NOTE,
           fill=R.MUTED)
    d.text((84, 1040), "1.02 亿为记者按人头测算，非公司公告。", font=R.F_SMALL, fill=R.DIM)

def d_base(img, d, t, ta):
    R.header(d, "2025 年的底子", "撑得住，才敢这么给")
    cards = [("销售收入", "+10.8%", 0.1), ("员工平均薪资", "+10%", 0.25), ("员工福利支出", "1.68 亿", 0.4)]
    for i, (lab, val, delay) in enumerate(cards):
        x0 = 84 + i * 304
        _box(d, [x0, 640, x0 + 280, 1080])
        p = R.ease((t - delay) / 0.8)
        d.text((x0 + 140, 720), lab, font=R.F_NOTE, fill=R.MUTED, anchor="ma")
        f = R.font(R.MSYH_B, 66)
        d.text((x0 + 140, 880), val, font=f, fill=R.ACCENT, anchor="mm")
        w = int(120 * p)
        if w > 2:
            d.line([(x0 + 140 - w, 980), (x0 + 140 + w, 980)], fill=R.ACCENT, width=4)
    d.text((84, 1130), "来源：新黄河引黄石市政府网（2026-04）", font=R.F_SMALL, fill=R.DIM)

def d_ai20(img, d, t, ta):
    R.header(d, "AI 到底省了多少？", "公开材料里，只有一个「预计」")
    p = R.ease((t - 0.15) / 1.0)
    _box(d, [84, 640, 996, 980])
    d.text((540, 730), "预计减少", font=R.F_NOTE, fill=R.MUTED, anchor="mm")
    d.text((540, 850), "20%", font=R.font(R.BAHN, 170), fill=R.ACCENT, anchor="mm")
    d.text((540, 940), "人力成本", font=R.F_LABEL, fill=R.WHITE, anchor="mm")
    d.text((84, 1040), "AI 智能排线 · 与华为合作", font=R.F_NOTE, fill=R.WHITE)
    d.text((84, 1100), "• 是预计，不是已经省下", font=R.F_NOTE, fill=R.ACCENT)
    d.text((84, 1160), "• 实际节省未披露；记者问询未获回复", font=R.F_NOTE, fill=R.MUTED)

def d_classes(img, d, t, ta):
    R.header(d, "细则", "分了几类人，不是一刀切")
    rows = [
        ("职能科室", "周五下午 + 周末连休"),
        ("生产后勤", "每月 19.75 天 × 8 小时；增员；2027-03-01 到位"),
        ("市场营销", "每周 4.5 天，可累计调休"),
        ("营销代表", "现阶段仍是大小周；条件成熟后固定"),
    ]
    y = 600
    for i, (k, v) in enumerate(rows):
        p = R.ease((t - 0.15 - i * 0.12) / 0.7)
        _box(d, [84, y, 996, y + 120], radius=18)
        d.text((112, y + 32), k, font=R.F_LABEL, fill=R.ACCENT)
        d.text((330, y + 36), v, font=R.F_NOTE, fill=R.WHITE)
        y += 140
    d.text((84, 1190), "不是所有人明天就歇半天——它给了一个方向，分了几步走。", font=R.F_NOTE, fill=R.MUTED)

def d_contrast(img, d, t, ta):
    R.header(d, "同一时间，两种说法", "AI 上热搜 vs 劲牌")
    _box(d, [84, 620, 500, 1060], fill=(18, 24, 38), outline=(60, 72, 96))
    _box(d, [580, 620, 996, 1060], fill=(24, 30, 34), outline=(70, 90, 70))
    d.text((292, 700), "AI 上热搜", font=R.F_LABEL, fill=R.MUTED, anchor="ma")
    for i, w in enumerate(["替代", "裁员", "优化"]):
        d.text((292, 800 + i * 82), w, font=R.font(R.MSYH_B, 42), fill=(150, 163, 182), anchor="mm")
    d.text((788, 700), "劲牌的动作", font=R.F_LABEL, fill=R.ACCENT, anchor="ma")
    for i, w in enumerate(["不减员", "还加薪", "还减工时"]):
        d.text((788, 800 + i * 82), w, font=R.font(R.MSYH_B, 42), fill=R.WHITE, anchor="mm")
    d.text((540, 1130), "一个反着来的，就成了新闻。", font=R.F_NOTE, fill=R.MUTED, anchor="ma")

def d_gates(img, d, t, ta):
    R.header(d, "能不能多来点？", "三道门槛")
    rows = [
        ("01", "钱", "龙头、利润厚；净利率薄的行业，这一亿多可能是白干一年"),
        ("02", "股东", "上市公司要对股价负责；劲牌不用面对这个"),
        ("03", "意愿", "不是制度要求，是老板自己定的——能定，也能改"),
    ]
    y = 620
    for i, (num, k, v) in enumerate(rows):
        _box(d, [84, y, 996, y + 170], radius=20)
        d.text((130, y + 42), num, font=R.font(R.BAHN, 64), fill=R.ACCENT)
        d.text((240, y + 30), k, font=R.font(R.MSYH_B, 46), fill=R.WHITE)
        d.text((240, y + 100), v, font=R.F_NOTE, fill=R.MUTED)
        y += 190
    d.text((84, 1200), "所以这更像一个特例，不是一条路。", font=R.F_NOTE, fill=R.MUTED)

def d_judge(img, d, t, ta):
    R.header(d, "我的判断", "两条，八成把握")
    _box(d, [84, 600, 996, 790], radius=20)
    d.text((112, 630), "① 主因", font=R.F_LABEL, fill=R.ACCENT)
    d.text((112, 700), "企业底子＋自愿＋品牌算盘；红利还没显现", font=R.F_NOTE, fill=R.WHITE)
    _box(d, [84, 820, 996, 1010], radius=20)
    d.text((112, 850), "② 接下来一年", font=R.F_LABEL, fill=R.ACCENT)
    d.text((112, 920), "不会有很多公司跟进；只会有高毛利、强品牌、无股价压力的", font=R.F_NOTE, fill=R.WHITE)
    p = R.ease((t - 0.2) / 0.9)
    cx, cy, r = 540, 1170, 64
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(40, 52, 74), width=10)
    if p > 0:
        d.arc([cx - r, cy - r, cx + r, cy + r], start=-90, end=-90 + 360 * 0.8 * p, fill=R.ACCENT, width=10)
    d.text((cx, cy), "80%", font=R.font(R.BAHN, 40), fill=R.WHITE, anchor="mm")

def d_policy(img, d, t, ta):
    R.header(d, "政策也在算账", "中央经济工作会议（12/9–10）")
    _box(d, [84, 640, 996, 980])
    d.text((540, 720), "“", font=R.font(R.MSYH_B, 80), fill=R.ACCENT, anchor="ma")
    d.text((540, 810), "加强对人工智能就业影响的", font=R.font(R.MSYH_B, 42), fill=R.WHITE, anchor="mm")
    d.text((540, 880), "监测评估和有效应对", font=R.font(R.MSYH_B, 48), fill=R.ACCENT, anchor="mm")
    d.text((84, 1040), "首次进入这一级别的会议通稿", font=R.F_NOTE, fill=R.MUTED)
    d.text((84, 1100), "来源：央广网转通稿（2026-12-13）", font=R.F_SMALL, fill=R.DIM)

def d_system(img, d, t, ta):
    R.header(d, "真正的追问", "AI 省下来的，归谁？")
    for i, w in enumerate(["工时", "社保", "分配"]):
        x0 = 84 + i * 304
        _box(d, [x0, 640, x0 + 280, 820], radius=20)
        d.text((x0 + 140, 730), w, font=R.font(R.MSYH_B, 50), fill=R.ACCENT, anchor="mm")
    d.text((84, 920), "靠的不是一家企业做好人，是这些制度。", font=R.F_LABEL, fill=R.WHITE)
    d.text((84, 1010), "劲牌给了一个好样本。", font=R.F_NOTE, fill=R.MUTED)
    d.text((84, 1060), "但样本，不是答案。", font=R.F_LABEL, fill=R.ACCENT)

R.DATA_RANGES = DATA_RANGES
R.DATA_FUNCS = {
    "bill": d_bill, "base": d_base, "ai20": d_ai20, "classes": d_classes,
    "contrast": d_contrast, "gates": d_gates, "judge": d_judge,
    "policy": d_policy, "system": d_system,
}

# 无人物直接引语；停用人物卡与填充场景
R.PERSON_CLIPS = []
R.PERSON_TAG_RANGES = []
R.person_setup = lambda: []
R.fill_scenes.build_fill_scenes = lambda: []


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--end", type=float, default=None)
    ap.add_argument("--out", default=str(OUT / "劲牌减时加薪_v1.mp4"))
    a = ap.parse_args()
    sys.argv = ["render_full.py", "--dur", str(R.DUR), "--old-dur", str(R.DUR),
                "--start", str(a.start), "--out", a.out]
    if a.end is not None:
        sys.argv += ["--end", str(a.end)]
    R.main()


if __name__ == "__main__":
    main()

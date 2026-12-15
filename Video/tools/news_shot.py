#!/usr/bin/env python3
"""从 Cases\\<case>\\01_关键原文.md 里的新闻链接，用 Edge 无头模式截图。

用法：
  python news_shot.py --case 2026-12-12_华为终端预警
  python news_shot.py --case 2026-12-04_FSD推送国内 --limit 5

输出：Video\\<case>\\news\\<NN>_<domain>.png（1080×2400 窗口，2x 像素比）
说明：截图是整页首屏；裁标题/引用的裁剪另做。
"""
import argparse, pathlib, re, subprocess, os, sys, time, tempfile, shutil
from urllib.parse import urlparse

ROOT = pathlib.Path(r"D:\Model\Analysis")
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


def find_links(case):
    p = ROOT / "Cases" / case / "01_关键原文.md"
    text = p.read_text(encoding="utf-8")
    urls = re.findall(r"https?://\S+", text)
    urls = [u.rstrip(").,;，。；") for u in urls]
    # 去重保序
    out, seen = [], set()
    for u in urls:
        if u not in seen:
            seen.add(u); out.append(u)
    return out


def shot(url, out, width=1080, height=2400, scale=2, budget=12000):
    profile = pathlib.Path(tempfile.mkdtemp(prefix="edge_news_"))
    cmd = [EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars",
           f"--user-data-dir={profile}", f"--window-size={width},{height}",
           f"--force-device-scale-factor={scale}", f"--virtual-time-budget={budget}",
           f"--screenshot={out}", url]
    try:
        r = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
        ok = r.returncode == 0 and out.exists()
    except subprocess.TimeoutExpired:
        ok = False
    shutil.rmtree(profile, ignore_errors=True)
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    urls = find_links(a.case)
    if a.limit:
        urls = urls[:a.limit]
    outdir = ROOT / "Video" / a.case / "news"
    outdir.mkdir(parents=True, exist_ok=True)
    print("links:", len(urls))
    for i, u in enumerate(urls, 1):
        dom = urlparse(u).netloc or "web"
        out = outdir / f"{i:02d}_{dom}.png"
        if out.exists():
            print("SKIP " + str(out)); continue
        ok = shot(u, out)
        print(("OK " if ok else "FAIL ") + str(out))
        time.sleep(1)


if __name__ == "__main__":
    main()

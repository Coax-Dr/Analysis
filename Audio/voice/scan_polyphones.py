#!/usr/bin/env python3
"""多音字扫描：读出高危多音字及其上下文，供人工定音。

用法：
  python scan_polyphones.py "…\情绪版口播文案.md"
  python scan_polyphones.py "…\03_口播文案.md" --body-only

只打印："行号 | 字 | 上下文"。不做判断——判断由人做。
"""
import argparse, pathlib, re

CHARS = "行长重还得着了为应供系量差数调处转传中空更相率背干省藏朝和便薄露血核单参种角觉落折塞蒙模曲圈散似提鲜要著钻卡强弹号间少好都地会切盛称乐舍"

SKIP = re.compile(r"^(#|>|---|\||```)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--body-only", action="store_true",
                    help="只扫 ## 正文 之后的内容")
    a = ap.parse_args()
    lines = pathlib.Path(a.file).read_text(encoding="utf-8").splitlines()
    in_body = False
    hits = []
    for i, line in enumerate(lines, 1):
        if line.strip().startswith("## 正文"):
            in_body = True
            continue
        if in_body and line.strip().startswith("## "):
            break
        if a.body_only and not in_body:
            continue
        if SKIP.match(line.strip()):
            continue
        for m in re.finditer("[" + CHARS + "]", line):
            c = m.group(0)
            s = max(0, m.start() - 6); e = min(len(line), m.end() + 6)
            hits.append((i, c, line[s:e]))
    print(f"命中 {len(hits)} 处：")
    for i, c, ctx in hits:
        print(f"{i:>4} | {c} | {ctx}")
    print("\n以上只是候选，需逐条定音：常见词免检，易错词入 多音字表 + pronunciation_dict。")


if __name__ == "__main__":
    main()

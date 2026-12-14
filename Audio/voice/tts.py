#!/usr/bin/env python3
r"""MiniMax 配音：一段文本 → mp3 + srt + 原始字幕。

用法：
  python tts.py --md "…\情绪版口播文案.md" --name "配音_成品" --out "…\2026-12-12_华为终端预警"
  python tts.py --text "测试一下。" --name "测试"
  python tts.py --text-file "%TEMP%\poly_test.txt" --name "试听"

环境变量：MINIMAX_API_KEY（必须）。密钥不写进任何文件。
"""
import argparse, json, os, pathlib, re, sys, urllib.request

HERE = pathlib.Path(__file__).resolve().parent
CFG = json.loads((HERE / "音色卡.json").read_text(encoding="utf-8"))
API = "https://api.minimax.io"


def get_key():
    k = os.environ.get("MINIMAX_API_KEY", "").strip()
    if not k:
        sys.exit("环境变量 MINIMAX_API_KEY 未设置")
    return k


def clean_md(text):
    """从口播文案 markdown 中取出正文（支持普通版与情绪版）"""
    m = re.search(r"## 正文(.*?)(?:\n## |\Z)", text, re.S)
    if m:
        text = m.group(1)
    else:
        m2 = re.search(r"### 一、开场(.*?)## 自检", text, re.S)
        if m2:
            text = m2.group(1)
    lines = []
    for ln in text.splitlines():
        s = ln.strip()
        if not s or s.startswith("#") or s.startswith("---"):
            continue
        lines.append(s)
    t = "\n".join(lines).replace("**", "").replace("`", "")
    return t


def fmt(ms):
    ms = int(round(ms)); h = ms // 3600000; m = (ms % 3600000) // 60000
    s = (ms % 60000) // 1000; r = ms % 1000
    return f"{h:02d}:{m:02d}:{s:02d},{r:03d}"


def split_long(s, limit=22):
    parts = re.findall(r"[^，。！？；：]+[，。！？；：]?", s) or [s]
    out, cur = [], ""
    for p in parts:
        if len(cur) + len(p) <= limit:
            cur += p
        else:
            if cur: out.append(cur)
            cur = p
    if cur: out.append(cur)
    return out


def build_srt(segments):
    entries = []
    for seg in segments:
        t0, t1 = seg["time_begin"], seg["time_end"]
        txt = re.sub(r"<#[\d.]+#>", "", seg["text"])
        txt = re.sub(r"\((breath|emm|sighs|chuckle|laughs|clear-throat|groans|pant|inhale|exhale|gasps|sniffs|snorts|burps|lip-smacking|humming|hissing|sneezes|applause)\)", "", txt)
        txt = txt.strip()
        sents = re.findall(r"[^。！？]+[。！？]?", txt) or [txt]
        total = sum(len(x) for x in sents) or 1
        cur = t0
        for s in sents:
            dur = (t1 - t0) * len(s) / total
            chunks = split_long(s); ct = sum(len(c) for c in chunks) or 1
            cstart = cur
            for c in chunks:
                cd = dur * len(c) / ct
                entries.append((cstart, cstart + cd, c.strip()))
                cstart += cd
            cur += dur
    return "\n".join(f"{i}\n{fmt(a)} --> {fmt(b)}\n{t}\n" for i, (a, b, t) in enumerate(entries, 1))


def tts(text, voice, speed, model, out_dir, name):
    key = get_key()
    body = {
        "model": model, "text": text, "stream": False,
        "voice_setting": {"voice_id": voice, "speed": speed, "vol": CFG["vol"],
                          "pitch": CFG["pitch"], "emotion": CFG.get("emotion_default", "calm")},
        "audio_setting": CFG["audio"],
        "subtitle_enable": CFG["subtitle"]["enable"],
        "subtitle_type": CFG["subtitle"]["type"],
        "text_normalization_mode": CFG.get("text_normalization_mode", "quality"),
        "pronunciation_dict": CFG.get("pronunciation_dict"),
    }
    req = urllib.request.Request(API + "/v1/t2a_v2",
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"), method="POST",
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        j = json.loads(r.read().decode())
    if j.get("base_resp", {}).get("status_code") != 0:
        raise RuntimeError(j.get("base_resp"))

    out = pathlib.Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    (out / f"{name}.mp3").write_bytes(bytes.fromhex(j["data"]["audio"]))
    ex = j.get("extra_info", {})
    dur = ex.get("audio_length", 0)
    print(f"字数: {len(text)}  音频: {out / (name + '.mp3')}  {dur}ms  计费字符: {ex.get('usage_characters')}")
    sub_url = j["data"].get("subtitle_file")
    if sub_url:
        with urllib.request.urlopen(sub_url, timeout=120) as r:
            raw = r.read().decode()
        (out / f"{name}.subtitle.json").write_text(raw, encoding="utf-8")
        segs = json.loads(raw)
        (out / f"{name}.srt").write_text(build_srt(segs), encoding="utf-8")
        print(f"字幕: {out / (name + '.srt')}  {len(segs)} 段")


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--md")
    g.add_argument("--text")
    g.add_argument("--text-file")
    ap.add_argument("--name", default="配音_成品")
    ap.add_argument("--out", default=str(HERE.parent / "output"))
    ap.add_argument("--voice", default=CFG["voice_id"])
    ap.add_argument("--speed", type=float, default=CFG["speed"])
    ap.add_argument("--model", default=CFG["model"])
    a = ap.parse_args()
    if a.md:
        text = clean_md(pathlib.Path(a.md).read_text(encoding="utf-8"))
    elif a.text_file:
        text = pathlib.Path(a.text_file).read_text(encoding="utf-8")
    else:
        text = a.text
    tts(text, a.voice, a.speed, a.model, a.out, a.name)


if __name__ == "__main__":
    main()

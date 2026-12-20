#!/usr/bin/env python3
r"""单音色、单情绪、单次请求的整篇配音。

与 tts_sections.py 的区别：
- 不再按节分别请求，避免同一 voice_id 在多次调用间发生克隆音色漂移；
- 只保留一个情绪值，不按章节切换 emotion；
- 开启 subtitle_type=word，返回逐字时间戳，供后续按既有 SRT 时间轴对齐。

用法：
  python tts_one_voice.py --md "…\情绪版口播文案.md" --out "…\v2_consistent" --name "新配音_原始"

环境变量：MINIMAX_API_KEY
"""
import argparse
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
CFG = json.loads((HERE / "音色卡.json").read_text(encoding="utf-8"))
API = "https://api.minimax.io"


def get_key():
    key = os.environ.get("MINIMAX_API_KEY", "").strip()
    if not key:
        sys.exit("环境变量 MINIMAX_API_KEY 未设置")
    return key


def extract_body(md_text):
    """取正文，去掉节标题、快慢标记、换气/语气标签。"""
    if "## 正文" in md_text:
        body = md_text.split("## 正文", 1)[1]
    else:
        body = md_text
    sections, cur = [], []
    for line in body.splitlines():
        s = line.strip()
        if s.startswith("### "):
            if cur:
                sections.append("\n".join(cur))
                cur = []
            continue
        if not s or s.startswith("#") or s.startswith("---"):
            continue
        s = s.replace("**", "").replace("`", "")
        s = re.sub(r"〔/?(?:快|慢)〕", "", s)
        s = re.sub(
            r"\((?:breath|emm|sighs|chuckle|laughs|clear-throat|groans|pant|inhale|exhale|"
            r"gasps|sniffs|snorts|burps|lip-smacking|humming|hissing|sneezes|applause)\)",
            "", s)
        s = s.strip()
        if s:
            cur.append(s)
    if cur:
        sections.append("\n".join(cur))
    return "\n\n".join(sections)


def call_tts(text, emotion, speed):
    key = get_key()
    body = {
        "model": CFG["model"],
        "text": text,
        "stream": False,
        "voice_setting": {
            "voice_id": CFG["voice_id"],
            "speed": round(speed, 3),
            "vol": CFG["vol"],
            "pitch": CFG["pitch"],
            "emotion": emotion,
        },
        "audio_setting": CFG["audio"],
        "subtitle_enable": True,
        "subtitle_type": "word",
        "text_normalization_mode": CFG.get("text_normalization_mode", "quality"),
        "pronunciation_dict": CFG.get("pronunciation_dict"),
    }
    req = urllib.request.Request(
        API + "/v1/t2a_v2",
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        method="POST",
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=1800) as r:
            j = json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}: {e.read().decode(errors='replace')[:1000]}")
    if j.get("base_resp", {}).get("status_code") != 0:
        raise RuntimeError(j.get("base_resp"))
    return j


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--md", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--name", default="新配音_原始")
    ap.add_argument("--emotion", default="calm")
    ap.add_argument("--speed", type=float, default=CFG["speed"])
    a = ap.parse_args()

    text = extract_body(pathlib.Path(a.md).read_text(encoding="utf-8"))
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    print(f"文本字符数: {len(text)}；情绪: {a.emotion}；语速: {a.speed}", flush=True)
    j = call_tts(text, a.emotion, a.speed)
    data = j["data"]
    (out / f"{a.name}.mp3").write_bytes(bytes.fromhex(data["audio"]))
    extra = j.get("extra_info", {})
    meta = {
        "voice_id": CFG["voice_id"],
        "emotion": a.emotion,
        "speed": a.speed,
        "model": CFG["model"],
        "text_chars": len(text),
        "extra_info": extra,
    }
    (out / f"{a.name}_meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    sub_url = data.get("subtitle_file")
    if sub_url:
        with urllib.request.urlopen(sub_url, timeout=180) as r:
            raw = r.read().decode()
        (out / f"{a.name}_词级.json").write_text(raw, encoding="utf-8")
        segs = json.loads(raw)
        n_words = sum(len(s.get("timestamped_words", [])) for s in segs)
        print(f"完成：{out / (a.name + '.mp3')}；音频 {extra.get('audio_length')}ms；"
              f"字幕段 {len(segs)}；词 {n_words}", flush=True)
    else:
        print("完成，但接口未返回 subtitle_file", flush=True)


if __name__ == "__main__":
    main()

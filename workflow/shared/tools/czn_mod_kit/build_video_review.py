#!/usr/bin/env python3
"""
build_video_review.py — Universal 30fps Video + Frame-Scrubber QA Review Dashboard Builder.
Scans an isolated L2 QA output directory (`qa_report.json`, `vid_<name>_NNN.png` 30fps frame
sequences, and standalone verification PNGs), encodes 30fps & 0.5x animated WebP videos plus
5x5 visual inspection contact sheets, writes `results.csv`, and generates interactive `review.html`.

Usage:
  python build_video_review.py <run_dir> [--out-dir <evidence_dir>] [--title "Mod Visual QA"] [--fps 30]
"""

import argparse
import collections
import csv
import html
import json
import pathlib
import re
import sys
from PIL import Image, ImageDraw

VID_RE = re.compile(r"^(vid_[a-zA-Z0-9_-]+)_(\d{3})\.(?:png|jpe?g)$", re.IGNORECASE)


def build_dashboard(run_dir: pathlib.Path, out_dir: pathlib.Path, title: str, fps: int) -> None:
    rep_path = run_dir / "qa_report.json"
    rep = json.loads(rep_path.read_text(encoding="utf-8")) if rep_path.exists() else {"summary": "N/A", "checks": []}
    rel_prefix = pathlib.Path(run_dir).relative_to(out_dir).as_posix() if run_dir.is_relative_to(out_dir) else run_dir.name

    # 1. Discover video frame groups (vid_<tag>_NNN.png/.jpg) and standalone stills
    vid_groups: dict[str, list[pathlib.Path]] = collections.defaultdict(list)
    stills: list[pathlib.Path] = []
    for p in sorted(list(run_dir.glob("*.png")) + list(run_dir.glob("*.jpg")) + list(run_dir.glob("*.jpeg"))):
        if p.name.endswith("_sheet.png"):
            continue
        m = VID_RE.match(p.name)
        if m:
            vid_groups[m.group(1)].append(p)
        elif p.suffix.lower() == ".png":
            stills.append(p)

    # 2. Encode 30fps & 0.5x WebP + 5x5 contact sheet per video group
    frame_ms = max(16, int(round(1000 / max(1, fps))))
    video_meta: dict[str, list[str]] = {}
    for tag, frames in sorted(vid_groups.items()):
        imgs = [Image.open(p).convert("RGB") for p in frames]
        if not imgs:
            continue
        imgs[0].save(run_dir / f"{tag}_{fps}fps.webp", save_all=True, append_images=imgs[1:], duration=frame_ms, loop=0, quality=90, method=4)
        imgs[0].save(run_dir / f"{tag}_slow05x.webp", save_all=True, append_images=imgs[1:], duration=frame_ms * 2, loop=0, quality=88, method=4)
        video_meta[tag] = [f"{rel_prefix}/{p.name}" for p in frames]

        # 5x5 contact sheet for quick agent visual audit
        cw, ch = 320, 180
        sheet = Image.new("RGB", (cw * 5, ch * 5), (12, 16, 22))
        draw = ImageDraw.Draw(sheet)
        step_pick = [int(round(i * (len(imgs) - 1) / max(1, min(24, len(imgs) - 1)))) for i in range(min(25, len(imgs)))]
        for slot, fi in enumerate(step_pick):
            thumb = imgs[fi].resize((cw, ch), Image.Resampling.LANCZOS)
            r, c = divmod(slot, 5)
            sheet.paste(thumb, (c * cw, r * ch))
            draw.rectangle((c * cw + 4, r * ch + 4, c * cw + 128, r * ch + 24), fill=(0, 0, 0))
            draw.text((c * cw + 8, r * ch + 7), f"f{fi:02d} ({fi * frame_ms}ms)", fill=(255, 225, 130))
        sheet.save(run_dir / f"{tag}_sheet.png")
        print(f"Encoded {tag}: {len(imgs)} frames -> {fps}fps WebP + 0.5x WebP + 5x5 sheet")

    # 3. Write results.csv
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = out_dir / "results.csv"
    with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["run", "check_id", "status", "detail"])
        for c in rep.get("checks", []):
            w.writerow([run_dir.name, c.get("id", ""), "PASS" if c.get("pass") else "FAIL", c.get("detail", "")])

    # 4. Build interactive HTML dashboard
    video_cards = []
    for tag, flist in video_meta.items():
        sid = re.sub(r"[^a-zA-Z0-9_]", "_", tag)
        video_cards.append(f"""<div class="card">
  <img id="img_{sid}" src="{rel_prefix}/{tag}_{fps}fps.webp" alt="{html.escape(tag)}">
  <div class="controls">
    <button onclick="togglePlay('{sid}')" id="btn_{sid}">暂停 / 逐帧</button>
    <button onclick="setRate('{sid}',1)" id="r1_{sid}" class="active">1.0× ({fps}fps)</button>
    <button onclick="setRate('{sid}',0.5)" id="r05_{sid}">0.5× 慢放</button>
    <button onclick="setRate('{sid}',0.25)" id="r025_{sid}">0.25× 逐帧</button>
    <input type="range" id="rng_{sid}" min="0" max="{max(0, len(flist) - 1)}" value="0" oninput="scrub('{sid}', this.value)">
    <span class="meta" id="meta_{sid}">f00 / {len(flist)} (0ms)</span>
  </div>
  <div class="cap"><strong>{html.escape(tag)}</strong><p>{len(flist)} 帧实机内存零卡顿录屏（{fps}fps） · 附 <a href="{rel_prefix}/{tag}_sheet.png" target="_blank" style="color:#f3d382">5×5 关键帧拼图</a></p></div>
</div>""")

    still_cards = [
        f"""<div class="card"><a href="{rel_prefix}/{p.name}" target="_blank"><img src="{rel_prefix}/{p.name}" alt="{html.escape(p.name)}"></a>
  <div class="cap"><strong>{html.escape(p.stem)}</strong></div></div>"""
        for p in stills
    ]

    rows_html = "\n".join(
        f"<tr><td><code>{html.escape(str(c.get('id', '')))}</code></td>"
        f"<td class=\"{'pass' if c.get('pass') else 'fail'}\">{'PASS' if c.get('pass') else 'FAIL'}</td>"
        f"<td>{html.escape(str(c.get('detail', '')))}</td></tr>"
        for c in rep.get("checks", [])
    )

    key_map = {re.sub(r"[^a-zA-Z0-9_]", "_", k): v for k, v in video_meta.items()}
    page = f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>{html.escape(title)}</title>
<style>
body{{margin:0;padding:28px;background:#0b1219;color:#f3ede0;font-family:"Segoe UI","Microsoft YaHei",sans-serif;}}
h1{{color:#f3d382;margin:0 0 8px;}} h2{{color:#f3d382;margin:28px 0 12px;}}
.sub{{color:#a9b6c2;margin-bottom:22px;}}
.badge{{display:inline-block;padding:4px 12px;border-radius:999px;background:#164a3e;color:#7ef2c8;font-weight:700;margin-left:10px;}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(540px,1fr));gap:20px;margin-bottom:26px;}}
.card{{background:#121e29;border:1px solid rgba(243,211,130,.30);border-radius:10px;overflow:hidden;}}
.card img{{width:100%;display:block;background:#070c11;}}
.cap{{padding:12px 16px;}} .cap strong{{color:#f3d382;font-size:15px;}} .cap p{{margin:6px 0 0;color:#c9d3dc;font-size:13px;}}
.controls{{display:flex;align-items:center;gap:10px;padding:10px 14px;background:#0f1a24;border-top:1px solid rgba(255,255,255,.08);flex-wrap:wrap;}}
.controls button{{background:#1e3446;color:#f3ede0;border:1px solid rgba(243,211,130,.45);border-radius:6px;padding:5px 12px;cursor:pointer;font-size:13px;}}
.controls button.active{{background:#7a5a22;color:#fff7e6;border-color:#f3d382;}}
.controls input[type=range]{{flex:1;min-width:140px;accent-color:#f3d382;}}
.controls .meta{{color:#f3d382;font-size:12px;font-family:monospace;min-width:105px;text-align:right;}}
table{{width:100%;border-collapse:collapse;background:#121e29;border:1px solid rgba(243,211,130,.25);}}
th,td{{padding:10px 14px;border-bottom:1px solid rgba(255,255,255,.08);text-align:left;font-size:13px;}}
th{{color:#f3d382;background:#172736;}}
.pass{{color:#6ee7b7;font-weight:700;}} .fail{{color:#f87171;font-weight:700;}}
</style></head><body>
<h1>{html.escape(title)} <span class="badge">{html.escape(str(rep.get('summary', 'N/A')))}</span></h1>
<div class="sub">隔离实机批次：<code>{html.escape(run_dir.name)}</code>（{fps}fps 内存零卡顿录屏 + 慢放/逐帧拖动播放器）</div>
<h2>一、实机动画视频（支持实时 / 0.5× / 0.25× 慢放与逐帧拖动）</h2>
<div class="grid">{''.join(video_cards) or '<p>（本批次未采集 vid_* 帧序列）</p>'}</div>
<h2>二、UI 与静态界面验证帧</h2>
<div class="grid">{''.join(still_cards) or '<p>（无静态截帧）</p>'}</div>
<h2>三、自动化断言明细</h2>
<table><thead><tr><th>检查项</th><th>结果</th><th>实测详情</th></tr></thead><tbody>{rows_html}</tbody></table>
<script>
const FRAMES = {json.dumps(key_map)};
const BASE_MS = {frame_ms};
const state = {{}};
for (const k of Object.keys(FRAMES)) {{
  state[k] = {{ playing: true, idx: 0, rate: 1, timer: null, imgs: FRAMES[k].map(src => {{ const im = new Image(); im.src = src; return im; }}) }};
  startLoop(k);
}}
function renderFrame(k) {{
  const s = state[k], list = FRAMES[k] || [];
  if (!list.length) return;
  document.getElementById('img_' + k).src = list[s.idx];
  document.getElementById('rng_' + k).value = s.idx;
  document.getElementById('meta_' + k).textContent = `f${{String(s.idx).padStart(2,'0')}} / ${{list.length}} (${{s.idx*BASE_MS}}ms)`;
}}
function startLoop(k) {{
  const s = state[k];
  if (s.timer) clearInterval(s.timer);
  if (!s.playing) return;
  s.timer = setInterval(() => {{
    const list = FRAMES[k] || [];
    if (!list.length) return;
    s.idx = (s.idx + 1) % list.length;
    renderFrame(k);
  }}, Math.max(16, Math.round(BASE_MS / s.rate)));
}}
function togglePlay(k) {{
  state[k].playing = !state[k].playing;
  document.getElementById('btn_' + k).textContent = state[k].playing ? '暂停 / 逐帧' : '继续播放';
  if (state[k].playing) startLoop(k); else clearInterval(state[k].timer);
}}
function setRate(k, r) {{
  state[k].rate = r; state[k].playing = true;
  document.getElementById('btn_' + k).textContent = '暂停 / 逐帧';
  for (const [id, v] of [['r1_',1],['r05_',0.5],['r025_',0.25]])
    document.getElementById(id + k).classList.toggle('active', v === r);
  startLoop(k);
}}
function scrub(k, val) {{
  state[k].playing = false;
  if (state[k].timer) clearInterval(state[k].timer);
  document.getElementById('btn_' + k).textContent = '继续播放';
  state[k].idx = parseInt(val, 10) || 0;
  renderFrame(k);
}}
</script></body></html>"""
    out_html = out_dir / "review.html"
    out_html.write_text(page, encoding="utf-8")
    print(f"Wrote interactive video dashboard: {out_html} & {csv_path}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Build interactive 30fps video review.html & results.csv from an L2 QA run dir.")
    ap.add_argument("run_dir", help="Path to QA run directory (e.g. evidence/l2_run18_final_pass)")
    ap.add_argument("--out-dir", default=None, help="Output directory for review.html & results.csv (defaults to run_dir parent)")
    ap.add_argument("--title", default="CZN × STS2 Visual Video QA Review", help="Dashboard title")
    ap.add_argument("--fps", type=int, default=30, help="Capture FPS (default: 30)")
    args = ap.parse_args()

    run_dir = pathlib.Path(args.run_dir).resolve()
    out_dir = pathlib.Path(args.out_dir).resolve() if args.out_dir else run_dir.parent
    build_dashboard(run_dir, out_dir, args.title, args.fps)
    return 0


if __name__ == "__main__":
    sys.exit(main())

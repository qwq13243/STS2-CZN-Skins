"""Run the five public helpers on synthetic data in a temporary directory."""
import json
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
from PIL import Image, ImageDraw

tools = Path(__file__).resolve().parent / "shared/tools"
kit = tools / "czn_mod_kit"


def run(script, *args, expected=0):
    result = subprocess.run([sys.executable, "-B", str(script), *map(str, args)],
                            capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode != expected or result.stderr:
        raise RuntimeError(f"{script.name} {result.stdout} {result.stderr}")


def mesh(path, fps, delta):
    data = struct.pack("<4sHHfH16x", b"CZNM", 1, fps, 2 / fps, 2)
    for x in (0, delta):
        data += struct.pack("<HBIIff24x", 1, 0, 1, 0, x, 0)
    path.write_bytes(data)


with TemporaryDirectory() as folder:
    root = Path(folder)
    picture = Image.new("RGBA", (360, 540))
    ImageDraw.Draw(picture).ellipse((60, 40, 300, 495), fill="#c699ff")
    portrait = root / "portrait.png"
    picture.save(portrait)
    ui = root / "images"
    run(kit / "build_ui_trio.py", portrait, ui)
    run(tools / "build_chibi_icons.py", portrait, ui)
    for name, size in [("char_select_card", (300, 450)), ("face_icon", (124, 124)),
                       ("run_history_icon", (96, 96))]:
        with Image.open(ui / (name + ".png")) as img:
            assert img.size == size
    texture = root / "icon.ctex"
    run(kit / "make_godot_ctex.py", "encode", ui / "face_icon.png", texture)
    assert texture.read_bytes()[:4] == b"GST2"
    src, dst = root / "source.json", root / "smooth.json"
    anim = {"bones": {"root": {"rotate": [{"curve": "stepped"}]}}}
    src.write_text(json.dumps({"animations": {"b_idle": anim}}), encoding="utf-8")
    script = kit / "destep_backview_json.py"
    run(script, "destep", src, dst)
    assert "stepped" not in dst.read_text(encoding="utf-8")
    clip = root / "clip.bin"
    for fps, delta, code in [(30, 1, 0), (24, 1, 1), (30, 0, 1)]:
        mesh(clip, fps, delta)
        run(script, "verify", clip, "--strict", expected=code)
    batch = root / "run01"
    batch.mkdir()
    for i in range(3):
        Image.new("RGB", (160, 90), (90 * i, 12, 31)).save(batch / f"vid_demo_{i:03}.png")
    run(kit / "build_video_review.py", batch)
    assert "vid_demo_000.png" in (root / "review.html").read_text(encoding="utf-8")
    assert (root / "results.csv").is_file()
print("PASS: five tools, synthetic inputs only")

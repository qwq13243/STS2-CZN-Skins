#!/usr/bin/env python3
"""
build_ui_trio.py — Generate the 3 standardized STS2 UI portrait assets from a CZN
half-body portrait (`portrait_character_crop_half_<id>.png`):
  1. char_select_card.png  (300x450 upright full-bleed vertical card, subtle theme dark gradient)
  2. run_history_icon.png  (96x96 4x-supersampled AA circular medallion, offset (45,45) for Ascension flame)
  3. face_icon.png         (124x124 crisp square face icon for TopBar & shared native "皮肤" settings tab)

Usage:
  python build_ui_trio.py <portrait_half.png> <out_dir> [--rim #F0D28C] [--bg-top #222434] [--bg-bot #121624] [--skip-face]
"""

import argparse
import pathlib
import sys
from PIL import Image, ImageDraw, ImageFilter


def parse_hex_rgb(text: str) -> tuple[int, int, int]:
    s = text.strip().lstrip("#")
    if len(s) != 6:
        raise ValueError(f"Expected 6-digit hex color, got: {text!r}")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def build_select_card(src: Image.Image, out_path: pathlib.Path, bg_top: tuple[int, int, int], bg_bot: tuple[int, int, int], headroom: int) -> None:
    W, H = 300, 450
    bg = Image.new("RGBA", (W, H), (*bg_bot, 255))
    px = bg.load()
    for y in range(H):
        t = y / (H - 1)
        r = int(bg_top[0] * (1 - t) + bg_bot[0] * t)
        g = int(bg_top[1] * (1 - t) + bg_bot[1] * t)
        b = int(bg_top[2] * (1 - t) + bg_bot[2] * t)
        for x in range(W):
            px[x, y] = (r, g, b, 255)

    bbox = src.getbbox() or (0, 0, src.width, src.height)
    top = max(0, bbox[1] - headroom)
    cropped = src.crop((0, top, src.width, src.height))
    scale = max(W / cropped.width, H / cropped.height)
    nw, nh = int(round(cropped.width * scale)), int(round(cropped.height * scale))
    resized = cropped.resize((nw, nh), Image.Resampling.LANCZOS)
    ox = (W - nw) // 2
    bg.alpha_composite(resized, (ox, 0))
    bg.save(out_path)
    print(f"Saved char_select_card: {out_path} ({W}x{H})")


def compute_face_crop(src: Image.Image, ratio: float = 0.90) -> tuple[int, int, int, int]:
    bbox = src.getbbox() or (0, 0, src.width, src.height)
    side = min(src.width, int(round(src.width * ratio)))
    x0 = max(0, (src.width - side) // 2)
    y0 = max(0, bbox[1] - 4)
    return (x0, y0, min(src.width, x0 + side), min(src.height, y0 + side))


def build_run_history_medallion(src: Image.Image, out_path: pathlib.Path, rim_rgb: tuple[int, int, int], bg_rgb: tuple[int, int, int], crop_box: tuple[int, int, int, int]) -> None:
    face = src.crop(crop_box).convert("RGBA")
    S = 384  # 4x supersampling of 96x96
    D = 336  # 84px inner circle at 96x96
    cx, cy = 180, 180  # (45, 45) -> bottom-right Ascension flame sits cleanly on rim
    canvas = Image.new("RGBA", (S, S), (0, 0, 0, 0))

    sh = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse((cx - D // 2 - 6, cy - D // 2 + 4, cx + D // 2 + 6, cy + D // 2 + 16), fill=(0, 0, 0, 155))
    sh = sh.filter(ImageFilter.GaussianBlur(radius=9))
    canvas.alpha_composite(sh)

    disc = Image.new("RGBA", (D, D), (*bg_rgb, 255))
    disc.alpha_composite(face.resize((D, D), Image.Resampling.LANCZOS))
    mask = Image.new("L", (D, D), 0)
    ImageDraw.Draw(mask).ellipse((4, 4, D - 5, D - 5), fill=255)
    disc_masked = Image.new("RGBA", (D, D), (0, 0, 0, 0))
    disc_masked.paste(disc, (0, 0), mask)
    canvas.alpha_composite(disc_masked, (cx - D // 2, cy - D // 2))

    rim = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(rim).ellipse((cx - D // 2 + 2, cy - D // 2 + 2, cx + D // 2 - 3, cy + D // 2 - 3), outline=(*rim_rgb, 248), width=12)
    canvas.alpha_composite(rim)

    canvas.resize((96, 96), Image.Resampling.LANCZOS).save(out_path)
    print(f"Saved run_history_icon: {out_path} (96x96 4x-AA medallion)")


def build_face_icon(src: Image.Image, out_path: pathlib.Path, bg_rgb: tuple[int, int, int], crop_box: tuple[int, int, int, int]) -> None:
    face = src.crop(crop_box).convert("RGBA")
    out = Image.new("RGBA", (124, 124), (*bg_rgb, 255))
    out.alpha_composite(face.resize((124, 124), Image.Resampling.LANCZOS))
    out.save(out_path)
    print(f"Saved face_icon:        {out_path} (124x124)")


def main() -> int:
    ap = argparse.ArgumentParser(description="Build standardized STS2 character UI portrait trio from CZN half-body art.")
    ap.add_argument("portrait", help="Path to portrait_character_crop_half_<id>.png")
    ap.add_argument("out_dir", help="Output directory (e.g. work/pck_src/<Mod>/images)")
    ap.add_argument("--rim", default="#F0D28C", help="Medallion metallic rim hex color (default: #F0D28C warm gold)")
    ap.add_argument("--bg-top", default="#222434", help="Card top gradient hex color")
    ap.add_argument("--bg-bot", default="#121624", help="Card bottom gradient hex color")
    ap.add_argument("--headroom", type=int, default=10, help="Top transparent headroom px above hair bbox")
    ap.add_argument("--face-ratio", type=float, default=0.90, help="Square face crop ratio of source width")
    ap.add_argument("--skip-face", action="store_true", help="Skip generating face_icon.png if an official 124x124 already exists")
    args = ap.parse_args()

    src = Image.open(args.portrait).convert("RGBA")
    out_dir = pathlib.Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    bg_top = parse_hex_rgb(args.bg_top)
    bg_bot = parse_hex_rgb(args.bg_bot)
    rim_rgb = parse_hex_rgb(args.rim)
    crop_box = compute_face_crop(src, args.face_ratio)

    build_select_card(src, out_dir / "char_select_card.png", bg_top, bg_bot, args.headroom)
    build_run_history_medallion(src, out_dir / "run_history_icon.png", rim_rgb, bg_top, crop_box)
    if not args.skip_face:
        build_face_icon(src, out_dir / "face_icon.png", bg_top, crop_box)
    return 0


if __name__ == "__main__":
    sys.exit(main())

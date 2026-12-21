#!/usr/bin/env python3
"""
make_godot_ctex.py — Encode any RGBA PNG into a native Godot 4.5 GST2 lossless WebP `.ctex`
(56-byte GST2 header + lossless WebP payload) and optionally patch/strip entries in a Godot PCK v3
with full 100% MD5 round-trip verification.

Usage:
  python make_godot_ctex.py encode <input.png> <output.ctex>
  python make_godot_ctex.py patch-pck <target.pck> [--put res_path=local_file ...] [--drop substring ...]
"""

import argparse
import hashlib
import io
import os
import pathlib
import struct
import sys
from PIL import Image


def encode_gst2_ctex_bytes(png_path: pathlib.Path) -> bytes:
    im = Image.open(png_path).convert("RGBA")
    w, h = im.size
    buf = io.BytesIO()
    im.save(buf, format="WEBP", lossless=True)
    webp = buf.getvalue()
    if webp[:4] != b"RIFF":
        raise RuntimeError("Pillow failed to produce RIFF WEBP payload")

    # Godot 4.5 GST2 (version=1, flags=0x0D000000, data_format=2 WEBP, image_format=5 RGBA8)
    hdr = struct.pack(
        "<4sIIIIIIIIIIIII",
        b"GST2",
        1,                              # version
        w,                              # width
        h,                              # height
        0x0D000000,                     # flags (default 2D UI texture)
        0xFFFFFFFF,                     # mipmap_limit
        0, 0, 0,                        # reserved
        2,                              # DATA_FORMAT_WEBP
        (w & 0xFFFF) | ((h & 0xFFFF) << 16),
        0,                              # mipmap_count = 0 (1 level)
        5,                              # Image::FORMAT_RGBA8
        len(webp),
    )
    assert len(hdr) == 56
    return hdr + webp


def cmd_encode(args: argparse.Namespace) -> int:
    src = pathlib.Path(args.input)
    dst = pathlib.Path(args.output)
    blob = encode_gst2_ctex_bytes(src)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(blob)
    print(f"Encoded native Godot 4.5 GST2 .ctex: {dst} ({len(blob):,} bytes)")
    return 0


def align16(x: int) -> int:
    return (x + 15) & ~15


def cmd_patch_pck(args: argparse.Namespace) -> int:
    pck_path = pathlib.Path(args.pck)
    tmp_pck = pck_path.with_suffix(".pck.tmp")

    puts: dict[str, bytes] = {}
    for spec in args.put or []:
        if "=" not in spec:
            raise ValueError(f"--put expects res_path=local_file, got: {spec!r}")
        k, v = spec.split("=", 1)
        k = k.lstrip("/").replace("\\", "/")
        if k.startswith("res://"):
            k = k[6:]
        puts[k] = pathlib.Path(v).read_bytes()

    drops = [d.lower() for d in (args.drop or [])]

    with pck_path.open("rb") as f:
        if f.read(4) != b"GDPC":
            raise RuntimeError(f"Not a Godot PCK: {pck_path}")
        ver, maj, min_, pat, flags = struct.unpack("<IIIII", f.read(20))
        if ver < 3:
            raise RuntimeError(f"Expected Godot PCK v3, got v{ver}")
        fbase, dir_off = struct.unpack("<QQ", f.read(16))
        reserved = f.read(64)
        f.seek(dir_off)
        cnt = struct.unpack("<I", f.read(4))[0]
        entries = []
        dropped = []
        for _ in range(cnt):
            plen = struct.unpack("<I", f.read(4))[0]
            path_str = f.read(plen).rstrip(b"\x00").decode("utf-8")
            off, sz = struct.unpack("<QQ", f.read(16))
            f.read(16)  # md5
            eflags = struct.unpack("<I", f.read(4))[0]
            if path_str in puts or any(sub in path_str.lower() for sub in drops):
                dropped.append(path_str)
                continue
            pos = f.tell()
            f.seek(fbase + off)
            payload = f.read(sz)
            f.seek(pos)
            entries.append((path_str, payload, eflags))

    for k, v in puts.items():
        entries.append((k, v, 0))

    file_base = align16(4 + 20 + 8 + 8 + 64)
    dir_recs = []
    cur = 0
    with tmp_pck.open("wb") as out:
        out.write(b"\x00" * file_base)
        for path_str, payload, eflags in entries:
            cur = align16(cur)
            pad = cur - (out.tell() - file_base)
            if pad > 0:
                out.write(b"\x00" * pad)
            out.write(payload)
            dir_recs.append((path_str, cur, len(payload), hashlib.md5(payload).digest(), eflags))
            cur += len(payload)
        dir_start = align16(out.tell())
        if dir_start > out.tell():
            out.write(b"\x00" * (dir_start - out.tell()))
        out.write(struct.pack("<I", len(dir_recs)))
        for path_str, off, sz, md5, eflags in dir_recs:
            pb = path_str.encode("utf-8")
            plen = (len(pb) + 3) & ~3
            out.write(struct.pack("<I", plen))
            out.write(pb + b"\x00" * (plen - len(pb)))
            out.write(struct.pack("<QQ", off, sz))
            out.write(md5)
            out.write(struct.pack("<I", eflags))
        out.seek(0)
        out.write(b"GDPC")
        out.write(struct.pack("<IIIII", 3, maj, min_, pat, flags))
        out.write(struct.pack("<QQ", file_base, dir_start))
        out.write(reserved)

    # Round-trip MD5 verification of every entry
    with tmp_pck.open("rb") as vf:
        assert vf.read(4) == b"GDPC"
        vf.read(20)
        v_base, v_dir = struct.unpack("<QQ", vf.read(16))
        vf.seek(v_dir)
        v_cnt = struct.unpack("<I", vf.read(4))[0]
        assert v_cnt == len(dir_recs)
        for _ in range(v_cnt):
            plen = struct.unpack("<I", vf.read(4))[0]
            p = vf.read(plen).rstrip(b"\x00").decode("utf-8")
            off, sz = struct.unpack("<QQ", vf.read(16))
            md5 = vf.read(16)
            vf.read(4)
            pos = vf.tell()
            vf.seek(v_base + off)
            assert hashlib.md5(vf.read(sz)).digest() == md5, f"MD5 mismatch on {p}"
            vf.seek(pos)

    os.replace(tmp_pck, pck_path)
    print(f"Patched {pck_path.name} (dropped={len(dropped)}, put={len(puts)}): MD5 verified {v_cnt}/{v_cnt} PASS ({pck_path.stat().st_size:,} bytes)")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Encode Godot 4.5 GST2 .ctex & MD5-verified PCK v3 patcher.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_enc = sub.add_parser("encode", help="Encode RGBA PNG to Godot 4.5 GST2 lossless WebP .ctex")
    p_enc.add_argument("input", help="Source RGBA PNG")
    p_enc.add_argument("output", help="Destination .ctex path")
    p_enc.set_defaults(func=cmd_encode)

    p_pck = sub.add_parser("patch-pck", help="Update/drop entries in a Godot PCK v3 with full MD5 verification")
    p_pck.add_argument("pck", help="Target .pck path")
    p_pck.add_argument("--put", action="append", help="Add/replace entry: res_path=local_file")
    p_pck.add_argument("--drop", action="append", help="Drop entries whose path contains substring (case-insensitive)")
    p_pck.set_defaults(func=cmd_patch_pck)

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())

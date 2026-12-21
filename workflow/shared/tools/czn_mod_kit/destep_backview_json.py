#!/usr/bin/env python3
"""
destep_backview_json.py — Remove Spine `curve: "stepped"` on bone & deform tracks
in CZN `*_battle_ready.json` files (while preserving `slots` stepped attachment swaps),
and optionally audit baked `CZNM` `.bin` files to verify 0 duplicate frozen frames.

Usage:
  python destep_backview_json.py destep <input_battle_ready.json> <output_smooth.json> [--anims b_idle card_attack card_casting]
  python destep_backview_json.py verify <clip1.bin> [clip2.bin ...]
"""

import argparse
import json
import math
import pathlib
import struct
import sys


def cmd_destep(args: argparse.Namespace) -> int:
    src = pathlib.Path(args.input)
    dst = pathlib.Path(args.output)
    data = json.loads(src.read_text(encoding="utf-8"))
    anims = data.get("animations", {})
    targets = args.anims if args.anims else list(anims.keys())

    removed = 0
    for aname in targets:
        anim = anims.get(aname)
        if not isinstance(anim, dict):
            continue
        for tracks in anim.get("bones", {}).values():
            for keys in tracks.values():
                for k in keys:
                    if isinstance(k, dict) and k.get("curve") == "stepped":
                        del k["curve"]
                        removed += 1
        for skin_map in anim.get("deform", {}).values():
            for slot_map in skin_map.values():
                for keys in slot_map.values():
                    for k in keys:
                        if isinstance(k, dict) and k.get("curve") == "stepped":
                            del k["curve"]
                            removed += 1

    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(data), encoding="utf-8")
    print(f"De-stepped {removed} bone/deform curves across {targets} -> {dst}")
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    rc = 0
    for item in args.bins:
        p = pathlib.Path(item)
        d = p.read_bytes()
        if d[:4] != b"CZNM":
            print(f"[FAIL] {p}: invalid magic {d[:4]!r}")
            rc = 1
            continue
        off = 4
        ver, fps, dur, fcnt = struct.unpack_from("<HHfH", d, off)
        off += 10 + 16
        if args.strict and (fps != 30 or fcnt < 2):
            print(f"[FAIL] {p.name}: expected 30fps and at least two frames, got {fcnt} frames @ {fps}fps")
            rc = 1
            continue
        prev = None
        zero_dups = 0
        for _ in range(fcnt):
            sc = struct.unpack_from("<H", d, off)[0]
            off += 2
            cur = []
            for _ in range(sc):
                off += 1
                vc, ic = struct.unpack_from("<II", d, off)
                off += 8
                for _ in range(vc):
                    cur.append(struct.unpack_from("<ff", d, off))
                    off += 32
                off += ic * 4
            if prev is not None and len(prev) == len(cur) and len(cur) > 0:
                avg_d = sum(math.hypot(a[0] - b[0], a[1] - b[1]) for a, b in zip(cur, prev)) / len(cur)
                if avg_d < args.threshold:
                    zero_dups += 1
            prev = cur
        status = "PASS" if zero_dups == 0 else "WARN"
        if zero_dups > 0 and args.strict:
            rc = 1
        print(f"[{status}] {p.name}: {fcnt} frames @ {fps}fps ({dur:.3f}s), frozen_duplicate_frames={zero_dups}")
    return rc


def main() -> int:
    parser = argparse.ArgumentParser(description="De-step CZN battle_ready Spine JSON & verify 30fps CZNM clips.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_ds = sub.add_parser("destep", help="Strip stepped curves on bones & deform tracks.")
    p_ds.add_argument("input", help="Source *_battle_ready.json")
    p_ds.add_argument("output", help="Output smooth JSON path")
    p_ds.add_argument("--anims", nargs="*", default=["b_idle", "card_attack", "card_casting"], help="Animation names to de-step")
    p_ds.set_defaults(func=cmd_destep)

    p_vf = sub.add_parser("verify", help="Audit baked CZNM .bin files for consecutive duplicate frozen frames.")
    p_vf.add_argument("bins", nargs="+", help="One or more CZNM .bin files")
    p_vf.add_argument("--threshold", type=float, default=0.01, help="Avg vertex delta (px) below which frame is considered frozen")
    p_vf.add_argument("--strict", action="store_true", help="Require 30fps, at least two frames and no detected frozen duplicates")
    p_vf.set_defaults(func=cmd_verify)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())

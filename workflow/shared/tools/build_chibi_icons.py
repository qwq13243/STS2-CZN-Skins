"""Generate transparent STS2 icons from a raw CZN map head (premultiplied RGBA)."""
from pathlib import Path
import sys
import io
import re
import struct
from PIL import Image

def build(source, output):
    head = Image.open(source).convert("RGBA")
    bounds = head.getbbox()
    if not bounds or head.getpixel((0, 0))[3]:
        raise ValueError(f"Expected transparent map art: {source}")
    # Keep premultiplied RGB through filtering. Convert to straight alpha once.
    head = Image.frombytes("RGBa", head.size, head.tobytes()).crop(bounds)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    for name, size in (("face_icon", 124), ("run_history_icon", 96)):
        scale = (size - 6) / max(head.size)
        icon = head.resize(tuple(round(n * scale) for n in head.size), Image.Resampling.LANCZOS).convert("RGBA")
        canvas = Image.new("RGBA", (size, size))
        canvas.paste(icon, ((size - icon.width)//2, (size - icon.height)//2))
        canvas.save(output / (name + ".png"))
        mask = Image.new("RGBA", canvas.size, "white")
        mask.putalpha(canvas.getchannel("A"))
        mask.save(output / (name + "_outline.png"))

def imports(game, character, icons, pck_root):
    """Resolve the actual texture remaps of direct scene references in this build."""
    from czn_mod_kit.make_godot_ctex import encode_gst2_ctex_bytes
    prefix = f"images/ui/top_panel/character_icon_{character}"
    targets = {prefix+s+".png.import": s for s in ("", "_outline")}
    entries = {}
    with Path(game).open("rb") as stream:
        magic, version, *_, base, directory = struct.unpack("<4s5IQQ", stream.read(40))
        if (magic, version) != (b"GDPC", 3):
            raise ValueError("Expected a Godot v3 pack")
        stream.seek(directory)
        for _ in range(struct.unpack("<I", stream.read(4))[0]):
            name = stream.read(struct.unpack("<I", stream.read(4))[0]).rstrip(b"\0").decode()
            offset, length = struct.unpack("<QQ", stream.read(16))
            stream.read(20)
            if name in targets:
                entries[name] = (base + offset, length)
        paths = []
        for name, suffix in targets.items():
            offset, length = entries[name]
            stream.seek(offset)
            remap = stream.read(length).decode()
            path = re.search(r'path[^=]*="res://(\.godot/imported/[\w.-]+\.ctex)"', remap)[1]
            png = Path(icons) / f"run_history_icon{suffix}.png"
            # SkinChanger also resolves canonical PNGs while provider callbacks are suspended.
            original_import = Path(pck_root) / name
            original_import.parent.mkdir(parents=True, exist_ok=True)
            original_import.write_bytes(remap.encode())
            original_import.with_suffix("").write_bytes(png.read_bytes())
            data = encode_gst2_ctex_bytes(png)
            with Image.open(io.BytesIO(data[56:])) as decoded, Image.open(png) as original:
                assert decoded.size == original.size == (96, 96)
                assert decoded.convert("RGBa").tobytes() == original.convert("RGBa").tobytes()
            out = Path(pck_root) / path
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(data)
            paths.append(path)
        return paths

if __name__ == "__main__":
    build(*sys.argv[1:])

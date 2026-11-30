#!/usr/bin/env python3
"""Generate anti-aliased PNG and multi-size Windows .ico icons for VibePad 3.0.0."""

import os
import struct
import zlib

ASSETS_DIR = os.path.dirname(os.path.abspath(__file__))
PNG_PATH = os.path.join(ASSETS_DIR, "vibepad.png")
ICO_PATH = os.path.join(ASSETS_DIR, "vibepad.ico")


def _make_fallback_png(size: int = 64) -> bytes:
    """Create a crisp 64x64 rounded squircle RGBA PNG icon in pure Python when Pillow is unavailable."""
    raw_rows = []
    cx, cy = (size - 1) / 2.0, (size - 1) / 2.0
    half = size * 0.44
    rad = size * 0.22
    inner = half - rad

    for y in range(size):
        row = bytearray([0])
        for x in range(size):
            dx = max(abs(x - cx) - inner, 0.0)
            dy = max(abs(y - cy) - inner, 0.0)
            dist = (dx * dx + dy * dy) ** 0.5
            if dist > rad:
                row.extend((0, 0, 0, 0))
            elif dist > rad - 2.2:
                row.extend((122, 162, 247, 255))
            else:
                nx = x / size
                ny = y / size
                on_left = abs((ny - 0.34) - 1.65 * (nx - 0.32)) < 0.075 and 0.31 <= nx <= 0.51 and 0.33 <= ny <= 0.67
                on_right = abs((ny - 0.34) + 1.65 * (nx - 0.68)) < 0.075 and 0.49 <= nx <= 0.69 and 0.33 <= ny <= 0.67
                on_pill = 0.40 <= nx <= 0.60 and 0.72 <= ny <= 0.77
                if on_left or on_right:
                    row.extend((125, 207, 255, 255))
                elif on_pill:
                    row.extend((158, 206, 106, 255))
                else:
                    row.extend((25, 28, 44, 255))
        raw_rows.append(bytes(row))

    raw_data = b"".join(raw_rows)

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw_data)) + chunk(b"IEND", b"")


def build_icons() -> None:
    try:
        from PIL import Image, ImageDraw  # type: ignore

        scale = 4
        canvas_sz = 256 * scale
        img = Image.new("RGBA", (canvas_sz, canvas_sz), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        pad = 14 * scale
        draw.rounded_rectangle(
            (pad, pad, canvas_sz - pad, canvas_sz - pad),
            radius=58 * scale,
            fill=(25, 28, 44, 255),
            outline=(122, 162, 247, 255),
            width=7 * scale,
        )

        inner_pad = 24 * scale
        draw.rounded_rectangle(
            (inner_pad, inner_pad, canvas_sz - inner_pad, canvas_sz - inner_pad),
            radius=48 * scale,
            outline=(255, 255, 255, 28),
            width=2 * scale,
        )

        draw.rounded_rectangle(
            (52 * scale, 46 * scale, 204 * scale, 210 * scale),
            radius=30 * scale,
            fill=(41, 46, 68, 220),
        )

        dot_y = 68 * scale
        dot_r = 5 * scale
        for idx, col in enumerate([(247, 118, 142, 230), (224, 175, 104, 230), (158, 206, 106, 230)]):
            cx = (76 + idx * 17) * scale
            draw.ellipse((cx - dot_r, dot_y - dot_r, cx + dot_r, dot_y + dot_r), fill=col)

        pts = [(84 * scale, 96 * scale), (128 * scale, 164 * scale), (172 * scale, 96 * scale)]
        stroke_w = 22 * scale
        draw.line(pts, fill=(125, 207, 255, 255), width=stroke_w, joint="curve")
        cap_r = stroke_w // 2
        for px, py in pts:
            draw.ellipse((px - cap_r, py - cap_r, px + cap_r, py + cap_r), fill=(125, 207, 255, 255))

        draw.rounded_rectangle(
            (104 * scale, 180 * scale, 152 * scale, 193 * scale),
            radius=6 * scale,
            fill=(158, 206, 106, 255),
        )

        final_img = img.resize((256, 256), Image.Resampling.LANCZOS)
        final_img.save(PNG_PATH, format="PNG")
        final_img.save(
            ICO_PATH,
            format="ICO",
            sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
        )
    except ImportError:
        png_bytes = _make_fallback_png(64)
        with open(PNG_PATH, "wb") as f:
            f.write(png_bytes)
        ico_header = struct.pack("<HHH", 0, 1, 1)
        ico_entry = struct.pack("<BBBBHHII", 64, 64, 0, 0, 1, 32, len(png_bytes), 22)
        with open(ICO_PATH, "wb") as f:
            f.write(ico_header + ico_entry + png_bytes)


if __name__ == "__main__":
    build_icons()
    print(f"Generated {PNG_PATH} and {ICO_PATH}")

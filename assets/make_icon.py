"""Generate desktop/src-tauri/icons/icon.ico from the Staxxy hexagon mark.

Stdlib only (zlib + struct): rasterizes the hexagon to RGBA PNGs and wraps
them in an ICO container (PNG-compressed entries, valid for Windows Vista+).
"""
from __future__ import annotations

import struct
import sys
import zlib
from pathlib import Path


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


# Brand gradient: #c084fc -> #7c3aed (top-left to bottom-right)
C0 = (0xC0, 0x84, 0xFC)
C1 = (0x7C, 0x3A, 0xED)


def gradient(u: float, v: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, (u + v) / 2))
    return tuple(int(lerp(C0[i], C1[i], t)) for i in range(3))  # type: ignore[return-value]


def hexagon(cx: float, cy: float, r: float) -> list[tuple[float, float]]:
    # Flat-ish hexagon matching the SVG mark (pointy top/bottom).
    pts = [(0.0, -1.0), (0.866, -0.5), (0.866, 0.5), (0.0, 1.0), (-0.866, 0.5), (-0.866, -0.5)]
    return [(cx + x * r, cy + y * r) for x, y in pts]


def point_in_poly(x: float, y: float, poly: list[tuple[float, float]]) -> bool:
    inside = False
    j = len(poly) - 1
    for i in range(len(poly)):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def dist_to_edge(x: float, y: float, poly: list[tuple[float, float]]) -> float:
    best = 1e9
    j = len(poly) - 1
    for i in range(len(poly)):
        x1, y1 = poly[j]
        x2, y2 = poly[i]
        dx, dy = x2 - x1, y2 - y1
        ln2 = dx * dx + dy * dy
        t = 0.0 if ln2 == 0 else max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / ln2))
        px, py = x1 + t * dx, y1 + t * dy
        best = min(best, ((x - px) ** 2 + (y - py) ** 2) ** 0.5)
        j = i
    return best


def render(size: int) -> bytes:
    """Render RGBA pixel rows for one icon size (supersampled 2x)."""
    ss = 2
    n = size * ss
    cx = cy = n / 2
    outer = hexagon(cx, cy, n * 0.44)
    inner = hexagon(cx, cy, n * 0.24)
    stroke_w = n * 0.055

    big: list[list[tuple[int, int, int, int]]] = []
    for py in range(n):
        row: list[tuple[int, int, int, int]] = []
        for px in range(n):
            x, y = px + 0.5, py + 0.5
            u, v = x / n, y / n
            r, g, b = gradient(u, v)
            a = 0
            d_out = dist_to_edge(x, y, outer)
            if d_out <= stroke_w:  # outer ring stroke
                a = 255
            elif point_in_poly(x, y, inner):  # filled inner hexagon
                a = 217
            elif dist_to_edge(x, y, inner) <= stroke_w * 0.4 and point_in_poly(x, y, outer):
                a = 217
            row.append((r, g, b, a))
        big.append(row)

    # Downsample 2x (box filter) for anti-aliasing.
    out = bytearray()
    for py in range(size):
        out.append(0)  # PNG filter type: None
        for px in range(size):
            acc = [0, 0, 0, 0]
            for dy in range(ss):
                for dx in range(ss):
                    p = big[py * ss + dy][px * ss + dx]
                    for i in range(4):
                        acc[i] += p[i]
            out.extend(c // (ss * ss) for c in acc)
    return bytes(out)


def png_chunk(tag: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))


def make_png(size: int) -> bytes:
    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)  # 8-bit RGBA
    idat = zlib.compress(render(size), 9)
    return (
        b"\x89PNG\r\n\x1a\n"
        + png_chunk(b"IHDR", ihdr)
        + png_chunk(b"IDAT", idat)
        + png_chunk(b"IEND", b"")
    )


def make_ico(sizes: list[int]) -> bytes:
    pngs = [(s, make_png(s)) for s in sizes]
    header = struct.pack("<HHH", 0, 1, len(pngs))
    entries = b""
    offset = len(header) + 16 * len(pngs)
    body = b""
    for s, png in pngs:
        entries += struct.pack(
            "<BBBBHHII", s if s < 256 else 0, s if s < 256 else 0, 0, 0, 1, 32, len(png), offset
        )
        body += png
        offset += len(png)
    return header + entries + body


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("icon.ico")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(make_ico([16, 32, 48, 256]))
    # Tauri also wants plain PNGs for some targets; write the 256 as icon.png.
    (out.parent / "icon.png").write_bytes(make_png(256))
    print(f"wrote {out} ({out.stat().st_size} bytes)")

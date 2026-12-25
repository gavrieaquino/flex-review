"""Where the bushes are, read from the installed game's walking map. Nothing in the game's folder is changed.

The file marks every 50-unit square as open, wall or bush. It holds one map per dragon type, and the one with the most copies is the
usual map. Saves data/bushes.json: for each bush, its squares as [column, row], counted from the bottom left. Not shared, because the map is Riot's.

Run with Python 3.14 or newer, which can unpack the file:  python -m flexreview.research.bushes [Map11.wad.client]
"""

from __future__ import annotations

import json
import struct
import sys
from collections import Counter
from pathlib import Path

from flexreview.paths import ROOT

GAME = Path(r"C:\Riot Games\League of Legends\Game\DATA\FINAL\Maps\Shipping\Map11.wad.client")
OUT, SQUARE, HEAD, CELL, BUSH = ROOT / "data" / "bushes.json", 50, 39, 48, 1  # squares are 50 units; then bytes before the squares, bytes for each, and the bush mark


def grids(path: Path) -> list[tuple[int, int, bytes]]:
    """Columns, rows and the marks of every walking map in the file."""
    from compression import zstd

    out = []
    with path.open("rb") as f:
        n = struct.unpack_from("<I", f.read(272), 268)[0]
        toc = f.read(32 * n)
        for i in range(n):
            _, at, packed, size, kind = struct.unpack_from("<QIIIB", toc, 32 * i)
            if not 5_000_000 < size < 20_000_000 or kind & 15 not in (0, 3):
                continue
            f.seek(at)
            raw = f.read(packed)
            if kind & 15 == 3:
                start = zstd.ZstdDecompressor().decompress(raw, max_length=HEAD)
                raw = raw if len(start) < HEAD or start[0] != 7 or struct.unpack_from("<f", start, 27)[0] != SQUARE else zstd.decompress(raw)
            if raw[0] == 7 and struct.unpack_from("<f", raw, 27)[0] == SQUARE:
                w, h = struct.unpack_from("<II", raw, 31)
                start = HEAD + CELL * w * h
                out.append((w, h, raw[start:start + 2 * w * h]))
    return out


def patches(squares: set[tuple[int, int]]) -> list[list[tuple[int, int]]]:
    """Touching squares, corners included, make one bush."""
    left, out = set(squares), []
    for first in sorted(squares):
        if first not in left:
            continue
        left.remove(first)
        bush = [first]
        for x, y in bush:  # grows while it is read
            for near in [(x + a, y + b) for a in (-1, 0, 1) for b in (-1, 0, 1)]:
                if near in left:
                    left.remove(near)
                    bush.append(near)
        out.append(sorted(bush))
    return out


def main() -> None:
    found = grids(Path(sys.argv[1]) if len(sys.argv) > 1 else GAME)
    if not found:
        raise SystemExit("No walking map found in that file.")
    marks = Counter((w, frozenset(i for i in range(w * h) if m[2 * i] & BUSH)) for w, h, m in found)
    (w, squares), copies = marks.most_common(1)[0]
    all_ = patches({(i % w, i // w) for i in squares})
    OUT.write_text(json.dumps({"bushes": all_}, separators=(",", ":")), encoding="utf-8")
    print(f"{len(all_)} bushes, from the map with {copies} of {len(found)} copies")


if __name__ == "__main__":
    main()

"""Replay a partial Base64 recovery from the 223,705,468-byte EFTA01011526 PDF.

Requires Python 3.10+ and numpy. Does not render or write the underlying
document. Only the listed, hash-pinned source page ranges are inflated.
"""

import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import zlib

import numpy as np

HERE = Path(__file__).resolve().parent
MANIFEST = json.loads((HERE / "streams.json").read_text(encoding="utf-8"))
PROFILE = json.loads((HERE / "glyphs.json").read_text(encoding="utf-8"))
rules = {int(k): v for k, v in PROFILE["pixels"].items()}
ilrules = {bytes.fromhex(k): v for k, v in PROFILE["stems"].items()}
mid = np.array(PROFILE["centers"])
wi = np.array(PROFILE["widths"])
XREF = 222419149
HEIGHT = 1056
WIDTH = 816


def check(value, reason):
    if not value:
        raise ValueError(reason)


def inflate(blob, expected):
    dec = zlib.decompressobj()
    raw = dec.decompress(blob, expected + 1)
    check(
        dec.eof
        and not dec.unused_data
        and not dec.unconsumed_tail
        and len(raw) == expected,
        "Incomplete or overlong zlib stream",
    )
    return raw


# Baseline locations are approximate. Snap to the lower edge of the ink.
def rows(v, top, count):
    a = []
    for i in range(count):
        y = round(top + i * 14.6)
        y = max(
            range(y - 2, y + 3),
            key=lambda yy: v[yy].astype(int).sum() - v[yy + 1].astype(int).sum(),
        )
        a.append(v[y - 10 : y + 4])
    return np.stack(a)


chrs = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"


def colcode(line):
    return [int.from_bytes(p, "big") for p in np.ascontiguousarray(line[1:14].T)]


# Match exact 13-pixel gray columns. Merge adjacent votes for the same center.
def findtokens(row):
    tok = []
    for idx, v in enumerate(colcode(row)):
        if int(v) in rules:
            c, shift = rules[int(v)]
            tok.append((idx - shift, c, idx))
    d = []
    for h, c, x in tok:
        if d and d[-1][1] == c and abs(d[-1][0] - h) < 1.6:
            u, _, k = d[-1]
            d[-1] = ((u * k + h) / (k + 1), c, k + 1)
        else:
            d.append((h, c, 1))
    return d


# Narrow stems and ascender/descender pairs need additional context.
def gettok(row):
    li = findtokens(row)
    u = row[1:].T.copy().tobytes()
    for i in range(17, 800):
        c = ilrules.get(u[i * 13 : i * 13 + 26])
        if not c:
            continue
        if not any(-1.8 < x - i < (2.5 if b == "j" else 4.22) for x, b, k in li):
            li.append((i, c, 2))
    li = sorted(li)
    li = [
        (x, c, k)
        for x, c, k in li
        if not (
            c in "dq"
            and any(
                abs(x - z) < 1.4
                and q in "dq"
                and q != c
                and (c == "d") == (row[11:14, round(x) + 1 : round(x) + 5].sum() > 500)
                for z, q, t in li
            )
        )
    ]
    return li


def Xdiff(t):
    prev = 0
    off = []
    for i, (x, c, k) in enumerate(t):
        cidx = chrs.index(c)
        off.append(x / 10 - prev - mid[cidx])
        prev += wi[cidx]
    return np.diff([0] + off)


# Widths suggest provisional readings for gaps. They have no independent
# evidential status. Only the full stream checks below accept a reading.
def mainfix(t):
    t = [
        z
        for j, z in enumerate(t)
        if not (
            z[-1] == 1
            and any(
                a != j and abs(z[0] - y[0]) < 22 and y[2] >= 2 for a, y in enumerate(t)
            )
        )
    ]
    out = []
    deltas = Xdiff(t)
    for j, (x, c, k) in enumerate(t):
        d = deltas[j]
        if d > 2:
            if 6.85 < d < 8.95:
                out.append("7")
            elif 2.6 < d < 5.86:
                out.append("j" if c == "j" and d < 4.1 else "I" if d >= 4.47 else "l")
            elif 14.5 < d < 17:
                out.extend("77")

        out.append(c)
    if len(out) == 75:
        out.append("7")
    return "".join(out)


def recognize(v):
    result = []
    for strip in rows(v, 23, 70):
        tokens = [[int(round(x * 10)), c, int(k)] for x, c, k in gettok(strip)]
        s = mainfix(tokens)
        if len(s) == 77 and "WJW" in s:
            s = s.replace("WJW", "WW", 1)
        result.append(s)
    return result


def offsets(read):
    # Original revision, before the searchable text layer was appended.
    table = read(XREF, XREF + 547180)
    check(table.startswith(b"xref\r\n0 27354\r\n"), "Unrecognized PDF revision")
    objs = [int(v) for v in re.findall(rb"(\d{10}) \d{5} n", table)]
    loc = [x for x, y in zip(objs, objs[1:]) if y - x > 24000]
    check(len(loc) == 1099 and loc == sorted(loc), "Unexpected page layout")
    return loc


def page_text(num, raw):
    expected = MANIFEST["source_page_ranges_sha256"][str(num)]
    check(
        hashlib.sha256(raw).hexdigest() == expected, f"Page {num} source bytes differ"
    )
    header, _, payload = raw.partition(b"stream\r\n")
    check(b"/Width 816 /Height 1056" in header, "Wrong raster size")
    z = zlib.decompressobj()
    pixels = z.decompress(payload, WIDTH * HEIGHT + 1)
    check(z.eof and len(pixels) == WIDTH * HEIGHT, "Page did not inflate")
    return recognize(255 - np.frombuffer(pixels, np.uint8).reshape(HEIGHT, WIDTH))


def validate(record, pages):
    obj = record["object"]
    lines = []
    for i in range(record["rows"]):
        step, row = divmod(record["first_line"] + i, 70)
        lines.append(pages[record["source_page"] + step][row])
    # All exceptions are explicit, right to left, with the old glyphs checked.
    for r, k, before, after in sorted(record["edits"], reverse=True):
        line = lines[r]
        check(
            line[k : k + len(before)] == before,
            f"Unexpected OCR at object {obj} row {r}",
        )
        lines[r] = line[:k] + after + line[k + len(before) :]
    check(all(len(s) == 76 for s in lines), f"Row width mismatch in {obj}")
    block = base64.b64decode("".join(lines), validate=True)[record["skip"] :]
    header = block[: record["header_bytes"]]
    check(header.startswith(f"{obj} 0 obj\r\n".encode()), f"Wrong object at {obj}")
    end = f"/Filter/FlateDecode/Length {record['compressed_size']}>>\r\nstream\r\n".encode()
    check(header.endswith(end), f"Length or header mismatch at object {obj}")
    b = block[len(header) : len(header) + record["compressed_size"]]
    check(
        hashlib.sha256(b).hexdigest() == record["compressed_sha256"],
        f"Compressed hash mismatch in {obj}",
    )
    plain = inflate(b, record["inflated_size"])
    check(
        hashlib.sha256(plain).hexdigest() == record["inflated_sha256"],
        f"Inflated hash mismatch in {obj}",
    )
    return len(b), len(plain)


def verify(read):
    loc = offsets(read)
    pages = {}
    wanted = sorted(int(k) for k in MANIFEST["source_page_ranges_sha256"])
    # Adjacent page reads are coalesced in small groups.
    while wanted:
        first = last = wanted.pop(0)
        while wanted and wanted[0] == last + 1 and last - first < 17:
            last = wanted.pop(0)
        block = read(loc[first - 1], loc[last])
        for num in range(first, last + 1):
            chunk = block[loc[num - 1] - loc[first - 1] : loc[num] - loc[first - 1]]
            pages[num] = page_text(num, chunk)
    for item in MANIFEST["streams"]:
        comp, raw = validate(item, pages)
        print(
            f"OK page {item['page']:02}  object {item['object']:3}  {comp:6} -> {raw:6} bytes"
        )
    print(f"Validated {len(MANIFEST['streams'])} streams on {len(pages)} source pages.")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path, help="Original EFTA01011526.pdf")
    source = ap.parse_args().source
    check(source.stat().st_size == MANIFEST["source_bytes"], "Source length differs")
    with source.open("rb") as f:

        def read(a, b):
            check(
                0 <= a < b <= MANIFEST["source_bytes"] and b - a <= 10000000,
                "Invalid range",
            )
            f.seek(a)
            data = f.read(b - a)
            check(len(data) == b - a, "Range incomplete")
            return data

        verify(read)


if __name__ == "__main__":
    main()

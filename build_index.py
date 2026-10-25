"""Rebuild Keiyoushi index.pb: drop adult extensions (field 7 == 3 + a few explicit names), make the rest visible (field 7 = 1)."""
import gzip, sys

SRC, DST = sys.argv[1], sys.argv[2]
EXTRA_BLOCK = {b"Manhwa18TX", b"Toonily", b"HentaiThai.net", b"18Manhua", b"Shenshi Huisuo"}


def varint(b, i):
    r = s = 0
    while True:
        c = b[i]; i += 1
        r |= (c & 0x7F) << s; s += 7
        if c < 0x80:
            return r, i


def enc_varint(n):
    out = bytearray()
    while True:
        c = n & 0x7F; n >>= 7
        out.append(c | (0x80 if n else 0))
        if not n:
            return bytes(out)


def fields(b):
    """Yield (field_no, wire_type, value, raw_bytes) for each top-level field."""
    i = 0
    while i < len(b):
        start = i
        key, i = varint(b, i)
        fn, wt = key >> 3, key & 7
        if wt == 0:
            v, i = varint(b, i)
        elif wt == 2:
            n, i = varint(b, i); v = b[i:i + n]; i += n
        elif wt == 1:
            v = b[i:i + 8]; i += 8
        elif wt == 5:
            v = b[i:i + 4]; i += 4
        yield fn, wt, v, b[start:i]


def ld(fn, payload):
    return enc_varint(fn << 3 | 2) + enc_varint(len(payload)) + payload


raw = gzip.decompress(open(SRC, "rb").read())
out, kept, dropped = bytearray(), 0, []
for fn, wt, v, rawf in fields(raw):
    if fn != 101:
        out += rawf
        continue
    body = bytearray()
    for efn, ewt, ev, eraw in fields(v):
        if efn != 1:
            body += eraw
            continue
        ext = {f: val for f, _, val, _ in fields(ev)}
        if ext.get(7) == 3 or ext[1] in EXTRA_BLOCK:
            dropped.append(ext[1].decode())
            continue
        new = bytearray()
        for f, w, val, r in fields(ev):
            new += (enc_varint(7 << 3) + enc_varint(1)) if f == 7 else r
        body += ld(1, bytes(new)); kept += 1
    out += ld(101, bytes(body))

open(DST, "wb").write(gzip.compress(bytes(out), 9))
print(f"kept {kept}, dropped {len(dropped)}")

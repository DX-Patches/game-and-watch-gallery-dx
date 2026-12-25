"""IPS and BPS patch writers, with readers used to verify each patch after writing it."""

import zlib

# same-byte runs at least this long become RLE records
FILL_MIN = 16
# an IPS record's two-byte size field
MAX_RECORD = 0xFFFF
# equal stretches shorter than this are bridged, since a new record costs 5 bytes
GAP = 6


def _changed_runs(src, dst):
    """yield (start, end) ranges of dst that differ from src, bridging short equal gaps"""
    n = len(dst)
    differs = lambda k: k >= len(src) or src[k] != dst[k]

    i = 0
    while i < n:
        if not differs(i):
            i += 1
            continue

        j = i + 1
        last = i
        while j < n and j - last <= GAP:
            if differs(j):
                last = j
            j += 1

        yield i, last + 1
        i = last + 1


def ips(src, dst):
    assert len(dst) <= 0x454F46, "an IPS record may not start at the offset that spells EOF"
    out = bytearray(b"PATCH")

    for start, end in _changed_runs(src, dst):
        i = start
        while i < end:
            j = i
            while j < end and dst[j] == dst[i] and j - i < MAX_RECORD:
                j += 1

            if j - i >= FILL_MIN:
                out += i.to_bytes(3, "big") + b"\0\0" + (j - i).to_bytes(2, "big") + dst[i : i + 1]
                i = j
                continue

            # literal chunk up to the next long fill
            j = i
            while j < end and j - i < MAX_RECORD:
                k = j
                while k < end and dst[k] == dst[j] and k - j < FILL_MIN:
                    k += 1
                if k - j >= FILL_MIN:
                    break
                j += 1

            out += i.to_bytes(3, "big") + (j - i).to_bytes(2, "big") + dst[i:j]
            i = j

    return bytes(out + b"EOF")


def apply_ips(src, patch):
    assert patch[:5] == b"PATCH"
    out = bytearray(src)
    i = 5

    while patch[i : i + 3] != b"EOF":
        off = int.from_bytes(patch[i : i + 3], "big")
        size = int.from_bytes(patch[i + 3 : i + 5], "big")
        i += 5
        if size == 0:
            size = int.from_bytes(patch[i : i + 2], "big")
            data = patch[i + 2 : i + 3] * size
            i += 3
        else:
            data = patch[i : i + size]
            i += size

        if off + size > len(out):
            out += bytes(off + size - len(out))
        out[off : off + size] = data

    return bytes(out)


def _num(n):
    out = bytearray()
    while True:
        x = n & 0x7F
        n >>= 7
        if n == 0:
            out.append(0x80 | x)
            return bytes(out)
        out.append(x)
        n -= 1


def bps(src, dst):
    """BPS with SourceRead, TargetRead and TargetCopy (used as run-length for fills)"""
    out = bytearray(b"BPS1") + _num(len(src)) + _num(len(dst)) + _num(0)
    n = len(dst)
    same = lambda k: k < len(src) and src[k] == dst[k]
    target_rel = 0

    i = 0
    while i < n:
        j = i
        if same(i):
            while j < n and same(j):
                j += 1
            out += _num(((j - i - 1) << 2) | 0)
            i = j
            continue

        while j < n and dst[j] == dst[i]:
            j += 1

        if j - i >= FILL_MIN:
            # one literal byte, then copy it forward from the output itself
            out += _num((0 << 2) | 1) + dst[i : i + 1]
            rel = i - target_rel
            out += _num(((j - i - 2) << 2) | 3) + _num((abs(rel) << 1) | (rel < 0))
            target_rel = i + (j - i - 1)
            i = j
            continue

        j = i
        while j < n and not same(j):
            k = j
            while k < n and dst[k] == dst[j] and k - j < FILL_MIN:
                k += 1
            if k - j >= FILL_MIN:
                break
            j += 1

        if j == i:
            j = i + 1
        out += _num(((j - i - 1) << 2) | 1) + dst[i:j]
        i = j

    for blob in (src, dst):
        out += zlib.crc32(blob).to_bytes(4, "little")
    out += zlib.crc32(bytes(out)).to_bytes(4, "little")
    return bytes(out)


def apply_bps(src, patch):
    assert patch[:4] == b"BPS1"
    assert zlib.crc32(patch[:-4]) == int.from_bytes(patch[-4:], "little"), "patch is damaged"
    pos = 4

    def num():
        nonlocal pos
        data, shift = 0, 1
        while True:
            x = patch[pos]
            pos += 1
            data += (x & 0x7F) * shift
            if x & 0x80:
                return data
            shift <<= 7
            data += shift

    src_size, dst_size, meta = num(), num(), num()
    pos += meta
    assert (
        src_size == len(src) and zlib.crc32(src) == int.from_bytes(patch[-12:-8], "little")
    ), "wrong source file"

    out = bytearray()
    src_rel = target_rel = 0
    while pos < len(patch) - 12:
        v = num()
        action, length = v & 3, (v >> 2) + 1
        if action == 0:
            out += src[len(out) : len(out) + length]
        elif action == 1:
            out += patch[pos : pos + length]
            pos += length
        else:
            v = num()
            rel = (-1 if v & 1 else 1) * (v >> 1)
            if action == 2:
                src_rel += rel
                out += src[src_rel : src_rel + length]
                src_rel += length
            else:
                target_rel += rel
                for _ in range(length):
                    out.append(out[target_rel])
                    target_rel += 1

    assert (
        len(out) == dst_size and zlib.crc32(out) == int.from_bytes(patch[-8:-4], "little")
    ), "bad result"
    return bytes(out)

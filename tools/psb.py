"""Minimal PSB (v3, unencrypted) reader/writer, enough for KAG .scn files.

PSB(data).tree() gives plain Python objects (str for strings); serialize(psb, tree) writes a
new file from a (possibly edited) tree, reusing the original key-name table and resources.
Wrapper types keep the original encodings so an unedited tree round-trips structurally.
"""
import json
import struct
import sys
import zlib

HDR = ['offNames', 'offStrings', 'offStringsData', 'offChunkOffsets', 'offChunkLengths', 'offChunkData', 'offEntries']


class IntArray(list):
    """0x0D-0x14 packed int array value (distinct from a 0x20 list)."""


class F32(float):
    pass


class F64(float):
    pass


class F0(float):
    """0x1D: float zero."""


class Res(int):
    """0x19-0x1C resource reference."""


def read_packed(d, p):
    """Packed int array: [0x0C+cw][count][0x0C+ew][count*ew bytes]. Returns (list, end)."""
    cw = d[p] - 0x0C
    cnt = int.from_bytes(d[p + 1:p + 1 + cw], 'little')
    p += 1 + cw
    ew = d[p] - 0x0C
    p += 1
    vals = [int.from_bytes(d[p + i * ew:p + (i + 1) * ew], 'little') for i in range(cnt)]
    return vals, p + cnt * ew


def _uwidth(n):
    w = 1
    while n >= 1 << (8 * w):
        w += 1
    return w


def write_packed(vals):
    cw, ew = _uwidth(len(vals)), _uwidth(max(vals, default=0))
    out = bytearray([0x0C + cw]) + len(vals).to_bytes(cw, 'little') + bytes([0x0C + ew])
    for v in vals:
        out += v.to_bytes(ew, 'little')
    return bytes(out)


class PSB:
    def __init__(self, data: bytes):
        if data[:4] == b'mdf\0':
            data = zlib.decompress(data[8:])
        assert data[:4] == b'PSB\0', data[:4]
        self.raw = data
        self.version, self.encrypt = struct.unpack_from('<HH', data, 4)
        assert self.encrypt == 0, 'encrypted PSB not supported'
        self.hlen = struct.unpack_from('<I', data, 8)[0]
        self.h = dict(zip(HDR, struct.unpack_from('<7I', data, 12)))
        d = data
        charset, p = read_packed(d, self.h['offNames'])
        ndata, p = read_packed(d, p)
        nidx, p = read_packed(d, p)
        self.names_end = p
        self.names = []
        for i in nidx:
            buf = []
            chr_ = ndata[i]
            while chr_ != 0:
                code = ndata[chr_]
                buf.append(chr_ - charset[code])
                chr_ = code
            self.names.append(bytes(reversed(buf)).decode('utf-8', 'replace'))
        offs, _ = read_packed(d, self.h['offStrings'])
        sd = self.h['offStringsData']
        self.strings = [d[sd + o:d.index(b'\0', sd + o)].decode('utf-8') for o in offs]

    def _val(self, p):
        d = self.raw
        t = d[p]
        if t == 0x01:
            return None
        if t in (0x02, 0x03):
            return t == 0x03
        if 0x04 <= t <= 0x0C:
            n = t - 0x04
            return int.from_bytes(d[p + 1:p + 1 + n], 'little', signed=True) if n else 0
        if 0x0D <= t <= 0x14:
            return IntArray(read_packed(d, p)[0])
        if 0x15 <= t <= 0x18:
            return self.strings[int.from_bytes(d[p + 1:p + 1 + t - 0x14], 'little')]
        if 0x19 <= t <= 0x1C:
            return Res(int.from_bytes(d[p + 1:p + 1 + t - 0x18], 'little'))
        if t == 0x1D:
            return F0(0.0)
        if t == 0x1E:
            return F32(struct.unpack_from('<f', d, p + 1)[0])
        if t == 0x1F:
            return F64(struct.unpack_from('<d', d, p + 1)[0])
        if t == 0x20:
            offs, q = read_packed(d, p + 1)
            return [self._val(q + o) for o in offs]
        if t == 0x21:
            keys, q = read_packed(d, p + 1)
            offs, q = read_packed(d, q)
            return {self.names[k]: self._val(q + o) for k, o in zip(keys, offs)}
        raise ValueError(f'unknown PSB type {t:#x} at {p:#x}')

    def tree(self):
        return self._val(self.h['offEntries'])


def serialize(psb: PSB, tree) -> bytes:
    """Write a PSB from `tree`; keys must come from psb.names (no new keys)."""
    name_idx = {n: i for i, n in enumerate(psb.names)}
    str_idx = {}
    strings = []

    def sid(s):
        i = str_idx.get(s)
        if i is None:
            i = str_idx[s] = len(strings)
            strings.append(s)
        return i

    def enc(v):
        if v is None:
            return b'\x01'
        if v is True or v is False:
            return b'\x03' if v else b'\x02'
        if isinstance(v, Res):
            w = _uwidth(v)
            return bytes([0x18 + w]) + int(v).to_bytes(w, 'little')
        if isinstance(v, int):
            if v == 0:
                return b'\x04'
            w = 1
            while not -(1 << (8 * w - 1)) <= v < (1 << (8 * w - 1)):
                w += 1
            return bytes([0x04 + w]) + v.to_bytes(w, 'little', signed=True)
        if isinstance(v, F0):
            return b'\x1d'
        if isinstance(v, F32):
            return b'\x1e' + struct.pack('<f', v)
        if isinstance(v, float):
            return b'\x1f' + struct.pack('<d', v)
        if isinstance(v, str):
            i = sid(v)
            w = _uwidth(i)
            return bytes([0x14 + w]) + i.to_bytes(w, 'little')
        if isinstance(v, IntArray):
            return write_packed(list(v))
        if isinstance(v, list):
            items, offs, pos = [], [], 0
            for x in v:
                b = enc(x)
                offs.append(pos)
                items.append(b)
                pos += len(b)
            return b'\x20' + write_packed(offs) + b''.join(items)
        if isinstance(v, dict):
            keys, items, offs, pos = [], [], [], 0
            for k, x in v.items():
                b = enc(x)
                keys.append(name_idx[k])
                offs.append(pos)
                items.append(b)
                pos += len(b)
            return b'\x21' + write_packed(keys) + write_packed(offs) + b''.join(items)
        raise TypeError(type(v))

    d = psb.raw
    h = psb.h
    names = d[h['offNames']:psb.names_end]
    entries = enc(tree)
    blob, soffs = bytearray(), []
    for s in strings:
        soffs.append(len(blob))
        blob += s.encode('utf-8') + b'\0'
    chunk_offs = d[h['offChunkOffsets']:h['offChunkLengths']]
    chunk_lens = d[h['offChunkLengths']:h['offChunkData']]
    chunk_data = d[h['offChunkData']:]

    out = bytearray(d[:psb.hlen])
    nh = {'offNames': len(out)}
    out += names
    nh['offEntries'] = len(out)
    out += entries
    nh['offStrings'] = len(out)
    out += write_packed(soffs)
    nh['offStringsData'] = len(out)
    out += blob
    nh['offChunkOffsets'] = len(out)
    out += chunk_offs
    nh['offChunkLengths'] = len(out)
    out += chunk_lens
    nh['offChunkData'] = len(out)
    out += chunk_data
    struct.pack_into('<7I', out, 12, *[nh[k] for k in HDR])
    if psb.hlen >= 0x2C:  # v3+: adler32 over header bytes 8..40
        struct.pack_into('<I', out, 40, zlib.adler32(bytes(out[8:40])))
    return bytes(out)


def _same(a, b):
    """Structural equality that also checks wrapper types (float kinds, int arrays)."""
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return list(a) == list(b) and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    return a == b or (a != a and b != b)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    psb = PSB(open(sys.argv[1], 'rb').read())
    t = psb.tree()
    print('version', psb.version, 'names', len(psb.names), 'strings', len(psb.strings))
    re_ = PSB(serialize(psb, t))
    print('structural round-trip:', _same(t, re_.tree()))
    if len(sys.argv) > 2:
        print(json.dumps(t, ensure_ascii=False, indent=1)[:int(sys.argv[2])])

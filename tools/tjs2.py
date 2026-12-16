"""Minimal TJS2 bytecode (TJS2100) reader/writer for the DATA chunk string table."""
import struct
import sys


def _pad4(n):
    return (n + 3) & ~3


class TJS2:
    def __init__(self, data: bytes):
        assert data[:8] == b'TJS2100\0', data[:8]
        assert data[12:16] == b'DATA'
        dsize = struct.unpack_from('<I', data, 16)[0]
        p = 20
        self.head = data[:12]
        sections = []  # raw (count, payload) for byte/short/int/long/double arrays
        for elem in (1, 2, 4, 8, 8):
            cnt = struct.unpack_from('<I', data, p)[0]
            ln = _pad4(cnt * elem)
            sections.append(data[p:p + 4 + ln])
            p += 4 + ln
        self.pre = b''.join(sections)
        cnt = struct.unpack_from('<I', data, p)[0]
        p += 4
        self.strings = []
        for _ in range(cnt):
            n = struct.unpack_from('<I', data, p)[0]
            p += 4
            self.strings.append(data[p:p + n * 2].decode('utf-16le', 'surrogatepass'))
            p += _pad4(n * 2)
        data_end = 12 + dsize  # size includes 'DATA' tag and size field
        self.post = data[p:data_end]  # octets
        self.rest = data[data_end:]   # OBJS chunk etc.

    def build(self) -> bytes:
        s = [struct.pack('<I', len(self.strings))]
        for t in self.strings:
            b = t.encode('utf-16le', 'surrogatepass')
            s.append(struct.pack('<I', len(b) // 2) + b + b'\0' * (_pad4(len(b)) - len(b)))
        body = self.pre + b''.join(s) + self.post
        out = b'DATA' + struct.pack('<I', len(body) + 8) + body + self.rest
        out = b'TJS2100\0' + struct.pack('<I', len(out) + 12) + out
        return out


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    raw = open(sys.argv[1], 'rb').read()
    t = TJS2(raw)
    assert t.build() == raw, 'round-trip mismatch'
    for i, s in enumerate(t.strings):
        print(i, repr(s))

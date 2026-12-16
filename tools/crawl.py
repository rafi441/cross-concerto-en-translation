"""Drive krhook: dump storages, scan them for more storage names, repeat until closure.

Usage: python -I crawl.py [seed names...]
"""
import json
import os
import re
import sys
import time
import zlib
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from tjs2 import TJS2  # noqa: E402

DUMP = Path(__file__).resolve().parent.parent / 'dump'
OUT = DUMP / 'out'
STATE = DUMP / 'state.json'
WANT_EXT = {'tjs', 'ks', 'scn', 'txt', 'csv', 'tsv', 'ini', 'json', 'func', 'psb', 'pbd', 'sli', 'stand', 'map', 'asd'}
NAME_RE = re.compile(r'[^\s"\'=,\[\]<>|*;:()&{}\\\x00-\x1f\ufffd`]+?\.([A-Za-z0-9]{2,5})(?![A-Za-z0-9])')


def decode_simple_crypt(d: bytes) -> bytes:
    """KiriKiri 'simple crypt' text (FE FE mode FF FE ...) -> UTF-16LE with BOM."""
    mode = d[2]
    body = d[5:]
    if mode == 2:
        return b'\xff\xfe' + zlib.decompress(body[16:])
    out = bytearray(b'\xff\xfe')
    for i in range(0, len(body) - 1, 2):
        c = body[i] | body[i + 1] << 8
        if mode == 0 and c >= 0x20:
            c ^= ((c & 0xfe) << 8) ^ 1
        elif mode == 1:
            c = ((c & 0xaaaa) >> 1) | ((c & 0x5555) << 1)
        out += bytes((c & 0xff, c >> 8))
    return bytes(out)


def texts_of(path: Path):
    d = path.read_bytes()
    if d[:8] == b'TJS2100\0':
        return TJS2(d).strings
    if d[:2] == b'\xfe\xfe':
        d = decode_simple_crypt(d)
    if d[:4] == b'mdf\0':
        d = zlib.decompress(d[8:])
    if d[:2] == b'\xff\xfe':
        return [d[2:].decode('utf-16le', 'replace')]
    if d[:4] == b'PSB\0':
        return [d.decode('utf-8', 'replace')]
    for enc in ('utf-8-sig', 'cp932'):
        try:
            return [d.decode(enc)]
        except UnicodeDecodeError:
            pass
    return [d.decode('latin-1')]


def candidates(seen_ext: Counter):
    names = set()
    for p in OUT.rglob('*'):
        if not p.is_file():
            continue
        try:
            for t in texts_of(p):
                for m in NAME_RE.finditer(t):
                    ext = m.group(1).lower()
                    seen_ext[ext] += 1
                    if ext in WANT_EXT:
                        n = m.group(0).strip('./')
                        base = n.rsplit('/', 1)[-1]
                        names.update((n, base))
                        if ext == 'txt':
                            names.add(base + '.scn')
        except Exception as e:  # keep crawling past odd files
            print('scan fail', p, e)
    return names


def run_batch(lines, timeout=600):
    for f in ('done', 'result.txt'):
        (DUMP / f).unlink(missing_ok=True)
    (DUMP / 'names.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    (DUMP / 'go').write_text('1')
    t0 = time.time()
    while not (DUMP / 'done').exists():
        if time.time() - t0 > timeout:
            raise TimeoutError('game did not answer (is it running with krhook?)')
        time.sleep(0.5)
    time.sleep(0.2)
    return (DUMP / 'result.txt').read_text(encoding='utf-8').splitlines()


def main():
    state = json.loads(STATE.read_text(encoding='utf-8')) if STATE.exists() else {'tried': {}}
    tried = state['tried']
    queue = set(sys.argv[1:]) | {'startup.tjs'} | candidates(Counter())
    rounds = 0
    while True:
        new = sorted(n for n in queue if n not in tried)
        if not new:
            break
        rounds += 1
        res = run_batch(new)
        for line in res:
            parts = line.split('\t')
            tried[parts[1] if len(parts) > 1 else line] = parts[0] if parts[0] != 'OK' else 'OK\t' + '\t'.join(parts[2:])
        ok = sum(1 for r in res if r.startswith('OK'))
        print(f'round {rounds}: asked {len(new)}, ok {ok}')
        STATE.write_text(json.dumps(state, ensure_ascii=False, indent=0), encoding='utf-8')
        seen = Counter()
        queue = candidates(seen)
    print('done; files dumped:', sum(1 for v in tried.values() if v.startswith('OK')))
    seen = Counter()
    candidates(seen)
    print('extensions referenced:', seen.most_common(40))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()

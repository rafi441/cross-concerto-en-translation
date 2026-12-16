"""Validate _tl/text_en/<scene>.json against _tl/text/<scene>.json.

Usage: python -I check_en.py [scene ...]   (default: all translated scenes)
Exit code 1 if any problem is found.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CJK = re.compile(r'[぀-ヿ㐀-鿿！-～「」『』【】、。]')
SOFT, HARD = 200, 230


def check(stem):
    src = json.loads((ROOT / 'text' / f'{stem}.json').read_text(encoding='utf-8'))['lines']
    p = ROOT / 'text_en' / f'{stem}.json'
    if not p.exists():
        return [f'{stem}: no translation file']
    try:
        en = json.loads(p.read_text(encoding='utf-8'))
    except json.JSONDecodeError as e:
        return [f'{stem}: invalid JSON: {e}']
    errs, long_ = [], 0
    keys = {l['k'] for l in src}
    for k in en:
        if k not in keys:
            errs.append(f'{stem} {k}: unknown key')
    for l in src:
        k, t = l['k'], en.get(l['k'])
        if not isinstance(t, str) or not t.strip():
            errs.append(f'{stem} {k}: missing')
            continue
        for tok in ('\\k', '\\x', '%d;'):
            if l['jp'].count(tok) != t.count(tok):
                errs.append(f'{stem} {k}: {tok} count {t.count(tok)} != {l["jp"].count(tok)}')
        if '\\n' in t or '\n' in t:
            errs.append(f'{stem} {k}: contains a line break')
        if CJK.search(t):
            errs.append(f'{stem} {k}: contains Japanese/Chinese characters')
        if len(t) > HARD:
            errs.append(f'{stem} {k}: {len(t)} chars > {HARD}, shorten')
        elif len(t) > SOFT:
            long_ += 1
    if long_:
        print(f'{stem}: note: {long_} lines between {SOFT} and {HARD} chars')
    return errs


def main():
    stems = sys.argv[1:] or sorted(p.stem for p in (ROOT / 'text_en').glob('*.json'))
    errs = [e for s in stems for e in check(s)]
    for e in errs:
        print(e)
    print(f'{len(stems)} scene(s) checked, {len(errs)} problem(s)')
    sys.exit(1 if errs else 0)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()

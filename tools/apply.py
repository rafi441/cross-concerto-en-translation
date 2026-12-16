"""Write English into the .scn files and put the results in _tl/patch/.

Inputs:  _tl/text_en/<scene>.json  {key: english}   (keys from extract.py)
         _tl/glossary/names.json   {jp display name: english}
Usage:   python -I apply.py [scene stems...]     (default: every scene with a text_en file)
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from psb import PSB, serialize  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'dump' / 'out' / 'arc'
EN = ROOT / 'text_en'
OUT = ROOT / 'patch'
# English goes into every language slot (JP and CN/TW), so the patched files carry no original
# script text and the game shows English whatever language is selected.
# Message box geometry set by _tl/init.tjs: 33px font, reline at 1089px, 4 rows.
# The engine advances each glyph by its width + 2px (text edge).
FONT, WIDTH, EDGE, MAX_LINES = '33', 1089, 2, 4
WIDTHS = json.loads((ROOT / 'glossary' / 'charwidths.json').read_text(encoding='utf-8'))[FONT]
TOKENS = re.compile(r'\\[kx]|%[^;\s]*;')  # zero-width control tokens


def text_width(s):
    return sum(WIDTHS.get(c, int(FONT)) + EDGE for c in TOKENS.sub('', s))


def wrap(text):
    """Greedy word wrap to WIDTH; returns (text with \\n breaks, line count)."""
    lines, cur = [], ''
    for word in text.split(' '):
        cand = f'{cur} {word}' if cur else word
        if cur and text_width(cand) > WIDTH:
            lines.append(cur)
            cur = word
        else:
            cur = cand
    lines.append(cur)
    return '\\n'.join(lines), len(lines)


def load_names():
    p = ROOT / 'glossary' / 'names.json'
    return json.loads(p.read_text(encoding='utf-8')) if p.exists() else {}


def set_text(langs, en, name):
    wrapped, nlines = wrap(en)
    for slot in langs:  # [name, text(, plain, plain)]; plain copies feed backlog search / speech
        slot[0] = name
        slot[1] = wrapped
        for i in range(2, len(slot)):
            slot[i] = en
    return nlines


def apply(stem, names):
    tr = json.loads((EN / f'{stem}.json').read_text(encoding='utf-8'))
    src = SRC / f'{stem}.txt.scn'
    psb = PSB(src.read_bytes())
    tree = psb.tree()
    done = missing = 0
    overflow = []
    for si, sc in enumerate(tree['scenes']):
        for ti, t in enumerate(sc.get('texts', [])):
            en = tr.get(f'{si}:t:{ti}')
            if not en:
                missing += 1
                continue
            disp = t[1] or t[0]
            name = names.get(disp, disp) if disp else None
            if set_text(t[2], en, name) > MAX_LINES:
                overflow.append(f'{si}:t:{ti}')
            done += 1
        for ci, c in enumerate(sc.get('selects', []) or []):
            en = tr.get(f'{si}:c:{ci}')
            if not en:
                missing += 1
                continue
            c['text'] = en
            for lang in c.get('language') or []:
                if lang:
                    for k in ('text', 'searchtext', 'speechtext'):
                        if k in lang:
                            lang[k] = en
            done += 1
    OUT.mkdir(exist_ok=True)
    (OUT / src.name).write_bytes(serialize(psb, tree))
    return done, missing, overflow


def main():
    names = load_names()
    stems = sys.argv[1:] or sorted(p.stem for p in EN.glob('*.json'))
    for stem in stems:
        done, missing, overflow = apply(stem, names)
        print(f'{stem}: {done} lines' + (f', {missing} untranslated' if missing else '') +
              (f', OVERFLOW (> {MAX_LINES} lines): {overflow}' if overflow else ''))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()

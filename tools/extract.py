"""Extract translatable text from dumped .scn files into _tl/text/<scene>.json.

Each line: {"k": key, "s": speaker (JP, display name), "jp": text, "cn": text}
Keys: "<scene>:t:<i>" for dialogue/narration, "<scene>:c:<i>" for choices.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from psb import PSB  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'dump' / 'out' / 'arc'
DST = ROOT / 'text'


RUBY = re.compile(r'\[[^\]]*\]')


def jp_plain(slot):
    """JP slot is [name, text(, plain, plain)]: use text, drop line breaks and [ruby] tags."""
    return RUBY.sub('', (slot[1] or '').replace('\\n', ''))


def extract(path: Path):
    p = PSB(path.read_bytes())
    r = p.tree()
    lines = []
    for si, sc in enumerate(r['scenes']):
        for ti, t in enumerate(sc.get('texts', [])):
            langs = t[2]
            lines.append({
                'k': f'{si}:t:{ti}',
                's': t[1] or t[0],
                'jp': jp_plain(langs[0]),
                'cn': (langs[1][1] or '') if len(langs) > 1 else '',
            })
        for ci, c in enumerate(sc.get('selects', []) or []):
            lang = c.get('language') or []
            lines.append({
                'k': f'{si}:c:{ci}',
                's': '[CHOICE]',
                'jp': c.get('text') or '',
                'cn': (lang[1] or {}).get('text') or '' if len(lang) > 1 else '',  # index = languageType
            })
    return lines


def main():
    DST.mkdir(exist_ok=True)
    total = chars = 0
    for f in sorted(SRC.glob('*.scn')):
        lines = extract(f)
        if not lines:
            continue
        stem = f.name[:-len('.txt.scn')]
        (DST / f'{stem}.json').write_text(
            json.dumps({'file': f.name, 'lines': lines}, ensure_ascii=False, indent=0), encoding='utf-8')
        total += len(lines)
        chars += sum(len(x['jp']) for x in lines)
    print(f'{total} lines, {chars} JP chars')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()

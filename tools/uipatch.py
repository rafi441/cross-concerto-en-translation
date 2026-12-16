"""Build translated UI script files into _tl/patch/ from the dumped originals.

Inputs:
  ui/system_en.json     {file: {jp string literal: english}}  (exact string-literal swaps)
  ui/flowchart_en.json  {"captions": {id: english}, "items": {jp: english}}  (optional)
  CODE_EDITS below      exact source edits for text scripts (layout tweaks for English)
Text scripts are written back as plain UTF-16LE (the engine reads unencrypted text);
compiled TJS2 scripts get their string table entries replaced.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from crawl import texts_of  # noqa: E402
from tjs2 import TJS2  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'dump' / 'out' / 'arc'
OUT = ROOT / 'patch'
NL = '\r\n'

CODE_EDITS = {
    'custom.tjs': [(
        # Backlog: render at the English message font size, keep the JP pixel width,
        # so lines pre-wrapped for the message window fit unchanged.
        "\t\twith (textRect) {\r\n\t\t\t//.w-=renderAutoIndent?_render.defaultFontSize:0; //[XXX]\r\n"
        "\t\t\t.w = _render.defaultFontSize * (27 + 2); // [XXX]\r\n\t\t}",
        NL.join([
            "\t\t// [TL] English backlog: message-window font size, JP pixel width",
            "\t\twith (_render) {",
            "\t\t\t.defaultFontSize = global.TL_FONT_SIZE;",
            "\t\t\t.defaultLineSpacing = global.TL_LINE_SPACING;",
            "\t\t\t.resetFont();",
            "\t\t\t.resetStyle();",
            "\t\t}",
            "\t\twith (textRect) {",
            "\t\t\t//.w-=renderAutoIndent?_render.defaultFontSize:0; //[XXX]",
            "\t\t\t.w = 39 * (27 + 2); // [TL] was _render.defaultFontSize * (27 + 2)",
            "\t\t}"])),
        (
        # Flowchart side panel & other drawLayerText users: word-wrap English with real font metrics.
        "\t\t\t\tif (elmov) (Dictionary.assign incontextof elm)(elmov, false);\r\n"
        "\t\t\t\tdrawTextKinsokuRect(layer, text, elm);",
        "\t\t\t\tif (elmov) (Dictionary.assign incontextof elm)(elmov, false);\r\n"
        "\t\t\t\tif (typeof global.TL_wordWrap != \"undefined\") text = global.TL_wordWrap(layer, text, elm.fontface, elm.fontheight, (elm.w - elm.x) * 0.95); // [TL]\r\n"
        "\t\t\t\tdrawTextKinsokuRect(layer, text, elm);")],
    'uichart.tjs': [(
        # Flowchart side panel synopsis ("chart.story" style: 源ノ角ゴシックB, 24px).
        "\tfunction drawSelectedCurrentText(lay, text) {\r\n\t\tCustomDrawLayerText(lay, text, \"chart.story\");",
        "\tfunction drawSelectedCurrentText(lay, text) {\r\n"
        "\t\tif (typeof global.TL_wordWrap != \"undefined\") text = global.TL_wordWrap(lay, text, FontFaceNormalizeMap[\"源ノ角ゴシックB\"], int(16*1.5), lay.width * 0.95); // [TL]\r\n"
        "\t\tCustomDrawLayerText(lay, text, \"chart.story\");")],
}



def tjs_quote(s, q='"'):
    return q + s.replace('\\', '\\\\').replace(q, '\\' + q).replace('\n', '\\n') + q


def patch_flowchart(src, fc):
    # Each caption becomes a single English line; the engine's drawTextKinsokuRect word-wraps
    # it (LanguageWordBreaks is on), so no manual line splitting is needed.
    a, b = src.index('\t"captions"'), src.index('\t"chain"')

    def cap(m):
        en = fc['captions'].get(m.group(1))
        if not en:
            return m.group(0)
        return f'"{m.group(1)}" => (const) [{NL}\t\t\t{tjs_quote(en)}{NL}\t\t]'

    caps = re.sub(r'"([^"]+)" => \(const\) \[(.*?)\]', cap, src[a:b], flags=re.S)
    src = src[:a] + caps + src[b:]
    i, j = src.index('\t"items"'), src.index('\t"routes"')
    items = src[i:j]
    for jp, en in fc.get('items', {}).items():
        if en:
            items = items.replace(tjs_quote(jp), tjs_quote(en))
    return src[:i] + items + src[j:]


def build(name, swaps, fc):
    raw = (SRC / name).read_bytes()
    if raw[:8] == b'TJS2100\0':
        t = TJS2(raw)
        hit = set()
        for i, s in enumerate(t.strings):
            if s in swaps:
                t.strings[i] = swaps[s]
                hit.add(s)
        (OUT / name).write_bytes(t.build())
        return set(swaps) - hit
    src = texts_of(SRC / name)[0]
    missing = set()
    for old, new in CODE_EDITS.get(name, []):
        if src.count(old) != 1:
            missing.add(f'<code edit {old[:40]!r}>')
        src = src.replace(old, new)
    for jp, en in swaps.items():
        found = False
        for q in ('"', "'"):
            lit = tjs_quote(jp, q)
            if lit in src:
                src = src.replace(lit, tjs_quote(en, q))
                found = True
        if not found:
            missing.add(jp)
    if name == 'scnchartdata.tjs' and fc:
        src = patch_flowchart(src, fc)
    (OUT / name).write_bytes(b'\xff\xfe' + src.encode('utf-16le'))
    return missing


def main():
    OUT.mkdir(exist_ok=True)
    system = json.loads((ROOT / 'ui' / 'system_en.json').read_text(encoding='utf-8'))
    fcp = ROOT / 'ui' / 'flowchart_en.json'
    fc = json.loads(fcp.read_text(encoding='utf-8')) if fcp.exists() else None
    files = set(system) | set(CODE_EDITS) | ({'scnchartdata.tjs'} if fc else set())
    for name in sorted(files):
        missing = build(name, system.get(name, {}), fc)
        print(f'{name}: ok' + (f'; NOT FOUND: {sorted(missing)}' if missing else ''))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()

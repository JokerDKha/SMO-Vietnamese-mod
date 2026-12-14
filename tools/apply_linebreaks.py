"""Apply the hand-checked Vietnamese line breaks in vi_linebreaks.txt to fix_vi_text output.

Format of vi_linebreaks.txt (token text from layout_io):
    @@ <Archive>/<file>.msbt|<label>
    <text with the new line breaks; '===' line = page break>

Only line breaks may differ from the text in the .msbt: from_text() refuses anything else,
so text, names and control tags always stay exactly as they were.
"""
import os, re, sys
from msbt import MSBT
from fix_vi_text import to_units, from_units
from layout_io import from_text

HERE = os.path.dirname(os.path.abspath(__file__))

def load(path=os.path.join(HERE, 'vi_linebreaks.txt')):
    eds = {}; key = None; buf = []
    for ln in open(path, encoding='utf-8').read().split('\n'):
        m = re.match(r'^@@ (\S+?)/(\S+?)\|(\S+)\s*$', ln)
        if m:
            if key: eds[key] = '\n'.join(buf).strip('\n')
            key = m.groups(); buf = []
        elif key: buf.append(ln)
    if key: eds[key] = '\n'.join(buf).strip('\n')
    return eds

def apply(fixed_dir, path=os.path.join(HERE, 'vi_linebreaks.txt')):
    eds = load(path); by_file = {}
    for (arc, name, lbl), t in eds.items(): by_file.setdefault((arc, name), {})[lbl] = t
    done = bad = 0
    for (arc, name), lbls in sorted(by_file.items()):
        fp = f'{fixed_dir}/{arc}/{name}'
        mv = MSBT(open(fp, 'rb').read()); texts = list(mv.texts)
        for lbl, t in lbls.items():
            if lbl not in mv.labels: bad += 1; print('  missing label', arc, name, lbl); continue
            idx = mv.labels[lbl]
            try: texts[idx] = from_units(from_text(t, to_units(texts[idx]))); done += 1
            except ValueError as e: bad += 1; print('  skipped', name, lbl, e)
        mv.set_texts(texts)
        open(fp, 'wb').write(mv.build())
    print(f'  line breaks applied: {done}, skipped: {bad}')
    return done, bad

if __name__ == '__main__':
    apply(sys.argv[1])

"""Readable text form of MSBT entries for hand-editing line breaks, and the strict checker that
applies the edits back: only line breaks may move, text and control tags stay byte-identical.

Tag tokens:  {c} colour on   {/c} colour off   {i} icon/button   {v} variable (name/number)
             {a} other zero-width control (animation, wait, size...)
A line '===' marks a page break (new dialogue page).
"""
import re
from fix_vi_text import to_units, from_units

def tok(x):
    g, t = x[1], x[2]
    if g == 0 and t == 3: return '{/c}' if x[3][8:10] == b'\xff\xff' else '{c}'
    if g in (6, 8, 9): return '{i}'
    if g in (2, 5): return '{v}'
    return '{a}'

def is_page(x): return x[0] == 't' and x[1] == 0 and x[2] == 4

def to_text(us):
    out = ''
    for x in us:
        if is_page(x): out += '\n===\n'
        elif x[0] == 't': out += tok(x)
        else: out += x[1]
    return out

TOKEN = re.compile(r'\{/?c\}|\{[iva]\}|\n===\n')

def from_text(txt, orig_us):
    """rebuild units from edited text; raises ValueError if anything but line breaks changed."""
    tags = [x for x in orig_us if x[0] == 't']
    out = []; ti = 0; pos = 0
    for m in TOKEN.finditer(txt):
        out += [('c', ch) for ch in txt[pos:m.start()]]
        if ti >= len(tags): raise ValueError('too many tags')
        t = tags[ti]; ti += 1
        want = '\n===\n' if is_page(t) else tok(t)
        if m.group() != want: raise ValueError(f'tag order changed: {m.group()!r} vs {want!r}')
        out.append(t); pos = m.end()
    out += [('c', ch) for ch in txt[pos:]]
    if ti != len(tags): raise ValueError('tags missing')
    def canon(us):
        s = ''.join(x[1] if x[0] == 'c' else '\x01' for x in us)
        return re.sub(r'[ \n]+', ' ', s)
    if canon(out) != canon(orig_us): raise ValueError('text changed (only line breaks may change)')
    return out

"""Port the Switch 1 Vietnamese translation (loose .msbt files) onto the Switch 2 Edition MessageData.

usage: python port_text.py <sw1_msbt_dir> <sw2_MessageData_dir> <out_MessageData_dir>
  sw1_msbt_dir        folder holding SystemMessage/, StageMessage/, LayoutMessage/ with translated .msbt
  sw2_MessageData_dir original Switch 2 Edition romfs/LocalizedData/USen/MessageData
"""
import sys, os, re
from msbt import MSBT
from sarc_repack import repack_sarc, files
from additional_vi import VI

def tags_of(b):
    u = [b[j] | (b[j+1] << 8) for j in range(0, len(b)-1, 2)]; i = 0; tags = []
    while i < len(u):
        if u[i] == 0x0E: n = 4+u[i+3]//2; tags.append(b[i*2:(i+n)*2]); i += n
        elif u[i] == 0x0F: tags.append(b[i*2:(i+3)*2]); i += 3
        else: i += 1
    return tags

def render(tmpl, tags):
    out = b''; pos = 0; used = set()
    for m in re.finditer(r'\{T(\d+)\}', tmpl):
        out += tmpl[pos:m.start()].encode('utf-16-le'); k = int(m.group(1)); out += tags[k]; used.add(k); pos = m.end()
    out += tmpl[pos:].encode('utf-16-le')
    assert used == set(range(len(tags))), (tmpl, len(tags))
    return out + b'\0\0'

def main(s1, sw2, out):
    os.makedirs(out, exist_ok=True)
    for arc in ['SystemMessage', 'StageMessage', 'LayoutMessage', 'AdditionalMessage']:
        src = f"{sw2}/{arc}.szs"
        if not os.path.exists(src): continue
        rep = {}; cnt = 0
        for name, data in files(src).items():
            m2 = MSBT(data); texts = list(m2.texts)
            if arc == 'AdditionalMessage':            # Switch 2 only: translated in additional_vi.py
                for lbl, idx in m2.labels.items():
                    if lbl in VI: texts[idx] = render(VI[lbl], tags_of(texts[idx])); cnt += 1
            else:
                l1 = MSBT(open(f"{s1}/{arc}/{name}", 'rb').read()).label_text()
                for lbl, idx in m2.labels.items():
                    if lbl in l1 and l1[lbl] != texts[idx]: texts[idx] = l1[lbl]; cnt += 1
            m2.set_texts(texts); rep[name] = m2.build()
        szs, _ = repack_sarc(src, rep)
        open(f"{out}/{arc}.szs", 'wb').write(szs)
        print(f'{arc:18s} files={len(rep)} lines={cnt}')

if __name__ == '__main__':
    main(*sys.argv[1:4])

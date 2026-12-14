import sys, struct, os, oead, numpy as np, cv2

from ffnt import Font, glyph_img, to_logical, from_logical, sheet_encode, sheet_decode
from msbt import MSBT

SHEET = 0x80000  # 1024x1024 BC4

def used_chars(msg_dir):
    used = set()
    for arc in ['SystemMessage', 'StageMessage', 'LayoutMessage', 'AdditionalMessage']:
        s = oead.Sarc(oead.yaz0.decompress(open(f"{msg_dir}/{arc}.szs", 'rb').read()))
        for f in s.get_files():
            for t in MSBT(bytes(f.data)).texts:
                u = [t[j] | (t[j+1] << 8) for j in range(0, len(t)-1, 2)]; i = 0
                while i < len(u):
                    if u[i] == 0x0E and i+3 < len(u): i += 4 + u[i+3]//2; continue
                    if u[i] == 0x0F: i += 3; continue
                    used.add(u[i]); i += 1
    return used

def bntx_blob(template_font, nlayers, sheets_bytes):
    """Original sw2 BNTX header + RLT, with only the layer-count dependent fields patched."""
    t = template_font
    tb = t.dataoff
    hdr = bytearray(t.d[tb:tb+0x1000])
    rlt_old = tb + 0x1000 + t.nsheets*SHEET
    rlt = bytearray(t.d[rlt_old:rlt_old+0x68])
    data_sz = nlayers*SHEET
    struct.pack_into('<I', hdr, 0x18, 0x1000 + data_sz)          # reloc table offset
    struct.pack_into('<I', hdr, 0x1c, 0x1000 + data_sz + 0x68)   # file size
    brti = hdr.find(b'BRTI')
    struct.pack_into('<I', hdr, brti+0x30, nlayers)              # array layers
    struct.pack_into('<I', hdr, brti+0x50, data_sz)              # image size
    brtd = hdr.find(b'BRTD')
    struct.pack_into('<I', hdr, brtd+8, data_sz + 0x10)          # BRTD block size
    struct.pack_into('<I', rlt, 4, 0x1000 + data_sz)
    struct.pack_into('<I', rlt, 0x34, data_sz + 0x10)
    assert len(sheets_bytes) == data_sz
    return bytes(hdr) + sheets_bytes + bytes(rlt)

def build_font(f1, f2, chars, sh1, sh2):
    """f1: Vietnamese sw1 font (glyph look + metrics), f2: original sw2 font (format template)."""
    chars = sorted(chars)
    per_line, lines = f1.rows, f1.cols
    per_sheet = per_line*lines
    nsheets = (len(chars) + per_sheet - 1)//per_sheet
    canvases = [np.zeros((f1.sh, f1.sw), np.uint8) for _ in range(nsheets)]
    widths = []
    s_ratio = f1.ascent / f2.ascent
    rescaled = 0
    for gi, c in enumerate(chars):
        if c in f1.cmap:
            g = f1.cmap[c]; im = glyph_img(f1, sh1, g); w = f1.widths[g]
        else:  # glyph only in the sw2 font (e.g. Japanese for the language menu): scale to sw1 metrics
            g = f2.cmap[c]; src = glyph_img(f2, sh2, g); l, gw, cw = f2.widths[g]
            nh = max(1, round(src.shape[0]*s_ratio)); nw = max(1, round(src.shape[1]*s_ratio))
            sc = cv2.resize(src, (nw, nh), interpolation=cv2.INTER_AREA)
            im = np.zeros((f1.ch, f1.cw), np.uint8)
            dy = round(f1.baseline - f2.baseline*s_ratio)
            ys, yd = max(0, -dy), max(0, dy); h = min(nh-ys, f1.ch-yd); ww = min(nw, f1.cw)
            im[yd:yd+h, :ww] = sc[ys:ys+h, :ww]
            w = (round(l*s_ratio), min(f1.cw, max(0, round(gw*s_ratio))), max(0, round(cw*s_ratio)))
            rescaled += 1
        widths.append(w)
        s = gi // per_sheet; r = gi % per_sheet
        x = (r % per_line)*(f1.cw+1) + 1; y = (r // per_line)*(f1.ch+1) + 1
        canvases[s][y:y+f1.ch, x:x+f1.cw] = im
    sheets_bytes = b''.join(sheet_encode(from_logical(cv), SHEET) for cv in canvases)
    bntx = bntx_blob(f2, nsheets, sheets_bytes)

    # ---- assemble BFFNT (block order/conventions identical to the sw2 originals)
    out = bytearray(f2.d[:0x14])
    finf_off = 0x14; tglp_off = 0x34
    tglp = bytearray(b'TGLP' + b'\0'*4)
    tglp += struct.pack('<BBBBIHHHHHHI', f1.cw, f1.ch, nsheets, f1.maxcw, len(bntx)//nsheets,
                        f1.baseline, f2.fmt, per_line, lines, f1.sw, f1.sh, 0x1000)
    tglp += b'\0'*(0x1000 - tglp_off - len(tglp)) + bntx
    struct.pack_into('<I', tglp, 4, len(tglp))
    cwdh_off = tglp_off + len(tglp)
    cwdh = bytearray(b'CWDH' + b'\0'*4 + struct.pack('<HHI', 0, len(chars)-1, 0))
    for l, gw, cw in widths: cwdh += struct.pack('<bBB', l, gw, cw)
    cwdh += b'\0'*((-len(cwdh)) % 4); struct.pack_into('<I', cwdh, 4, len(cwdh))
    # CMAP: direct blocks for long consecutive runs, one scan block for the rest
    runs = []; i = 0
    while i < len(chars):
        j = i
        while j+1 < len(chars) and chars[j+1] == chars[j]+1: j += 1
        runs.append((i, j)); i = j+1
    direct = [(a, b) for a, b in runs if b-a+1 >= 16]
    scan = [k for a, b in runs if b-a+1 < 16 for k in range(a, b+1)]
    cmaps = []
    for a, b in direct:
        cmaps.append((chars[a], chars[b], 0, struct.pack('<HH', a, 0)))
    if scan:
        body = struct.pack('<HH', len(scan), 0) + b''.join(struct.pack('<IHH', chars[k], k, 0) for k in scan)
        cmaps.append((0, 0xFFFF, 2, body))
    cmap_off = cwdh_off + len(cwdh)
    cm = bytearray(); offs = []
    for cb, ce, meth, body in cmaps:
        offs.append(cmap_off + len(cm))
        blk = bytearray(b'CMAP' + b'\0'*4 + struct.pack('<IIHHI', cb, ce, meth, 0, 0) + body)
        blk += b'\0'*((-len(blk)) % 4); struct.pack_into('<I', blk, 4, len(blk)); cm += blk
    for k in range(len(offs)-1):
        struct.pack_into('<I', cm, offs[k]-cmap_off+20, offs[k+1]+8)
    alt_code = [c for c, g in f1.cmap.items() if g == f1.altidx][0]
    finf = bytearray(b'FINF' + struct.pack('<I', 0x20) +
        struct.pack('<BBBBHHbBBB', f1.ftype, f1.height, f1.width, f1.ascent, f1.linefeed,
                    chars.index(alt_code), f1.dleft, f1.dglyph, f1.dchar, f1.enc) +
        struct.pack('<III', tglp_off+8, cwdh_off+8, cmap_off+8))
    out += finf + tglp + cwdh + cm
    struct.pack_into('<I', out, 0x0C, len(out))
    struct.pack_into('<H', out, 0x10, 3 + len(cmaps))
    return bytes(out), nsheets, rescaled

USAGE = """Rebuild HeadFont72 / MessageFont38 / TitleFont60 in the Switch 2 Edition font format
(original sw2 BNTX header: version 4.0.0, BRTI flags 1), using the Vietnamese glyphs of the Switch 1 mod.

usage: python build_fonts.py <sw1_FontData.szs> <sw2_FontData.szs> <translated_MessageData_dir> <out_FontData.szs>
"""
from sarc_repack import repack_sarc, files

def main(sw1_font, sw2_font, msg_dir, out_path):
    used = used_chars(msg_dir)
    f1s, f2s = files(sw1_font), files(sw2_font)
    rep = {}
    for n in ['HeadFont72', 'MessageFont38', 'TitleFont60']:
        f1 = Font(f1s[n + '.bffnt']); f2 = Font(f2s[n + '.bffnt'])
        alt = [k for k, g in f1.cmap.items() if g == f1.altidx][0]
        chars = {c for c in used if c in f1.cmap} | set(f2.cmap) | {c for c in f1.cmap if c in (0, 2, 13, alt)}
        data, ns, resc = build_font(f1, f2, chars, f1.sheets(), f2.sheets())
        rep[n + '.bffnt'] = data
        print(f'{n}: glyphs={len(chars)} sheets={ns} size={len(data)}')
    szs, _ = repack_sarc(sw2_font, rep)
    open(out_path, 'wb').write(szs)

if __name__ == '__main__':
    if len(sys.argv) < 5: sys.exit(USAGE)
    main(*sys.argv[1:5])


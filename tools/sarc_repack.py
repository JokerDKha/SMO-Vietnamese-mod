"""Rebuild a Yaz0-compressed SARC (.szs), keeping the original file order, name hashes and alignment."""
import struct, oead

def repack_sarc(orig_szs, replace):
    d = open(orig_szs, 'rb').read(); align = struct.unpack('>I', d[8:12])[0]
    raw = bytearray(oead.yaz0.decompress(d))
    assert raw[:4] == b'SARC' and raw[6:8] == b'\xff\xfe'
    dstart = struct.unpack('<I', raw[0xC:0x10])[0]
    sfat = 0x14; assert raw[sfat:sfat+4] == b'SFAT'
    n = struct.unpack('<H', raw[sfat+6:sfat+8])[0]
    ents = []
    for i in range(n):
        e = sfat+0xC+i*16; h, attr, s, en = struct.unpack('<IIII', raw[e:e+16]); ents.append([e, attr, s, en])
    sfnt = sfat+0xC+n*16
    def name(attr):
        p = sfnt+8+(attr & 0xFFFF)*4; return bytes(raw[p:raw.index(b'\0', p)]).decode()
    datas = {}
    for e, attr, s, en in ents:
        nm = name(attr); datas[nm] = replace.get(nm, bytes(raw[dstart+s:dstart+en]))
    a = 1 << 20
    while any(s % a for _, _, s, _ in ents): a //= 2
    out = bytearray(raw[:dstart]); blob = bytearray()
    for idx in sorted(range(n), key=lambda i: ents[i][2]):
        e, attr, _, _ = ents[idx]; data = datas[name(attr)]
        blob += b'\0'*((-len(blob)) % a); s = len(blob); blob += data
        struct.pack_into('<II', out, e+8, s, s+len(data))
    out += blob; struct.pack_into('<I', out, 8, len(out))
    return bytes(oead.yaz0.compress(bytes(out), data_alignment=align, level=9)), bytes(out)

def files(szs):
    s = oead.Sarc(oead.yaz0.decompress(open(szs, 'rb').read()))
    return {f.name: bytes(f.data) for f in s.get_files()}

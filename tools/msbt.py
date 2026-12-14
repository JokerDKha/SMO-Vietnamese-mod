import struct

def align16(n): return (n + 15) & ~15

class MSBT:
    def __init__(self, data):
        self.raw = data
        assert data[:8] == b'MsgStdBn', data[:8]
        bom = data[8:10]
        self.e = '<' if bom == b'\xff\xfe' else '>'
        e = self.e
        self.header = bytearray(data[:0x20])
        self.encoding = data[0xC]
        self.version = data[0xD]
        nsec = struct.unpack(e+'H', data[0xE:0x10])[0]
        self.sections = []  # list of [magic, bytes]
        off = 0x20
        for _ in range(nsec):
            magic = data[off:off+4]
            size = struct.unpack(e+'I', data[off+4:off+8])[0]
            body = data[off+0x10:off+0x10+size]
            self.sections.append([magic, bytes(body)])
            off = align16(off + 0x10 + size)
        self.labels = self._parse_lbl()
        self.texts = self._parse_txt()

    def sec(self, m):
        for s in self.sections:
            if s[0] == m: return s
        return None

    def _parse_lbl(self):
        e = self.e; b = self.sec(b'LBL1')[1]
        n = struct.unpack(e+'I', b[:4])[0]
        out = {}
        for i in range(n):
            cnt, off = struct.unpack(e+'II', b[4+i*8:12+i*8])
            p = off
            for _ in range(cnt):
                l = b[p]; name = b[p+1:p+1+l].decode('ascii')
                idx = struct.unpack(e+'I', b[p+1+l:p+5+l])[0]
                out[name] = idx; p += 5 + l
        self.lbl_buckets = n
        self.lbl_order = None
        return out

    def _parse_txt(self):
        e = self.e; b = self.sec(b'TXT2')[1]
        n = struct.unpack(e+'I', b[:4])[0]
        offs = [struct.unpack(e+'I', b[4+i*4:8+i*4])[0] for i in range(n)] + [len(b)]
        return [bytes(b[offs[i]:offs[i+1]]) for i in range(n)]

    def label_text(self):
        return {k: self.texts[v] for k, v in self.labels.items()}

    def set_texts(self, texts):
        e = self.e
        n = len(texts)
        out = bytearray(struct.pack(e+'I', n))
        off = 4 + 4*n
        table = bytearray(); blob = bytearray()
        for t in texts:
            table += struct.pack(e+'I', off + len(blob)); blob += t
        out += table + blob
        self.sec(b'TXT2')[1] = bytes(out)
        self.texts = list(texts)

    def build(self):
        e = self.e
        out = bytearray(self.header)
        for magic, body in self.sections:
            h = bytearray(magic + struct.pack(e+'I', len(body)) + b'\0'*8)
            out += h + body
            pad = align16(len(out)) - len(out)
            out += b'\xab' * pad
        struct.pack_into(e+'I', out, 0x12, len(out))
        return bytes(out)

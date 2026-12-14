import struct, numpy as np

def gob_offsets(width_bytes, height_rows, bh):
    """byte offset in swizzled buffer for each (row, byte) of a linear image (Tegra X1 block linear)."""
    y = np.arange(height_rows)[:, None]; x = np.arange(width_bytes)[None, :]
    gobs_x = (width_bytes + 63) // 64
    off = (y // (8*bh)) * gobs_x * 512 * bh + (x // 64) * 512 * bh + ((y % (8*bh)) // 8) * 512 \
        + ((x % 64) // 32) * 256 + ((y % 8) // 2) * 64 + ((x % 32) // 16) * 32 + (y % 2) * 16 + (x % 16)
    return off

def block_height(h_blocks):
    bh = 16
    while bh > 1 and h_blocks <= (bh // 2) * 8: bh //= 2
    return bh

def bc4_decode(blocks):  # blocks: (N,8) uint8 -> (N,4,4) uint8
    r0 = blocks[:, 0].astype(np.int32); r1 = blocks[:, 1].astype(np.int32)
    bits = np.zeros(len(blocks), dtype=np.uint64)
    for i in range(6): bits |= blocks[:, 2+i].astype(np.uint64) << np.uint64(8*i)
    idx = np.stack([((bits >> np.uint64(3*k)) & np.uint64(7)).astype(np.int32) for k in range(16)], 1)
    pal = np.zeros((len(blocks), 8), np.int32); pal[:, 0] = r0; pal[:, 1] = r1
    gt = r0 > r1
    for i in range(1, 7):
        pal[:, 1+i] = np.where(gt, ((7-i)*r0 + i*r1)//7, 0)
    for i in range(1, 5):
        pal[:, 1+i] = np.where(gt, pal[:, 1+i], ((5-i)*r0 + i*r1)//5)
    pal[:, 6] = np.where(gt, pal[:, 6], 0); pal[:, 7] = np.where(gt, pal[:, 7], 255)
    return np.take_along_axis(pal, idx, 1).reshape(-1, 4, 4).astype(np.uint8)

def bc4_encode(img):  # img (H,W) uint8 -> (H/4*W/4, 8) uint8, range-fit 8-level mode
    H, W = img.shape
    b = img.reshape(H//4, 4, W//4, 4).transpose(0, 2, 1, 3).reshape(-1, 16).astype(np.int32)
    mx = b.max(1); mn = b.min(1)
    flat = mx == mn
    r0 = mx.copy(); r1 = mn.copy()
    r0[flat & (mx < 255)] = mx[flat & (mx < 255)] + 1  # keep r0>r1
    r1[flat & (mx == 255)] = 254
    pal = np.zeros((len(b), 8), np.int32); pal[:, 0] = r0; pal[:, 1] = r1
    for i in range(1, 7): pal[:, 1+i] = ((7-i)*r0 + i*r1)//7
    d = np.abs(b[:, :, None] - pal[:, None, :]); idx = d.argmin(2).astype(np.uint64)
    bits = np.zeros(len(b), np.uint64)
    for k in range(16): bits |= idx[:, k] << np.uint64(3*k)
    out = np.zeros((len(b), 8), np.uint8); out[:, 0] = r0; out[:, 1] = r1
    for i in range(6): out[:, 2+i] = ((bits >> np.uint64(8*i)) & np.uint64(0xFF)).astype(np.uint8)
    return out

def sheet_decode(raw, w, h):
    wb, hb = w//4, h//4; bh = block_height(hb)
    off = gob_offsets(wb*8, hb, bh)
    lin = np.frombuffer(raw, np.uint8)[off.ravel()].reshape(hb, wb, 8)
    px = bc4_decode(lin.reshape(-1, 8)).reshape(hb, wb, 4, 4).transpose(0, 2, 1, 3).reshape(h, w)
    return px

def sheet_encode(img, size):
    h, w = img.shape; wb, hb = w//4, h//4; bh = block_height(hb)
    blocks = bc4_encode(img).reshape(hb, wb*8)
    off = gob_offsets(wb*8, hb, bh)
    out = np.zeros(size, np.uint8); out[off.ravel()] = blocks.ravel()
    return out.tobytes()

class Font:
    def __init__(self, data):
        self.d = bytearray(data)
        d = self.d
        assert d[:4] == b'FFNT'
        self.hs = struct.unpack('<H', d[6:8])[0]
        off = self.hs; self.blocks = []
        nblk = struct.unpack('<H', d[16:18])[0]
        for _ in range(nblk):
            m = bytes(d[off:off+4]); sz = struct.unpack('<I', d[off+4:off+8])[0]
            self.blocks.append((m, off, sz)); off += sz
        f = self.blk(b'FINF')
        (self.ftype, self.height, self.width, self.ascent, self.linefeed, self.altidx,
         self.dleft, self.dglyph, self.dchar, self.enc) = struct.unpack('<BBBBHHbBBB', d[f+8:f+20])
        t = self.blk(b'TGLP')
        (self.cw, self.ch, self.nsheets, self.maxcw, self.sheetsize, self.baseline, self.fmt,
         self.rows, self.cols, self.sw, self.sh, self.dataoff) = struct.unpack('<BBBBIHHHHHHI', d[t+8:t+32])
        # widths
        self.widths = []
        for m, o, s in self.blocks:
            if m == b'CWDH':
                a, b_ = struct.unpack('<HH', d[o+8:o+12])
                for i in range(b_-a+1):
                    self.widths.append(struct.unpack('<bBB', d[o+16+i*3:o+19+i*3]))
        self.cmap = {}
        for m, o, s in self.blocks:
            if m != b'CMAP': continue
            cb, ce, meth = struct.unpack('<IIH', d[o+8:o+18]); body = o+24
            if meth == 0:
                g0 = struct.unpack('<H', d[body:body+2])[0]
                for c in range(cb, ce+1): self.cmap[c] = g0 + c - cb
            elif meth == 1:
                for i in range(ce-cb+1):
                    g = struct.unpack('<H', d[body+i*2:body+i*2+2])[0]
                    if g != 0xFFFF: self.cmap[cb+i] = g
            else:
                n = struct.unpack('<H', d[body:body+2])[0]; q = body+4
                for i in range(n):
                    c, g = struct.unpack('<IH', d[q:q+6]); q += 8; self.cmap[c] = g
    def blk(self, m):
        for mm, o, s in self.blocks:
            if mm == m: return o
    def sheets(self):
        out = []
        for i in range(self.nsheets):
            # real per-sheet texture size = w*h/2 for BC4
            ts = self.sw*self.sh//2
            base = self.dataoff + 0x1000   # BNTX header, texture data at +0x1000
            raw = bytes(self.d[base + i*ts: base + (i+1)*ts])
            out.append(sheet_decode(raw, self.sw, self.sh))
        return out
    def glyph_rect(self, g):
        per = self.rows*self.cols; s = g // per; r = g % per
        col = r % self.rows; row = r // self.rows   # 'rows' field = glyphs per line
        x = col*(self.cw+1) + 1; y = row*(self.ch+1) + 1
        return s, x, y

def to_logical(px):
    return px[::-1].copy()   # sheets are stored upside down

def from_logical(img):
    return img[::-1].copy()

def glyph_img(font, sheets, g):
    s, x, y = font.glyph_rect(g)
    return to_logical(sheets[s])[y:y+font.ch, x:x+font.cw]

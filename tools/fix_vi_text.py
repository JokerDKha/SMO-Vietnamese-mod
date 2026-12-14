"""Clean up the Switch 1 Vietnamese MSBT files before packing them.

  1. repair control tags damaged by the old translation tool
     (colour-reset tags that swallowed text, translated tag parameters, truncated end tags)
  2. re-break lines in Vietnamese style: same number of lines per text box, balanced widths
     measured with the real font, no break inside a compound word / game term, no orphan
     particle or lone word at the start/end of a line, breaks preferred after punctuation
     and before conjunctions.

usage: python fix_vi_text.py <sw1_msbt_dir> <english_MessageData_dir> <sw1_FontData.szs> <out_msbt_dir>
"""
import os, re, sys, struct, warnings
warnings.filterwarnings('ignore')
from msbt import MSBT
from sarc_repack import files
from ffnt import Font
from vi_fixes import MANUAL

DIAG = dict(extra_line=0, blocks=0, bad_before=0, bad_after=0, lone_before=0, lone_after=0)
ARCS = ['SystemMessage', 'StageMessage', 'LayoutMessage']
SKIP_FILES = {'StaffRoll.msbt', 'CollectBgmList.msbt', 'LanguageSetting.msbt', 'E3.msbt', 'E3TitleMenu.msbt'}

# ----------------------------------------------------------------------------- units
def to_units(b):
    """[('c', ch)] for text, [('t', grp, typ, raw_bytes)] for control tags."""
    u = list(struct.unpack('<%dH' % (len(b)//2), b)); i = 0; out = []
    while i < len(u):
        c = u[i]
        if c == 0x0E and i+3 < len(u):
            n = 4 + u[i+3]//2; out.append(('t', u[i+1], u[i+2], b[i*2:(i+n)*2])); i += n
        elif c == 0x0F and i+2 < len(u):
            out.append(('t', -1, u[i+1], b[i*2:(i+3)*2])); i += 3
        elif c == 0: i += 1
        else: out.append(('c', chr(c))); i += 1
    return out

def from_units(us):
    out = bytearray()
    for x in us:
        out += x[1].encode('utf-16-le') if x[0] == 'c' else x[3]
    return bytes(out) + b'\0\0'

# ----------------------------------------------------------------------------- tag repair
def fix_color_tags(b):
    u = list(struct.unpack('<%dH' % (len(b)//2), b)); out = []; i = 0; n = 0
    while i < len(u):
        c = u[i]
        if c == 0x0E and i+3 < len(u):
            grp, typ, ln = u[i+1], u[i+2], u[i+3]
            if grp == 0 and typ == 3 and not (ln == 2 and i+4 < len(u) and u[i+4] in (1, 0xFFFF)):
                if ln == 2:                                   # 'ffff' overwritten by one character
                    ch = u[i+4]; out += [0x0E, 0, 3, 2, 0xFFFF] + ([ch] if ch else []); i += 5; n += 1; continue
                j = i+3                                       # text typed between header and '02 00 ff ff'
                while j+1 < len(u) and not (u[j] == 2 and u[j+1] in (0xFFFF, 1)) and u[j] != 0x0E: j += 1
                if j+1 < len(u) and u[j] == 2:
                    out += [0x0E, 0, 3, 2, u[j+1]] + u[i+3:j]; i = j+2; n += 1; continue
            k = 4 + ln//2; out += u[i:i+k]; i += k; continue
        if c == 0x0F and i+2 < len(u): out += u[i:i+3]; i += 3; continue
        out.append(c); i += 1
    return struct.pack('<%dH' % len(out), *out), n

def render_template(tmpl, en_tags):
    out = []; pos = 0
    for m in re.finditer(r'\{T(\d+)\}', tmpl):
        out += [('c', ch) for ch in tmpl[pos:m.start()]]; out.append(en_tags[int(m.group(1))]); pos = m.end()
    out += [('c', ch) for ch in tmpl[pos:]]
    return out

def repair(key, vi, en):
    """returns (units, list_of_fix_kinds)"""
    fixes = []
    en_u = to_units(en); en_tags = [x for x in en_u if x[0] == 't']
    if key in MANUAL:
        return render_template(MANUAL[key], en_tags), ['manual']
    b, n = fix_color_tags(vi)
    if n: fixes.append('color')
    u = to_units(b)
    if len(u) >= 2 and u[-2:] == [('c', '\x0e'), ('c', '\x03')]:     # truncated end tag
        u = u[:-2]; fixes.append('truncated')
    # end-of-message tags (balloon / wait) that the translation dropped
    tail = []
    for x in reversed(en_u):
        if x[0] == 't' and x[1] in (1, 3): tail.insert(0, x)
        else: break
    from collections import Counter
    have = Counter(x[3] for x in u if x[0] == 't'); need = Counter(x[3] for x in en_u if x[0] == 't')
    missing = []
    for x in tail:
        if have[x[3]] < need[x[3]]: missing.append(x); have[x[3]] += 1
    if missing: u += missing; fixes.append('endtag')
    return u, fixes

def is_color(x, on=None):
    if not (x[0] == 't' and x[1] == 0 and x[2] == 3): return False
    if on is None: return True
    return (x[3][8:10] != b'\xff\xff') == on

def normalize(u):
    """whitespace / junk clean-up that needs no judgement"""
    u = [x for x in u if x != ('c', '\uffff')]
    out = []
    for k, x in enumerate(u):
        prev = out[-1] if out else None
        if x[0] == 'c' and x[1] == ' ' and prev == ('c', ' '): continue          # double spaces
        if x[0] == 'c' and x[1] in '!?,;' and prev == ('c', ' ') and len(out) > 1 and out[-2][0] == 'c' and out[-2][1].isalnum():
            out.pop()                                                            # 'quác ?!' -> 'quác?!'
        if x[0] == 'c' and x[1] == '\n' and prev == ('c', ' '): out.pop()      # space before line break
        if x[0] == 'c' and x[1] == ' ' and prev == ('c', '\n'): continue       # space after line break
        if is_color(x, True) and prev and prev[0] == 'c' and prev[1].isalpha(): out.append(('c', ' '))
        if prev and is_color(prev, False) and x[0] == 'c' and x[1].isalpha() and len(out) > 1 \
           and out[-2][0] == 'c' and out[-2][1].isalpha(): out.append(('c', ' '))
        out.append(x)
    return out

# ----------------------------------------------------------------------------- reflow
NO_BREAK_AFTER = set('''một các những mỗi mọi từng cái con chiếc của cho với tại ở trong ngoài trên dưới từ đến
tới về bằng như rất quá hãy đừng chớ mấy vài'''.split())
WEAK_NO_BREAK_AFTER = set('''không chưa chẳng đã đang sẽ vẫn cũng đều bị được phải muốn cần định sắp vừa mới hơi khá
thêm là thật'''.split())
PRONOUN_HEADS = set('bạn tôi ta cậu anh chị em ngươi hắn họ chúng bọn nó mình tớ'.split())
CONJ = set('và nhưng thì mà nên vì nếu khi để rồi hay hoặc còn song tuy dù bởi giờ thế'.split())
PARTICLES = set('nhé nha nhỉ à ạ ư hả hở chứ đấy đâu thôi vậy nhá cơ kìa nè đó luôn nữa rồi này ha hen nhen ơi'.split())
COMPOUNDS = set(tuple(x.split()) for x in '''ống nước|diễn ra|thử sức|trở về|trở lại|quay lại|quay về|đi lại|tìm thấy|nhìn thấy|trông thấy|bắt gặp
bao giờ|lúc nào|thế nào|như thế|như vậy|tại sao|vì sao|bởi vì|cho nên|tuy nhiên|nhưng mà|vì vậy|vậy nên|ngay cả|tất cả
mọi người|một chút|chút xíu|một lát|đằng kia|đằng ấy|đằng đó|ở đây|ở đó|ở kia|bên trong|bên ngoài|phía trên|phía dưới
phía trước|phía sau|xin chào|cảm ơn|xin lỗi|tạm biệt|chào mừng|bồ tèo|anh bạn|người anh em|cậu bé|cô bé|chúng tôi
chúng ta|chúng mình|bọn ta|bọn tôi|bọn mình|các bạn|mọi thứ|mọi nơi|đồng xu|thế giới|vương quốc|mặt trăng|năng lượng
mặt trời|lâu đài|thị trấn|thành phố|cửa hàng|trò chơi|bong bóng|kỷ lục|phần thưởng|nhân vật|điều khiển|tay cầm|chế độ
hai người|một người|người chơi|có thể|không thể|được rồi|thôi nào|đi nào|nhanh lên|cố lên|tiếp tục|bắt đầu|kết thúc
ngay lập tức|lập tức|cùng nhau|với nhau|lẫn nhau|một mình|hơi thở|đám cưới|chú rể|cô dâu|tiệc cưới|du khách|hành tinh
khủng long|con người|bản thân|tự nhiên|đột nhiên|bỗng nhiên|hình như|có lẽ|chắc chắn|thật sự|thực sự|quả thật|đúng rồi
trang phục|bộ đồ|chiếc mũ|cái mũ|vật phẩm|món quà|kho báu|bí mật|bí ẩn|nguy hiểm|cẩn thận|an toàn|hạnh phúc|vui vẻ
lễ hội|ban nhạc|nhạc sĩ|âm nhạc|bài hát|thị trưởng|công chúa|hoàng tử|nhà vua|ông chú|chú ấy|cô ấy|anh ấy|ông ấy|bà ấy
mũ khí cầu|tàu Odyssey|chỉ cần|a hèm|người tuyết|người tuyết siêu thanh|tầng trên|tầng dưới|trái tim|phía trên kia|mãi mãi|bất kỳ|bất cứ|hành trình|thương hiệu|nhà du hành|tông xuyệt tông|xu tím|đa mặt trăng|mảnh mặt trăng|tiền sử'''.replace('\n','|').split('|'))
TERMS = [tuple(x.split()) for x in '''mặt trăng năng lượng|đa mặt trăng|mảnh mặt trăng|đồng xu tím|xu tím|thế giới bong bóng
vương quốc mũ|vương quốc thác nước|vương quốc cát|vương quốc hồ|vương quốc rừng|vương quốc mây|vương quốc đổ nát
vương quốc dị giới|vương quốc mặt trăng|vương quốc nấm|vương quốc tuyết|vương quốc biển|vương quốc ẩm thực
vương quốc đô thị|vương quốc bánh|vương quốc thất lạc|vương quốc bowser|lâu đài của bowser|công chúa peach'''.replace('\n','|').split('|')]
LIST_START = re.compile(r'^\s*([・•\-–\*]|\d+[\.\)]|\(\d+\)|[A-Z]\))')
PUNCT_END = re.compile(r'[\.\!\?…]+["”\)]?$')
PUNCT_MID = re.compile(r'[,;:—–\-]$')

_tok = None
def compound_links(words_plain):
    """bool per boundary: True if pyvi joins word i and i+1 into one compound word."""
    global _tok
    if _tok is None:
        from pyvi import ViTokenizer; _tok = ViTokenizer
    sylls = []          # (word index) for each alphabetic syllable
    cores = []
    for wi, w in enumerate(words_plain):
        core = re.sub(r'[^\w]', '', w)
        cores.append(core)
    text = ' '.join(c if c else '§' for c in cores)
    toks = _tok.tokenize(text).split()
    links = [False]*max(0, len(words_plain)-1)
    flat = []
    for t in toks:
        parts = t.split('_')
        for pi, p in enumerate(parts): flat.append((p, pi < len(parts)-1))
    # align flat syllables with cores sequentially
    fi = 0
    for wi, c in enumerate(cores):
        if not c: continue
        while fi < len(flat) and flat[fi][0] != c and flat[fi][0] not in c: fi += 1
        if fi >= len(flat): break
        if flat[fi][1] and wi < len(links): links[wi] = True
        fi += 1
    low = [re.sub(r'[^\w]', '', w).lower() for w in words_plain]
    for k in range(len(low)-1):
        for L in (2, 3, 4):
            for st in range(max(0, k-L+2), k+1):
                if st+L <= len(low) and tuple(low[st:st+L]) in COMPOUNDS and st <= k < st+L-1:
                    links[k] = True
    return links

def term_links(words_plain):
    low = [re.sub(r'[^\w]', '', w).lower() for w in words_plain]
    links = [False]*max(0, len(low)-1)
    for t in TERMS:
        L = len(t)
        for st in range(len(low)-L+1):
            if tuple(low[st:st+L]) == t:
                ok = all(not re.search(r'[\.\!\?,;:]$', words_plain[st+q]) for q in range(L-1))
                if ok:
                    for q in range(st, st+L-1): links[q] = True
    return links

class Measurer:
    def __init__(self, font):
        self.f = font; self.em = font.height
    def ch(self, c):
        g = self.f.cmap.get(ord(c))
        return self.f.widths[g][2] if g is not None else self.f.dchar
    def tag(self, x):
        g = x[1]
        if g in (6, 8, 9): return self.em            # icons / buttons
        if g in (2, 5): return self.em*4             # number / name variables
        return 0
    def units(self, us):
        return sum(self.ch(x[1]) if x[0] == 'c' else self.tag(x) for x in us)

def split_pages(us):
    pages = [[]]; seps = []
    for x in us:
        if x[0] == 't' and x[1] == 0 and x[2] == 4: seps.append(x); pages.append([])
        else: pages[-1].append(x)
    return pages, seps

def line_widths(us, m):
    w = [0];
    for x in us:
        if x[0] == 't' and x[1] == 0 and x[2] == 4: w.append(0); continue
        if x == ('c', '\n'): w.append(0); continue
        w[-1] += m.ch(x[1]) if x[0] == 'c' else m.tag(x)
    return w

def plain(us):
    return ''.join(x[1] if x[0] == 'c' else '\u0001' for x in us)

def reflow_block(us, m, soft_limit, hard_limit, max_lines=0):
    """us: units of a block with soft '\n'. returns new units (same number of lines)."""
    n = sum(1 for x in us if x == ('c', '\n')) + 1
    if n < 2: return us
    # words: runs of non-space units; whitespace runs between them
    words = []; cur = []; lead = []; i = 0
    while i < len(us) and us[i][0] == 'c' and us[i][1] in ' \n': lead.append(us[i]); i += 1
    trail = []
    j = len(us)
    while j > i and us[j-1][0] == 'c' and us[j-1][1] in ' \n': j -= 1
    trail = [x for x in us[j:] if x != ('c', '\n')]
    for x in us[i:j]:
        if x[0] == 'c' and x[1] in ' \n':
            if cur: words.append(cur); cur = []
        else: cur.append(x)
    if cur: words.append(cur)
    lead = [x for x in lead if x != ('c', '\n')]
    W = len(words)
    if W < n: return us
    wp = [plain(w) for w in words]
    ww = [m.units(w) for w in words]
    sp = m.ch(' ')
    links = compound_links([p.replace('\u0001', '') for p in wp])
    tlinks = term_links([p.replace('\u0001', '') for p in wp])
    # original soft-break positions (break after word k)
    orig = set(); nw = 0; in_word = False; run_nl = False
    for x in us[i:j]:
        if x[0] == 'c' and x[1] in ' \n':
            if in_word: nw += 1; in_word = False; run_nl = False
            if x[1] == '\n': run_nl = True; orig.add(nw-1)
        else:
            in_word = True
    orig = {k for k in orig if 0 <= k < W-1}
    # colour spans
    in_color = [False]*W; on = False
    for k, w in enumerate(words):
        start_on = on
        for x in w:
            if x[0] == 't' and x[1] == 0 and x[2] == 3: on = (x[3][8:10] != b'\xff\xff')
        in_color[k] = start_on and on          # word lies inside a coloured span
    def text_of(k): return re.sub('\u0001', '', wp[k])
    # penalty for a break between word k and k+1
    bp = []
    for k in range(W-1):
        a = text_of(k); b = text_of(k+1); al = a.lower(); bl = b.lower()
        p = 0.0
        endp = bool(re.search(r'[^\w\u0001]$', a))
        if links[k] and not endp: p += 45
        if tlinks[k]: p += 45
        if in_color[k+1] or (in_color[k] and not PUNCT_END.search(a)): p += 30
        if a[:1].isupper() and b[:1].isupper() and not endp and len(a) > 1 and k > 0: p += 12
        core_a = re.sub(r'[^\w]', '', al)
        ends_compound = k > 0 and (links[k-1] or tlinks[k-1])
        if core_a in NO_BREAK_AFTER and not endp and not ends_compound: p += 12
        elif core_a in WEAK_NO_BREAK_AFTER and not endp: p += 6
        elif core_a in PRONOUN_HEADS and not endp: p += 3
        core_b = re.sub(r'[^\w]', '', bl)
        if not core_b and not wp[k+1].startswith(('—', '-', '–', '\u0001')): p += 100   # punctuation at line start
        elif core_b in PARTICLES and (re.search(r'[^\w]$', b) or k+1 == W-1): p += 30
        if words[k][-1][0] == 't' and words[k][-1][1] in (6, 8, 9): p += 30       # icon must stay with its noun
        if PUNCT_END.search(a): p -= 15
        elif PUNCT_MID.search(a): p -= 8
        if core_b in CONJ and not endp: p -= 4
        bp.append(p)
    # minimal change: leave the block alone unless one of its breaks is bad
    def line_lens(cutset):
        res = []; a0 = 0
        for c in sorted(cutset) + [W-1]:
            res.append(sum(ww[a0:c+1]) + sp*(c-a0)); a0 = c+1
        return res
    olens = line_lens(orig)
    bad = any(bp[k] >= 12 for k in orig) or any(l > soft_limit*1.06 for l in olens)
    starts = [0] + [k+1 for k in sorted(orig)]; ends = [k+1 for k in sorted(orig)] + [W]
    if any(e - s0 == 1 for s0, e in zip(starts, ends)) and W > n: bad = True
    DIAG['blocks'] += 1; DIAG['bad_before'] += sum(1 for k in orig if bp[k] >= 12)
    DIAG['lone_before'] += sum(1 for s0, e in zip(starts, ends) if e - s0 == 1 and W > n)
    if not bad:
        out = list(lead)
        for k, w in enumerate(words):
            if k: out.append(('c', '\n') if (k-1) in orig else ('c', ' '))
            out += w
        return out + trail
    def solve(n):
        total = sum(ww) + sp*(W-1)
        avg = total / n
        INF = float('inf')
        def lw(a, b): return sum(ww[a:b]) + sp*(b-a-1)
        dp = [[INF]*(W+1) for _ in range(n+1)]; bk = [[-1]*(W+1) for _ in range(n+1)]
        dp[0][0] = 0
        for k in range(1, n+1):
            for j in range(k, W - (n-k) + 1):
                for i in range(k-1, j):
                    if dp[k-1][i] == INF: continue
                    w = lw(i, j)
                    if w > hard_limit: continue
                    d = (w - avg) / avg
                    c = d*d*25 if (k < n or w > avg) else (10 if w < 0.35*avg else 0)
                    if k < n and w < 0.45*avg: c += 15
                    if w > soft_limit: c += 40 * (w - soft_limit) / soft_limit + 10
                    if j - i == 1 and W > n: c += 30
                    if k < n: c += bp[j-1] - (8 if (j-1) in orig else 0)
                    v = dp[k-1][i] + c
                    if v < dp[k][j]: dp[k][j] = v; bk[k][j] = i
        if dp[n][W] == INF: return None
        cuts = []; j = W
        for k in range(n, 0, -1):
            i = bk[k][j]; cuts.append(i); j = i
        return sorted(cuts)[1:]
    cuts = solve(n)
    if cuts is None: return us
    if any(bp[c-1] >= 40 for c in cuts) and n + 1 <= max_lines:
        alt = solve(n + 1)
        if alt is not None and sum(bp[c-1] >= 12 for c in alt) < sum(bp[c-1] >= 12 for c in cuts):
            cuts = alt; DIAG['extra_line'] += 1
    DIAG['bad_after'] += sum(1 for c in cuts if bp[c-1] >= 12)
    cs = [0] + cuts + [W]
    DIAG['lone_after'] += sum(1 for a, b in zip(cs, cs[1:]) if b - a == 1 and W > n)
    if 'samples' in DIAG and any(bp[c-1] >= 12 for c in cuts): DIAG['samples'].append(' | '.join(text_of(c-1)+'/'+text_of(c) for c in cuts if bp[c-1] >= 12))
    out = list(lead)
    for k, w in enumerate(words):
        if k: out.append(('c', '\n') if k in cuts else ('c', ' '))
        out += w
    return out + trail

def split_blocks(page):
    """split a page into blocks at hard line breaks; returns list of (block_units, hard_sep_units)."""
    lines = [[]]
    for x in page:
        if x == ('c', '\n'): lines.append([])
        else: lines[-1].append(x)
    blocks = [[lines[0]]]
    for prev, line in zip(lines, lines[1:]):
        pt = plain(prev).replace('\u0001', '').strip(); lt = plain(line).replace('\u0001', '').strip()
        size_tag = lambda us: any(x[0] == 't' and x[1] == 0 and x[2] == 2 for x in us[:1] + us[-1:])
        lead_tags = [x for x in line[:3] if x[0] == 't']
        var_line = bool(line) and line[0][0] == 't' and any(x[1] in (2, 5) for x in lead_tags)
        hard = (not pt) or (not lt) or pt.endswith(':') or bool(LIST_START.match(lt)) or size_tag(line) or size_tag(prev) or var_line \
               or lt.startswith(('(', '"', '“', '«', '「', '*')) or pt.endswith(('"', '”', ')'))
        if hard: blocks.append([line])
        else: blocks[-1].append(line)
    res = []
    for b in blocks:
        u = []
        for li, l in enumerate(b):
            if li: u.append(('c', '\n'))
            u += l
        res.append(u)
    return res

def reflow(us, en_us, m, max_lines=0, file_max=0):
    en_max = max(line_widths(en_us, m)) or 1
    pages, seps = split_pages(us)
    out = []
    for pi, page in enumerate(pages):
        # drop a useless line break right before a page break / at the end of the text
        while page and page[-1] == ('c', '\n'): page = page[:-1]
        blocks = split_blocks(page)
        newp = []
        for bi, b in enumerate(blocks):
            if bi: newp.append(('c', '\n'))
            vi_max = max(line_widths(b, m)) or 1
            soft = max(en_max, vi_max*0.97); hard = max(en_max*1.04, vi_max, min(file_max, en_max*1.25))
            newp += reflow_block(b, m, soft, hard, max_lines if len(blocks) == 1 else 0)
        out += newp
        if pi < len(seps): out.append(seps[pi])
    return out

# ----------------------------------------------------------------------------- driver
def check(before, after):
    t1 = [x for x in before if x[0] == 't']; t2 = [x for x in after if x[0] == 't']
    assert t1 == t2, 'tags changed'
    s1 = re.sub(r'\s+', '', plain(before)); s2 = re.sub(r'\s+', '', plain(after))
    assert s1 == s2, 'text changed'

def main(s1_dir, en_dir, font_szs, out_dir, report=None):
    m = Measurer(Font(files(font_szs)['MessageFont38.bffnt']))
    stats = dict(manual=0, color=0, truncated=0, endtag=0, reflowed=0)
    rep = []
    for arc in ARCS:
        en_files = files(f'{en_dir}/{arc}.szs')
        os.makedirs(f'{out_dir}/{arc}', exist_ok=True)
        for name in sorted(os.listdir(f'{s1_dir}/{arc}')):
            mv = MSBT(open(f'{s1_dir}/{arc}/{name}', 'rb').read()); me = MSBT(en_files[name])
            le = me.label_text(); texts = list(mv.texts)
            # most lines the English uses on one page in this file = what its text boxes can hold
            max_lines = 0
            for t in le.values():
                pg, _ = split_pages(to_units(t))
                for p_ in pg: max_lines = max(max_lines, sum(1 for x in p_ if x == ('c', '\n')) + 1)
            max_lines = min(max_lines, 3)
            file_max = max([max(line_widths(to_units(t), m)) for t in le.values()] or [0])
            for lbl, idx in mv.labels.items():
                vi = texts[idx]; en = le.get(lbl, vi)
                if vi == en: continue
                u, fx = repair((name, lbl), vi, en)
                for f in fx: stats[f] += 1
                u0 = u; u = normalize(u)
                if u != u0: stats['spacing'] = stats.get('spacing', 0) + 1
                if name not in SKIP_FILES and ('c', '\n') in u:
                    u2 = reflow(u, to_units(en), m, max_lines, file_max)
                    check([x for x in u], u2)
                    if u2 != u:
                        stats['reflowed'] += 1
                        rep.append((arc, name, lbl, plain(u), plain(u2)))
                    u = u2
                texts[idx] = from_units(u)
            mv.set_texts(texts)
            open(f'{out_dir}/{arc}/{name}', 'wb').write(mv.build())
    print(stats)
    if report:
        with open(report, 'w', encoding='utf-8') as fh:
            for arc, name, lbl, a, b in rep:
                fh.write(f'## {name} | {lbl}\n--- trước\n{a.replace(chr(1), "◆")}\n+++ sau\n{b.replace(chr(1), "◆")}\n\n')
    return stats

if __name__ == '__main__':
    if len(sys.argv) < 5: sys.exit(__doc__)
    main(*sys.argv[1:5], report=(sys.argv[5] if len(sys.argv) > 5 else None))

"""Convert the linked module ELF (3 PT_LOAD segments: RX, R, RW+bss) to an NSO.

usage: python elf2nso.py module.elf subsdk9
"""
import hashlib, struct, sys
import lz4.block
from elftools.elf.elffile import ELFFile

def build(elf_path, out_path):
    elf = ELFFile(open(elf_path, 'rb'))
    loads = [s for s in elf.iter_segments() if s['p_type'] == 'PT_LOAD']
    assert len(loads) == 3, 'expected text, rodata, data segments'
    text, ro, data = loads
    assert text['p_vaddr'] == 0
    for s in loads: assert s['p_vaddr'] % 0x1000 == 0
    segs = [text.data(), ro.data(), data.data()]
    # text and rodata are padded up to the next segment; data keeps its file size
    segs[0] = segs[0].ljust(ro['p_vaddr'] - text['p_vaddr'], b'\0')
    segs[1] = segs[1].ljust(data['p_vaddr'] - ro['p_vaddr'], b'\0')
    mem = [text['p_vaddr'], ro['p_vaddr'], data['p_vaddr']]
    bss = data['p_memsz'] - data['p_filesz']
    end = data['p_vaddr'] + data['p_memsz']
    bss += ((end + 0xfff) & ~0xfff) - end

    dynsec = {s.name: s for s in elf.iter_sections()}
    dynstr, dynsym = dynsec['.dynstr'], dynsec['.dynsym']
    build_id = hashlib.sha256(b''.join(segs)).digest()[:0x20]
    build_id = build_id[:0x10] + b'\0' * 0x10

    comp = [lz4.block.compress(s, store_size=False) for s in segs]
    hdr = bytearray(0x100)
    hdr[0:4] = b'NSO0'
    struct.pack_into('<I', hdr, 0xC, 0x3f)            # all segments compressed + hash-checked
    off = 0x100
    for i, s in enumerate(segs):
        struct.pack_into('<III', hdr, 0x10 + i * 0x10, off, mem[i], len(s))
        off += len(comp[i])
    struct.pack_into('<I', hdr, 0x3C, bss)
    hdr[0x40:0x60] = build_id
    struct.pack_into('<III', hdr, 0x60, *(len(c) for c in comp))
    struct.pack_into('<II', hdr, 0x88, 0, 0)          # api info
    struct.pack_into('<II', hdr, 0x90, dynstr['sh_addr'] - ro['p_vaddr'], dynstr['sh_size'])
    struct.pack_into('<II', hdr, 0x98, dynsym['sh_addr'] - ro['p_vaddr'], dynsym['sh_size'])
    for i, s in enumerate(segs):
        hdr[0xA0 + i * 0x20:0xC0 + i * 0x20] = hashlib.sha256(s).digest()
    open(out_path, 'wb').write(bytes(hdr) + b''.join(comp))
    print(f'{out_path}: text {len(segs[0]):#x} ro {len(segs[1]):#x} data {len(segs[2]):#x} bss {bss:#x}'
          f' build id {build_id[:0x10].hex()}')

if __name__ == '__main__':
    build(sys.argv[1], sys.argv[2])

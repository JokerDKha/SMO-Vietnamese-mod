"""Emulates rtld + the game's GetBuiltInFontData calls with unicorn.
usage: python emu_test.py <SMO sw2 exefs main> build/subsdk9 stub.bin SMO_VI_Scalable.ttf
(stub.bin: llvm-objcopy -O binary -j .text of stub.s assembled for aarch64)"""
import sys, struct, lz4.block
from unicorn import *
from unicorn.arm64_const import *
def load_nso(p):
    d=open(p,'rb').read(); fl=struct.unpack('<I',d[0xC:0x10])[0]
    segs=[struct.unpack('<III',d[0x10+i*0x10:0x1c+i*0x10]) for i in range(3)]
    cs=struct.unpack('<III',d[0x60:0x6c]); bss=struct.unpack('<I',d[0x3c:0x40])[0]
    img=bytearray(segs[2][1]+segs[2][2]+bss)
    for i,(fo,mo,sz) in enumerate(segs):
        raw=d[fo:fo+cs[i]]; img[mo:mo+sz]=lz4.block.decompress(raw,uncompressed_size=sz) if fl&(1<<i) else raw
    return img
MAIN=0x08000000; MOD=0x10000000; STUB=0x30000000; STACK=0x20000000; SENT=0x31000000
main=load_nso(sys.argv[1]); mod=load_nso(sys.argv[2])
pg=lambda n:(n+0xfff)&~0xfff
uc=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
uc.mem_map(MAIN,pg(len(main))); uc.mem_write(MAIN,bytes(main))
uc.mem_map(MOD,pg(len(mod))); 
uc.mem_map(STUB,0x1000); uc.mem_write(STUB,open(sys.argv[3],'rb').read())
uc.mem_map(SENT,0x1000); uc.mem_write(SENT,b'\x1f\x20\x03\xd5'*4)
uc.mem_map(STACK,0x100000); uc.mem_map(0x40000000,0x1000)
# main: lazy-binding slot value as rtld would leave it
struct.pack_into('<Q',main,0xf4a300,MAIN+0xa1b0f0); uc.mem_write(MAIN,bytes(main))
# module: minimal rtld
m0=struct.unpack('<I',mod[4:8])[0]; assert mod[m0:m0+4]==b'MOD0'
dyn=m0+struct.unpack('<i',mod[m0+4:m0+8])[0]; tags={}
o=dyn
while True:
    t,v=struct.unpack('<qQ',mod[o:o+16]); o+=16
    if t==0: break
    tags[t]=v
strtab,symtab=tags[5],tags[6]
def symname(i):
    nm=struct.unpack('<I',mod[symtab+i*24:symtab+i*24+4])[0]; e=mod.index(b'\0',strtab+nm); return mod[strtab+nm:e].decode()
resolve={'nnMain':MAIN+0x4cec30,'_ZN2nn2pl18GetBuiltInFontDataEPNS0_17BuiltInFontDataNxENS0_17BuiltInFontTypeNxEb':STUB}
for start,size in ((tags[7],tags[8]),(tags[23],tags[2])):
    for k in range(size//24):
        off,info,add=struct.unpack('<QQq',mod[start+k*24:start+k*24+24]); typ=info&0xffffffff; si=info>>32
        if typ==1027: v=MOD+add
        elif typ in (1025,1026,257): v=resolve[symname(si)]+add
        else: raise Exception(typ)
        struct.pack_into('<Q',mod,off,v)
uc.mem_write(MOD,bytes(mod))
def call(addr,*args):
    for i,a in enumerate(args): uc.reg_write(UC_ARM64_REG_X0+i,a)
    uc.reg_write(UC_ARM64_REG_SP,STACK+0xff000); uc.reg_write(UC_ARM64_REG_LR,SENT)
    uc.emu_start(addr,SENT,count=100000); return uc.reg_read(UC_ARM64_REG_X0)
print('MOD0 ok, DT_INIT', hex(tags[12]), 'INIT_ARRAY', hex(tags[25]))
call(MOD+tags[12])
ia=struct.unpack('<Q',uc.mem_read(MOD+tags[25],8))[0]; call(ia)   # second call must be a no-op
slot=struct.unpack('<Q',uc.mem_read(MAIN+0xf4a300,8))[0]
print('main GOT slot ->', hex(slot), 'in module' if MOD<=slot<MOD+len(mod) else 'NOT PATCHED')
font_off=None
seq=[0,1,3,4,5,5, 0,1,3,4,5,5, 3,0,3,1,4,5, 4,0,1,3,5,0]
OUT=0x40000000
res=[]
for t in seq:
    uc.mem_write(OUT,b'\0'*0x18)
    r=call(MAIN+0xa1d710,OUT,t,0)   # through main's own PLT stub, like the game
    unk,a,s=struct.unpack('<QQQ',uc.mem_read(OUT,0x18))
    lab = 'VI font' if MOD<=a<MOD+len(mod) else f'system type {a-0x50000000}'
    res.append(f'{t}->{lab}')
    if MOD<=a<MOD+len(mod):
        data=bytes(uc.mem_read(a,s)); ttf=open(sys.argv[4],'rb').read()
        assert data==ttf, 'font bytes differ'
for i in range(0,24,6): print('set',i//6,':',', '.join(res[i:i+6]))
print('embedded font matches TTF byte-for-byte')

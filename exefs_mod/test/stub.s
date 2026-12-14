// fake nn::pl::GetBuiltInFontData: out->address = 0x50000000+type, out->size = 0x100+type, return true
    mov x9, #0x50000000
    add x9, x9, w1, uxtw
    str x9, [x0, #8]
    mov x10, #0x100
    add x10, x10, w1, uxtw
    str x10, [x0, #16]
    mov w0, #1
    ret

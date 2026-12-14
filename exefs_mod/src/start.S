/* Module header for Nintendo's rtld: word 1 = offset of MOD0, MOD0 points at the dynamic
   section, bss and the space rtld uses for its module object. */
    .section .text.header, "ax", %progbits
    .global __module_start
    .hidden __module_start
__module_start:
    .word 0
    .word __nx_mod0 - __module_start

    .section .rodata.mod0, "a", %progbits
    .balign 4
    .hidden __bss_start
    .hidden __bss_end
__nx_mod0:
    .ascii "MOD0"
    .word _DYNAMIC              - __nx_mod0
    .word __bss_start           - __nx_mod0
    .word __bss_end             - __nx_mod0
    .word 0                                     /* eh_frame_hdr start */
    .word 0                                     /* eh_frame_hdr end   */
    .word __nx_module_runtime   - __nx_mod0

    .section .bss.module_runtime, "aw", %nobits
    .balign 8
__nx_module_runtime:
    .space 0x200

/* the Vietnamese TTF, kept in writable data in case the font engine touches it */
    .section .data.font, "aw", %progbits
    .balign 16
    .global smo_vi_font
    .global smo_vi_font_end
    .hidden smo_vi_font
    .hidden smo_vi_font_end
smo_vi_font:
    .incbin "SMO_VI_Scalable.ttf"
smo_vi_font_end:
    .balign 16

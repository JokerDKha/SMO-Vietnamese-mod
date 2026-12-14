/*
 * SMO Vietnamese – scalable (system) font hook for Super Mario Odyssey – Nintendo Switch 2 Edition.
 *
 * The game builds its scalable fonts (map screen and other UI drawn with the console's built-in
 * font) from nn::pl::GetBuiltInFontData(). Each of its 4 font sets lists 6 built-in fonts in
 * priority order; the Latin sets are  Standard, ChineseSimple, ChineseTraditional, Korean,
 * NintendoExt, NintendoExt (the last slot repeats NintendoExt).
 *
 * This module redirects main's GOT entry for GetBuiltInFontData to hook() below:
 *   - type 0 (Standard)       -> our TTF with full Vietnamese coverage (embedded, font.S)
 *   - the repeated NintendoExt -> the console's original Standard font, kept as last fallback
 *   - everything else          -> unchanged
 * No game code is patched. If the main executable is not the exact version this was made for,
 * the checks in mod_init() fail and the module does nothing.
 */
typedef unsigned long u64;
typedef unsigned int u32;
typedef _Bool bool;

struct BuiltInFontDataNx { u64 unk; const void *address; u64 size; };

/* imports, resolved by rtld: the real SDK function and main's exported nnMain */
extern bool _ZN2nn2pl18GetBuiltInFontDataEPNS0_17BuiltInFontDataNxENS0_17BuiltInFontTypeNxEb(
    struct BuiltInFontDataNx *out, int type, bool b);
#define GetBuiltInFontData _ZN2nn2pl18GetBuiltInFontDataEPNS0_17BuiltInFontDataNxENS0_17BuiltInFontTypeNxEb
extern int nnMain(void);

extern const unsigned char smo_vi_font[];
extern const unsigned char smo_vi_font_end[];

/* SMO Switch 2 Edition main, build id dfc5bb2d13bddab19e37f703dc40dff8 */
#define OFF_NNMAIN      0x4cec30UL
#define OFF_GOT_SLOT    0xf4a300UL   /* GOT entry of nn::pl::GetBuiltInFontData */
#define OFF_CALL_1      0x8387b8UL   /* bl GetBuiltInFontData@plt inside the font-set setup */
#define INSN_CALL_1     0x940793d6U
#define OFF_CALL_2      0x83881cUL
#define INSN_CALL_2     0x940793bdU
#define OFF_TEXT_END    0xa1dce0UL

enum { TYPE_STANDARD = 0, TYPE_NINTENDO_EXT = 5 };

static int last_type = -1;
static int initialized;
static volatile u64 patched;   /* observable in memory: 1 = hook installed */

static bool hook(struct BuiltInFontDataNx *out, int type, bool b)
{
    int request = type;
    if (type == TYPE_NINTENDO_EXT && last_type == TYPE_NINTENDO_EXT)
        request = TYPE_STANDARD;                 /* repeated slot -> original Standard */
    bool ok = GetBuiltInFontData(out, request, b);
    if (!ok) return ok;                          /* not loaded yet: the game sleeps and retries */
    last_type = type;
    if (type == TYPE_STANDARD) {
        out->address = smo_vi_font;
        out->size = (u64)(smo_vi_font_end - smo_vi_font);
    }
    return ok;
}

__attribute__((visibility("hidden"))) void smo_vi_init(void)
{
    if (initialized) return;
    initialized = 1;
    u64 base = (u64)&nnMain - OFF_NNMAIN;
    if (base & 0xfff) return;
    if (*(volatile u32 *)(base + OFF_CALL_1) != INSN_CALL_1) return;
    if (*(volatile u32 *)(base + OFF_CALL_2) != INSN_CALL_2) return;
    volatile u64 *slot = (volatile u64 *)(base + OFF_GOT_SLOT);
    u64 cur = *slot;
    /* the slot must hold either the resolved SDK function or main's own lazy-binding stub */
    if (cur != (u64)&GetBuiltInFontData && !(cur >= base && cur < base + OFF_TEXT_END)) return;
    *slot = (u64)&hook;
    patched = 1;
}

/* rtld runs DT_INIT and/or .init_array; the flag makes running both harmless */
__attribute__((section(".init_array"), used))
static void (*const init_entry)(void) = smo_vi_init;

"""Build both release packages in one go.

usage: python build_release.py <sw1_msbt_dir> <sw1_FontData.szs> <sw2_romfs_USen_dir> <out_dir> [subsdk9_dir]

  sw1_msbt_dir        Vietnamese .msbt files of the Switch 1 mod (SystemMessage/, StageMessage/, LayoutMessage/)
  sw1_FontData.szs    Vietnamese FontData.szs of the Switch 1 mod
  sw2_romfs_USen_dir  original Switch 2 Edition romfs/LocalizedData/USen (MessageData/, LayoutData/)
  subsdk9_dir         optional: folder with the system-font module subsdk9 (+ OFL-MPLUS1.txt) for the kaiHEN package

output:
  <out_dir>/SMO-Vietnamese-Switch1-Atmosphere/atmosphere/contents/0100000000010000/romfs/...
  <out_dir>/SMO-Vietnamese-Switch2-kaiHEN/kaihen/contents/0400000000010000/romfs/...
"""
import os, sys, shutil
import fix_vi_text, port_text, build_fonts, apply_linebreaks
from sarc_repack import repack_sarc, files

def main(sw1_msbt, sw1_font, sw2_usen, out, mod=None):
    fixed = os.path.join(out, '_fixed_msbt')
    print('== 1. tag repair + Vietnamese line breaking')
    fix_vi_text.main(sw1_msbt, f'{sw2_usen}/MessageData', sw1_font, fixed, report=os.path.join(out, 'line_breaks_report.md'))
    print('== 1b. hand-checked line breaks (vi_linebreaks.txt)')
    apply_linebreaks.apply(fixed)

    print('== 2. Switch 1 / Atmosphère')
    r1 = f'{out}/SMO-Vietnamese-Switch1-Atmosphere/atmosphere/contents/0100000000010000/romfs/LocalizedData/USen'
    os.makedirs(f'{r1}/MessageData', exist_ok=True); os.makedirs(f'{r1}/LayoutData', exist_ok=True)
    for arc in fix_vi_text.ARCS:
        names = files(f'{sw2_usen}/MessageData/{arc}.szs').keys()
        rep = {n: open(f'{fixed}/{arc}/{n}', 'rb').read() for n in names}
        szs, _ = repack_sarc(f'{sw2_usen}/MessageData/{arc}.szs', rep)
        open(f'{r1}/MessageData/{arc}.szs', 'wb').write(szs)
    shutil.copy(sw1_font, f'{r1}/LayoutData/FontData.szs')

    print('== 3. Switch 2 Edition / kaiHEN')
    r2 = f'{out}/SMO-Vietnamese-Switch2-kaiHEN/kaihen/contents/0400000000010000/romfs/LocalizedData/USen'
    os.makedirs(f'{r2}/LayoutData', exist_ok=True)
    port_text.main(fixed, f'{sw2_usen}/MessageData', f'{r2}/MessageData')
    build_fonts.main(sw1_font, f'{sw2_usen}/LayoutData/FontData.szs', f'{r2}/MessageData', f'{r2}/LayoutData/FontData.szs')
    # system-font hook for the map and other text drawn with the console's built-in font
    if mod and os.path.exists(f'{mod}/subsdk9'):
        ex = f'{out}/SMO-Vietnamese-Switch2-kaiHEN/kaihen/contents/0400000000010000/exefs'
        os.makedirs(ex, exist_ok=True)
        shutil.copy(f'{mod}/subsdk9', f'{ex}/subsdk9')
        shutil.copy(f'{mod}/OFL-MPLUS1.txt', f'{out}/SMO-Vietnamese-Switch2-kaiHEN/OFL-MPLUS1.txt')
        print('  exefs/subsdk9 (system font hook) added')

    shutil.rmtree(fixed)
    for name in ['SMO-Vietnamese-Switch1-Atmosphere', 'SMO-Vietnamese-Switch2-kaiHEN']:
        shutil.make_archive(f'{out}/{name}', 'zip', f'{out}/{name}')
    print('done:', out)

if __name__ == '__main__':
    if len(sys.argv) < 5: sys.exit(__doc__)
    main(*sys.argv[1:6])

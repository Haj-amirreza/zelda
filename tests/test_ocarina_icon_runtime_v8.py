"""Regression for stock StartOcarina blanking the first48 cached glyphs.

Real source behavior was observed in alpha1's SkullKid memory game086D. This
fixture uses actual original stock I4 pixels and executes the exact new runtime;
the frozen v7 include is a negative control. No game assets enter public Git.
"""
from pathlib import Path
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
FROZEN_FIXTURE = ROOT / 'native/oot_v6a2/test_runtime.c'
NEW = ROOT / 'native/oot_v8_font/ootfa_v8_runtime.inc'
OLD = ROOT / 'native/oot_v7/ootfa_v7_runtime.inc'

MATRIX = r'''
static void initialize_icon_atlas(void) {
    int icon;
    for (icon = 0; icon < 3; icon++) {
        memcpy(sOotfaV6Atlas + icon * 128,
               sOotfaV6StockPixels + (0x9F + icon - ' ') * 128, 128);
    }
}

static void begin_header(PlayState* play) {
    fresh_play(play);
    play->msgCtx.textId = 0x086D;
    play->msgCtx.textBoxType = 3;
    OotfaV6_BeginDecode(play);
    assert(sOotfaV6OcarinaHeader && OotfaV6_Height() == 16);
    testExpectedScale = 75;
    testExpectedTop = 4;
    testExpectedHeight = 16;
}

static void after_stock_startocarina_cache_blank(void) {
    PlayState play;
    MessageContext* msg = &play.msgCtx;
    Gfx* gfx = NULL;
    int icon;
    int fill;
    u8 raw[] = {3,3,0x9F,20,2,0};
    begin_header(&play);
    for (icon = 0; icon < 3; icon++) {
        raw[2] = 0x9F + icon;
        msg->msgBufPos = 0;
        memcpy(msg->font.msgBuf, raw, sizeof(raw));
        assert(OotfaV6_DecodeEscape(msg, icon, icon * 128) == 3);
        assert(msg->msgBufPos == 6 && msg->msgBufDecoded[icon] == 0x9F + icon);
        assert(loadedCode == 0x9F + icon - ' ');
        assert(memcmp(msg->font.charTexBuf + icon*128,
                      sOotfaV6StockPixels + (0x9F + icon - ' ') * 128,128) == 0);
    }
    /* Stock Message_StartOcarinaImpl decodes then loads48Kanji spaces.
     * Test independence from both a blank cache and arbitrary overwritten data. */
    for (fill = 0; fill < 2; fill++) {
        memset(msg->font.charTexBuf, fill ? 0x5A : 0, 48 * 128);
        for (icon = 0; icon < 3; icon++) {
            int before = drawCalls;
            assert(OotfaV6_DrawPosition(&play, icon, icon*128, &gfx) == 2);
            assert(drawCalls == before + 1);
            assert(drawnTexture == sOotfaV6Atlas + sOotfaV8IconGlyph[icon]*128);
            assert(memcmp(drawnTexture,
                          sOotfaV6StockPixels + (0x9F + icon - ' ') * 128,128) == 0);
            assert(coloredRight > coloredLeft); /* Real nonempty I4 reaches draw. */
            assert(drawnX == 60 && drawnY == testBoxY + 6 && drawnScale == 75);
            assert(!sOotfaV6DecodeError);
        }
    }
}

static void ordinary_icons_and_malformed_tables(void) {
    PlayState play;
    MessageContext* msg = &play.msgCtx;
    Gfx* gfx = NULL;
    u8 raw[] = {3,3,0x9F,20,0,0};
    int before;
    fresh_play(&play);
    memcpy(msg->font.msgBuf, raw, sizeof(raw));
    assert(OotfaV6_DecodeEscape(msg, 0, 0) == 3);
    assert(OotfaV6_DrawPosition(&play,0,0,&gfx) == 2);
    assert(drawnTexture == msg->font.charTexBuf && drawnScale == 100);
    /* Unmapped and out-of-atlas header table entries refuse before DMA. */
    raw[4] = 2;
    for (raw[2] = 0xA2; raw[2] <= 0xA3; raw[2]++) {
        begin_header(&play);
        memcpy(msg->font.msgBuf, raw, sizeof(raw));
        loadedCode = 12345;
        assert(OotfaV6_DecodeEscape(msg,0,0) == -1);
        assert(msg->msgBufPos == 0 && loadedCode == 12345);
    }
    begin_header(&play);
    sOotfaV6Positions[0].kind = OOTFA_V6_ICON;
    sOotfaV6Positions[0].glyph = 12;
    sOotfaV6Positions[0].x = 20;
    sOotfaV6Positions[0].y = 2;
    before = drawCalls;
    assert(OotfaV6_DrawPosition(&play,0,0,&gfx) == 2);
    assert(drawCalls == before && sOotfaV6DecodeError);
    /* Unmapped table entries remain valid ordinary stock icons outsideheader. */
    fresh_play(&play);
    raw[2] = 0xA2; raw[4] = 0;
    memcpy(msg->font.msgBuf, raw, sizeof(raw));
    assert(OotfaV6_DecodeEscape(msg,0,0) == 3);
    assert(OotfaV6_DrawPosition(&play,0,0,&gfx) == 2);
    assert(drawnTexture == msg->font.charTexBuf && !sOotfaV6DecodeError);
}

int main(void) {
    initialize_fixture();
    initialize_icon_atlas();
    after_stock_startocarina_cache_blank();
    ordinary_icons_and_malformed_tables();
    puts("OCARINA residentA/B/C survive48stockcacheoverwrite; ordinarycache/guards preserved");
    return 0;
}
'''


class OcarinaIconRuntimeV8(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not NEW.is_file():
            raise RuntimeError('Exact new runtime is required')
        cls.cc = shutil.which('cc')
        if not cls.cc:
            raise RuntimeError('Strict C99 compiler required')
        parent = ROOT / 'private/reviews/alpha1-music-audit-20261104'
        parent.mkdir(parents=True, exist_ok=True)
        cls.output = Path(tempfile.mkdtemp(prefix='native-v8-', dir=parent))
        spec = importlib.util.spec_from_file_location('ootfa_ocarina_stock_pixel_fixture',
            ROOT / 'native/oot_v6a2/test_runtime_pixels.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        cls.pixels = module.create_fixture(cls.output / 'actual-stock-pixels')
        cls.receipt = {'runtime_sha256': hashlib.sha256(NEW.read_bytes()).hexdigest(),
            'fixture_sha256': hashlib.sha256(FROZEN_FIXTURE.read_bytes()).hexdigest(),
            'stock_pixel_provenance': cls.pixels, 'commands': [],
            'scope': 'Actual original stockI4 handed to Cdraw after simulatedstockcacheblank; sceneverification separate'}

    def run_matrix(self, runtime, sanitized, negative=False):
        label = ('v7-negative' if negative else 'v8') + ('-asan-ubsan' if sanitized else '-c99')
        source = FROZEN_FIXTURE.read_text()
        source = source.replace('typedef uint8_t u8;', 'typedef uint8_t u8;\ntypedef int8_t s8;', 1)
        source = source.replace('#include "ootfa_v6_runtime.inc"',
            'static const s8 sOotfaV7GlyphRowShift[OOTFA_V6_GLYPH_COUNT] = {0,0,0};\n'
            'static const u16 sOotfaV8IconGlyph[12] = {0,1,2,0xFFFF,3,0xFFFF,0xFFFF,0xFFFF,0xFFFF,0xFFFF,0xFFFF,0xFFFF};\n'
            '#include "' + str(runtime) + '"', 1)
        source = source.replace('int main(void) {', 'int frozen_baseline_main(void) {', 1)
        path = self.output / (label + '.c')
        path.write_text(source + '\n' + MATRIX)
        binary = self.output / label
        flags = ['-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-g'] if sanitized else ['-O2']
        command = [self.cc, '-std=c99', '-Wall', '-Wextra', '-Werror', '-pedantic',
            f'-DOOTFA_V6_PIXEL_FIXTURE="{self.pixels["header"]}"', *flags, str(path), '-o', str(binary)]
        for phase, argv in [('compile', command), ('run', [str(binary)])]:
            result = subprocess.run(argv, cwd=ROOT, capture_output=True, text=True,
                timeout=60, env=os.environ.copy())
            (self.output / f'{label}-{phase}.stdout').write_text(result.stdout)
            (self.output / f'{label}-{phase}.stderr').write_text(result.stderr)
            self.receipt['commands'].append({'phase': f'{label}-{phase}', 'argv': argv, 'exit': result.returncode})
            (self.output / 'regression-receipt.json').write_text(json.dumps(self.receipt, indent=2) + '\n')
            if phase == 'run' and negative:
                self.assertNotEqual(result.returncode, 0, 'Frozenv7 must expose lost icon/cache regression')
                self.assertIn('drawnTexture == sOotfaV6Atlas', result.stderr)
            else:
                self.assertEqual(result.returncode, 0, result.stdout + '\n' + result.stderr)

    def test_frozen_v7_exposes_stock_cache_clobber(self):
        self.run_matrix(OLD, False, negative=True)

    def test_v8_real_stock_pixels_survive_blank_cache_and_reject_bad_mapping(self):
        self.run_matrix(NEW, False)

    def test_v8_asan_ubsan(self):
        self.run_matrix(NEW, True)

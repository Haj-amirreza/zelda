"""Bound stock end markers below measured compact ink, not choice/staff UI."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
FROZEN = ROOT / 'native/oot_v6a2/test_runtime.c'
RUNTIME = ROOT / 'native/oot_v8_font_a2/ootfa_v8_runtime.inc'

MATRIX = r'''
static void end_marker_matrix(void) {
    PlayState play;
    s16 top;
    s16 stock;
    s16 actual;
    fresh_play(&play);
    testBoxY = 142;
    /* Normal3-row, inactive, OCARINA and choices use the exact stockY. */
    assert(OotfaV8_EndIconY(201) == 201);
    sOotfaV6Compact = 1;
    sOotfaV6Active = false;
    assert(OotfaV8_EndIconY(201) == 201);
    sOotfaV6Active = true;
    sOotfaV6OcarinaHeader = true;
    assert(OotfaV8_EndIconY(201) == 201);
    sOotfaV6OcarinaHeader = false;
    sOotfaV6ChoiceCount = 2;
    assert(OotfaV8_EndIconY(176) == 176);
    sOotfaV6ChoiceCount = 3;
    assert(OotfaV8_EndIconY(190) == 190);
    sOotfaV6ChoiceCount = 0;
    for (sOotfaV6Compact = 1; sOotfaV6Compact <= 2; sOotfaV6Compact++) {
        /* Standardvariabletextboxpositions; compact anddense both total64px. */
        const s16 tops[] = {38,90,142};
        int i;
        for (i = 0; i < 3; i++) {
            testBoxY = tops[i];
            stock = testBoxY + 59;
            actual = OotfaV8_EndIconY(stock);
            assert(actual == testBoxY + 66);
            assert(actual > testBoxY + OotfaV6_TopInset() + OotfaV6_Height() + 1);
            assert(actual + 16 <= 224); /* Standardbottom ofvisiblearea. */
        }
        testBoxY = 142;
        assert(OotfaV8_EndIconY(201) == 208);
        assert(208 > 206 + 1); /* Realnightguard maximumink plus stockshadow. */
        assert(OotfaV8_EndIconY(218) == 218); /* ExistinglargerstockY stays. */
        assert(OotfaV8_EndIconY(224) == 224);
    }
    sOotfaV6Compact = 1;
    testBoxY = -100;
    assert(OotfaV8_EndIconY(-20) == 0);
    assert(OotfaV8_EndIconY(120) == 120);
    testBoxY = 220;
    assert(OotfaV8_EndIconY(201) == 201);
    testBoxY = 174;
    assert(OotfaV8_EndIconY(201) == 201); /* NonstandardNONE_BOTTOM: no newclipping. */
    testBoxY = 32767;
    assert(OotfaV8_EndIconY(32767) == 32767); /* s32arithmetic, stockunchanged. */
    /* Across everyvalidstockY and a broaddebug range, active marker remains
     * framebuffer-bounded and preserves stockY unless it was outofbounds. */
    for (top = -100; top <= 300; top += 25) {
        testBoxY = top;
        for (stock = 0; stock <= 224; stock++) {
            actual = OotfaV8_EndIconY(stock);
            assert(actual >= stock && actual >= 0 && actual + 16 <= 240);
            if (actual != stock) assert(actual + 16 <= 224);
        }
    }
    sOotfaV6Active = false;
    assert(OotfaV8_EndIconY(-20) == -20);
    assert(OotfaV8_EndIconY(300) == 300);
    assert(!sOotfaV6DecodeError); /* Purelayout, no message-state mutation. */
}

int main(void) {
    initialize_fixture();
    end_marker_matrix();
    puts("compact/denseendmarkers belowink; onlymoveabove224scissor; stock/choice/staff unchanged");
    return 0;
}
'''


class EndMarkerV8A2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cc = shutil.which('cc')
        if not cls.cc or not RUNTIME.is_file():
            raise RuntimeError('Exactnewruntime and C99compiler required')
        parent = ROOT/'private/reviews/fontquality-end-marker-20261104'
        parent.mkdir(parents=True, exist_ok=True)
        cls.evidence = Path(tempfile.mkdtemp(prefix='c-matrix-', dir=parent))
        source = FROZEN.read_text()
        source = source.replace('typedef uint8_t u8;', 'typedef uint8_t u8;\ntypedef int8_t s8;', 1)
        source = source.replace('#include "ootfa_v6_runtime.inc"',
            'static const s8 sOotfaV7GlyphRowShift[OOTFA_V6_GLYPH_COUNT] = {0,0,0};\n'
            'static const u16 sOotfaV8IconGlyph[12] = {0,1,2,0xFFFF,0xFFFF,0xFFFF,0xFFFF,0xFFFF,0xFFFF,0xFFFF,0xFFFF,0xFFFF};\n'
            '#include "'+str(RUNTIME)+'"', 1)
        source = source.replace('int main(void) {', 'int frozen_baseline_main(void) {', 1)
        cls.source = cls.evidence/'matrix.c'
        cls.source.write_text(source+'\n'+MATRIX)
        cls.receipt = {'runtime_sha256':hashlib.sha256(RUNTIME.read_bytes()).hexdigest(),
            'scope':'Cgeometry/state guards; actualnightguardUIcapture separate', 'commands':[]}

    def run_matrix(self, sanitized):
        label = 'asan-ubsan' if sanitized else 'strict-c99'
        flags = ['-fsanitize=address,undefined','-fno-omit-frame-pointer','-g'] if sanitized else ['-O2']
        binary = self.evidence/label
        command = [self.cc,'-std=c99','-Wall','-Wextra','-Werror','-pedantic',*flags,str(self.source),'-o',str(binary)]
        for phase, argv in [('compile',command),('run',[str(binary)])]:
            result = subprocess.run(argv,cwd=ROOT,env=os.environ.copy(),capture_output=True,text=True,timeout=60)
            (self.evidence/f'{label}-{phase}.stdout').write_text(result.stdout)
            (self.evidence/f'{label}-{phase}.stderr').write_text(result.stderr)
            self.receipt['commands'].append({'phase':label+'-'+phase,'argv':argv,'exit':result.returncode})
            (self.evidence/'receipt.json').write_text(json.dumps(self.receipt,indent=2)+'\n')
            self.assertEqual(result.returncode,0,result.stdout+'\n'+result.stderr)

    def test_strict_c99(self):
        self.run_matrix(False)

    def test_asan_ubsan(self):
        self.run_matrix(True)

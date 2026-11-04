"""Compile exact new native include against an independent cluster-row matrix.

The frozen ABI fixture is read in memory; no frozen source/build/ROM is edited.
Synthetic I4 pixels verify transforms/cache behavior, not Persian typography.
"""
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
RUNTIME = ROOT / 'native/oot_v7/ootfa_v7_runtime.inc'

MATRIX = r'''
static void cluster_row_matrix(void) {
    PlayState play;
    MessageContext* msg = &play.msgCtx;
    Gfx* gfx = NULL;
    int i;
    int delta;
    u8 snapshot[sizeof(msg->font.charTexBuf)];
    fresh_play(&play);
    decode_name(&play, "f", 0, 120, 16, 60, 0, 0);
    decode_name(&play, "T", 1, 60, 16, 20, 2, 128);
    delta = 60 - reference_occupied("f") + 20 - reference_occupied("T");
    memcpy(snapshot, msg->font.charTexBuf, sizeof(snapshot));
    for (i = 0; i < 3; i++) {
        u8 wire[] = {3, 1, 0, (u8)i, 20, (u8)(16 - sOotfaV7GlyphRowShift[i])};
        int before = drawCalls;
        msg->msgBufPos = 0;
        memcpy(msg->font.msgBuf, wire, sizeof(wire));
        loadedCode = 12345;
        assert(OotfaV6_DecodeEscape(msg, (s16)(10+i), 119*128) == 1);
        assert(msg->msgBufPos == 6 && msg->msgBufDecoded[10+i] == MESSAGE_CHAR_SPACE);
        assert(loadedCode == 12345);
        assert(memcmp(snapshot, msg->font.charTexBuf, sizeof(snapshot)) == 0);
        assert(OotfaV6_DrawPosition(&play, (s16)(10+i), 119*128, &gfx) == 1);
        assert(drawCalls == before + 1);
        assert(drawnX == 40 + 20 + delta);
        assert(drawnY == testBoxY + OotfaV6_TopInset() + wire[5]);
        assert(drawnTexture == sOotfaV6Atlas + i*128);
        assert(coloredRight <= 40 + 20 + delta + sOotfaV6GlyphInk[i][2]);
    }
    /* Same encoded Y but a different recovered row must not shrink. */
    set_glyph(14, 0, 20, 16);
    assert(OotfaV6_DrawPosition(&play, 14, 0, &gfx) == 1);
    assert(drawnX == 60);
    /* A row with no reserves remains at its original X. */
    set_glyph(15, 2, 20, 31);
    assert(OotfaV6_DrawPosition(&play, 15, 0, &gfx) == 1);
    assert(drawnX == 60);
    /* Replaying the draw cannot accumulate the earlier name shifts. */
    assert(OotfaV6_DrawPosition(&play, 10, 0, &gfx) == 1);
    assert(drawnX == 40 + 20 + delta);
    assert(memcmp(snapshot, msg->font.charTexBuf, sizeof(snapshot)) == 0);
}

static void cluster_numeric_and_icon_matrix(void) {
    PlayState play;
    MessageContext* msg = &play.msgCtx;
    Gfx* gfx = NULL;
    u8 anchor[] = {3,2,0,120,16,50,MESSAGE_TIME,MESSAGE_END};
    u8 icon[] = {3,3,0x9F,20,18,0};
    int actual;
    fresh_play(&play);
    memcpy(msg->font.msgBuf, anchor, sizeof(anchor));
    assert(OotfaV6_DecodeEscape(msg, 0, 0) == 2);
    assert(OotfaV6_CheckDecode(msg, 0, 0));
    memcpy(msg->msgBufDecoded, "23:59", 5);
    assert(OotfaV6_EndNumber(msg, 5));
    actual = reference_occupied("23:59");
    set_glyph(10, 2, 20, 15);
    assert(OotfaV6_DrawPosition(&play, 10, 0, &gfx) == 1);
    assert(drawnX == 60 + 50 - actual);
    fresh_play(&play);
    sOotfaV6Compact = true;
    sOotfaV6IconOffset = 2;
    testExpectedScale = 75;
    testExpectedTop = 4;
    testExpectedHeight = 60;
    decode_name(&play, "f", 0, 120, 16, 60, 0, 0);
    actual = reference_occupied("f");
    set_glyph(10, 0, 20, 17);
    assert(OotfaV6_DrawPosition(&play, 10, 128, &gfx) == 1);
    assert(drawnX == 60 + 60 - actual);
    msg->msgBufPos = 0;
    memcpy(msg->font.msgBuf, icon, sizeof(icon));
    assert(OotfaV6_DecodeEscape(msg, 11, 128) == 3);
    assert(OotfaV6_DrawPosition(&play, 11, 128, &gfx) == 2);
    assert(drawnX == 60 + 60 - actual);
    assert(drawnY == testBoxY + 4 + 18);
    assert(drawnTexture == msg->font.charTexBuf + 128);
}

static void cluster_malformed_recovery_matrix(void) {
    PlayState play;
    MessageContext* msg = &play.msgCtx;
    Gfx* gfx = NULL;
    u8 descriptor[] = {3,1,0,0,20,0};
    int before;
    fresh_play(&play);
    memcpy(msg->font.msgBuf, descriptor, sizeof(descriptor));
    /* Valid pixels but negative recovered row: signed -1 must not wrap. */
    assert(OotfaV6_DecodeEscape(msg, 0, 0) == -1);
    assert(msg->msgBufPos == 0);
    set_glyph(0, 0, 20, 0);
    before = drawCalls;
    assert(OotfaV6_DrawPosition(&play, 0, 0, &gfx) == 1);
    assert(sOotfaV6DecodeError && drawCalls == before);
    fresh_play(&play);
    /* Recovered row is legal but occupied pixels exceed the 64px box. */
    descriptor[3] = 2;
    descriptor[5] = 54;
    memcpy(msg->font.msgBuf, descriptor, sizeof(descriptor));
    assert(OotfaV6_DecodeEscape(msg, 0, 0) == -1);
    set_glyph(0, 2, 20, 54);
    before = drawCalls;
    assert(OotfaV6_DrawPosition(&play, 0, 0, &gfx) == 1);
    assert(sOotfaV6DecodeError && drawCalls == before);
    fresh_play(&play);
    descriptor[5] = 16;
    memcpy(msg->font.msgBuf, descriptor, sizeof(descriptor));
    assert(OotfaV6_DecodeEscape(msg, 0, 0) == 1);
    assert(OotfaV6_DrawPosition(&play, 0, 0, &gfx) == 1);
    assert(!sOotfaV6DecodeError);
}

int main(void) {
    initialize_fixture();
    cluster_row_matrix();
    cluster_numeric_and_icon_matrix();
    cluster_malformed_recovery_matrix();
    puts("independent native cluster rows/cache/pixels/malformed/recovery passed");
    return 0;
}
'''


class IndependentNativeClusterRuntime(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not RUNTIME.exists():
            raise RuntimeError('New native v7 include is required; missing is not a passing test')
        cls.compiler = shutil.which('cc')
        if not cls.compiler:
            raise RuntimeError('C99 compiler required')
        parent = ROOT / 'private/reviews/cluster-contract-20261103'
        parent.mkdir(parents=True, exist_ok=True)
        cls.evidence = Path(tempfile.mkdtemp(prefix='native-',dir=parent))
        source = FROZEN.read_text()
        old_include = '#include "ootfa_v6_runtime.inc"'
        if source.count(old_include) != 1 or source.count('int main(void) {') != 1:
            raise RuntimeError('Frozen ABI fixture anchors changed')
        source = source.replace('typedef uint8_t u8;', 'typedef uint8_t u8;\ntypedef int8_t s8;',1)
        source = source.replace(old_include,
            'static const s8 sOotfaV7GlyphRowShift[OOTFA_V6_GLYPH_COUNT] = {-1,0,1};\n'
            + '#include "' + str(RUNTIME) + '"',1)
        source = source.replace('int main(void) {','int frozen_baseline_main(void) {',1)
        cls.source = cls.evidence / 'independent-matrix.c'
        cls.source.write_text(source + '\n' + MATRIX)
        cls.manifest = {'runtime':str(RUNTIME.relative_to(ROOT)),
                        'runtime_sha256':hashlib.sha256(RUNTIME.read_bytes()).hexdigest(),
                        'fixture_sha256':hashlib.sha256(FROZEN.read_bytes()).hexdigest(),
                        'scope':'synthetic I4 exact native include; no ROM/device acceptance',
                        'commands':[]}

    def run_matrix(self,sanitized,bearing=1):
        label = ('asan-ubsan' if sanitized else 'strict-c99') + f'-bearing{bearing}'
        source = self.source
        if bearing == 2:
            source = self.evidence / 'independent-matrix-bearing2.c'
            text = self.source.read_text().replace('= {-1,0,1};', '= {-1,0,2};')
            text = text.replace('set_glyph(10, 2, 20, 15);', 'set_glyph(10, 2, 20, 14);')
            source.write_text(text)
        binary = self.evidence / label
        command = [self.compiler,'-std=c99','-Wall','-Wextra','-Werror','-pedantic']
        if sanitized:
            command += ['-fsanitize=address,undefined','-fno-omit-frame-pointer','-g']
        command += [str(source),'-o',str(binary)]
        for phase,argv in (('compile',command),('run',[str(binary)])):
            result = subprocess.run(argv,cwd=ROOT,env=os.environ.copy(),capture_output=True,text=True,timeout=60)
            (self.evidence / f'{label}-{phase}.stdout').write_text(result.stdout)
            (self.evidence / f'{label}-{phase}.stderr').write_text(result.stderr)
            self.manifest['commands'].append({'name':f'{label}-{phase}','argv':argv,'exit_code':result.returncode})
            (self.evidence / 'manifest.json').write_text(json.dumps(self.manifest,indent=2)+'\n')
            self.assertEqual(result.returncode,0,f'{label}-{phase}: {self.evidence}\n{result.stdout}\n{result.stderr}')
        self.assertIn('independent native cluster rows/cache/pixels/malformed/recovery passed',result.stdout)

    def test_strict_c99(self):
        self.run_matrix(False)

    def test_asan_ubsan(self):
        self.run_matrix(True)

    def test_real_11px_bearing_two_c99_and_sanitizers(self):
        self.run_matrix(False, bearing=2)
        self.run_matrix(True, bearing=2)


if __name__ == '__main__':
    unittest.main()

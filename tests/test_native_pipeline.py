"""Exercise real Python authoring outputs through the C runtime boundary.

These are host integration checks, not tests of an N64 ROM or the game's
message adapter. No Nintendo text, ROM fixtures or game assets are used.
"""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from ootfa.font import compile_font
from ootfa.layout import compile_layout


ROOT = Path(__file__).resolve().parents[1]
CC = shutil.which("cc")

RUNNER = r'''
#include "ootfa_renderer.h"
#include "layout.h"
#include <stdio.h>
#include <stdlib.h>

typedef struct {
    const uint8_t *atlas;
    unsigned int phase;
} Log;

static void log_glyph(void *user, const uint8_t *texture, int16_t x,
                      int16_t y, uint16_t glyph_index) {
    Log *log = user;
    unsigned int sum = 0u;
    size_t i;
    for (i = 0u; i < OOTFA_GLYPH_BYTES; ++i) {
        sum += texture[i];
    }
    printf("%u %u %d %d %td %u\n", log->phase,
           (unsigned int)glyph_index, (int)x, (int)y,
           texture - log->atlas, sum);
}

int main(int argc, char **argv) {
    FILE *file;
    long file_size;
    uint8_t *atlas;
    Log log;
    OotfaResult result;
    if (argc != 2) {
        return 2;
    }
    file = fopen(argv[1], "rb");
    if (file == NULL) {
        return 3;
    }
    if (fseek(file, 0, SEEK_END) != 0 || (file_size = ftell(file)) <= 0 ||
        file_size > 8L * 1024L * 1024L || fseek(file, 0, SEEK_SET) != 0) {
        fclose(file);
        return 4;
    }
    atlas = malloc((size_t)file_size);
    if (atlas == NULL) {
        fclose(file);
        return 5;
    }
    if (fread(atlas, 1u, (size_t)file_size, file) != (size_t)file_size) {
        free(atlas);
        fclose(file);
        return 6;
    }
    fclose(file);
    log.atlas = atlas;
    log.phase = 1u;
    result = ootfa_draw(&ootfa_sample_layout, atlas, (size_t)file_size,
                        1u, log_glyph, &log);
    if (result != OOTFA_OK) {
        free(atlas);
        return 7;
    }
    log.phase = 2u;
    result = ootfa_draw(&ootfa_sample_layout, atlas, (size_t)file_size,
                        ootfa_sample_layout.cluster_count, log_glyph, &log);
    free(atlas);
    return result == OOTFA_OK ? 0 : 8;
}
'''


@unittest.skipUnless(CC, "A host C compiler is required for the native pipeline check")
class NativePipelineTests(unittest.TestCase):
    def test_generated_font_and_layout_render_in_c(self):
        lines = ["سلام", "روپیه: ۱۲۳", "های‌رول", "دکمه A"]
        with tempfile.TemporaryDirectory(prefix="ootfa-native-pipeline-") as temp:
            output = Path(temp)
            font = compile_font(ROOT / "assets/fonts/Vazirmatn-Regular.ttf", output, lines)
            layout = compile_layout(font, lines, output, width=256, line_height=24)
            self.assertEqual(layout, json.loads((output / "layout.json").read_text()))
            (output / "runner.c").write_text(RUNNER, encoding="utf-8")
            executable = output / "renderer-test"
            compile_result = subprocess.run(
                [CC, "-std=c99", "-Wall", "-Wextra", "-Werror", "-pedantic",
                 "-I", str(ROOT / "native"), "-I", str(output),
                 str(ROOT / "native/ootfa_renderer.c"), str(output / "runner.c"),
                 "-o", str(executable)],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(compile_result.returncode, 0, compile_result.stderr)
            result = subprocess.run(
                [str(executable), str(output / "glyphs.i4")],
                capture_output=True, text=True, timeout=10,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            actual = [tuple(map(int, line.split())) for line in result.stdout.splitlines()]
            atlas = (output / "glyphs.i4").read_bytes()
            self.assertEqual(len(atlas), font["glyph_count"] * 128)

            records = layout["glyphs"]
            # No missing reveal steps for ZWNJ: the emitted native ranks are
            # dense, and the first Persian letter is on the line's right edge.
            self.assertEqual(sorted(r["reveal_order"] for r in records),
                             list(range(layout["cluster_count"])))
            first = [r for r in records if r["reveal_order"] == 0]
            self.assertEqual(len(first), 1)
            self.assertEqual(first[0]["x"], max(r["x"] for r in records if r["y"] == 0))
            expected = []
            for phase, selected in ((1, first), (2, records)):
                for record in selected:
                    offset = record["glyph_index"] * 128
                    expected.append((phase, record["glyph_index"], record["x"], record["y"],
                                     offset, sum(atlas[offset:offset + 128])))
            self.assertEqual(actual, expected)
            self.assertTrue(any(record[-1] > 0 for record in actual))


if __name__ == "__main__":
    unittest.main()

"""Exercise exact pinned retail numeric handlers with the opt-in v6 adapter.

Only extraction and test code is versioned. Retail C, original stock-font pixels,
compiled fixtures and all logs stay in ignored private/reviews directories.
Expected strings use Python decimal formatting and integer arithmetic rather
than a second implementation of the retail repeated-subtraction decoder.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SOURCE_SHA256 = "3fa1499928a708a90981aeeffc923eaf339bb36fd022ebb4e5ea8a286fecc161"
SOURCE = ROOT / "private/builds/restored-20261030/zelda-oot-reference/src/code/z_message.c"
START = "            } else if (curChar == MESSAGE_MARATHON_TIME || curChar == MESSAGE_RACE_TIME) {"
END = "            } else if (curChar == MESSAGE_ITEM_ICON) {"


def _cases():
    rows = []

    def add(opcode, value=0, *, index=0, high=0, daytime=0, age=7, slots=0, expected=None, label=""):
        rows.append({"label": label or f"{opcode}-{index}-{value}-{high}-{daytime}-{age}",
                     "opcode": opcode, "index": index, "value": value, "high": high,
                     "daytime": daytime, "age": age, "slots": slots, "expected": expected})

    for opcode, slots, values in (
            ("MESSAGE_TOKENS", 3, (0, 1, 9, 10, 99, 100, 999)),
            ("MESSAGE_POINTS", 4, (0, 1, 9, 10, 99, 100, 999, 1000, 9999)),
            ("MESSAGE_FISH_INFO", 2, (0, 1, 9, 10, 99))):
        for value in values:
            add(opcode, value, slots=slots, expected=str(value))
    for opcode in ("MESSAGE_RACE_TIME", "MESSAGE_MARATHON_TIME"):
        for value in (0, 1, 9, 59, 60, 599, 600, 5998, 5999):
            add(opcode, value, slots=6, expected=f'{value // 60:02d}"{value % 60:02d}"')
    for daytime in (0, 1, 45, 46, 0x3FFF, 0x4000, 0x7FFF, 0x8000, 0xBFFF, 0xC000, 0xFFFF):
        minute = daytime * 1440 // 65536
        add("MESSAGE_TIME", daytime=daytime, slots=5, expected=f"{minute // 60:02d}:{minute % 60:02d}")
    for index in (0, 1):
        for high in (0, 1, 9, 10, 99, 100, 999, 1000, 9999, 0xABCD0064):
            add("MESSAGE_HIGHSCORE", index=index, high=high, slots=4, expected=str(high & 65535))
    for index in (3, 4, 6):
        for high in (0, 1, 9, 59, 60, 5999, 0xFFFF0001):
            seconds = high & 65535
            add("MESSAGE_HIGHSCORE", index=index, high=high, slots=6,
                expected=f'{seconds // 60:02d}"{seconds % 60:02d}"')
    for child in (0, 1, 10, 25, 50, 72, 100, 127):
        adult = 127 - child
        packed = ((adult | 0x80) << 24) | 0x0080FF80 | child
        for age, length in ((7, child), (17, adult)):
            # 0.0036 == 9/2500; use exact rational rounding independently of
            # the retail float expression and the repeated-subtraction loop.
            weight = (length * length * 9 + 1250) // 2500
            add("MESSAGE_HIGHSCORE", index=2, high=packed, age=age,
                slots=4, expected=str(weight))
    for age in (7, 17):
        add("MESSAGE_HIGHSCORE", index=2, high=0xFFFFFFFF, age=age, slots=4, expected="58")
    for opcode, values in (
            ("MESSAGE_TOKENS", (-32768, -1, 1000, 32767)),
            ("MESSAGE_POINTS", (-1, 10000, 2147483647)),
            ("MESSAGE_FISH_INFO", (-1, 100, 32767)),
            ("MESSAGE_RACE_TIME", (-32768, -1, 6000, 32767)),
            ("MESSAGE_MARATHON_TIME", (-32768, -1, 6000, 32767))):
        for value in values:
            add(opcode, value)
    for index in (0, 1, 3, 4, 6):
        for high in ((10000, 65535, 0xFFFFFFFF) if index < 2 else (6000, 65535, 0xFFFFFFFF)):
            add("MESSAGE_HIGHSCORE", index=index, high=high)
    for index in (5, 7, 255):
        add("MESSAGE_HIGHSCORE", index=index, high=999)
    return rows


# This wrapper is original test code. The exact unmodified retail else-if block
# is included from a separately generated private file at STOCK_BLOCK below.
WRAPPER = r'''
#include <stdlib.h>
#define main fixture_existing_runtime_main
#define Font_LoadChar fixture_original_font_load
#include "RUNTIME_FILE"
#undef Font_LoadChar
#undef main

typedef float f32;
enum { HS_HBA, HS_POE_POINTS, HS_FISHING, HS_HORSE_RACE, HS_MARATHON, HS_UNK_05, HS_DAMPE_RACE };
static s32 fixtureAge;
#define LINK_AGE_IN_YEARS fixtureAge
#define YEARS_CHILD 7
#define PLATFORM_IQUE 0
#define PRINTF(...) ((void)0)
#define SQ(value) ((value) * (value))
#define MSG_BUF OotfaV6_Raw(font)
#define MSG_BUF_DECODED (msgCtx->msgBufDecoded)
static s32 fixtureLoadCount;
static u8 fixtureLoadCodes[120];
static s32 fixtureLoadPositions[120];
static const char* fixtureCase = "setup";
#define REQUIRE(condition) do { if (!(condition)) { \
    fprintf(stderr, "numeric handler failure: %s line %d: %s\n", fixtureCase, __LINE__, #condition); \
    abort(); } } while (0)

static void fixture_observed_font_load(Font* font, u8 code, s32 position) {
    REQUIRE(fixtureLoadCount < 120);
    fixtureLoadCodes[fixtureLoadCount] = code;
    fixtureLoadPositions[fixtureLoadCount++] = position;
    fixture_original_font_load(font, code, position);
}
#define Font_LoadChar fixture_observed_font_load

static int execute_stock_numeric(PlayState* play, s16* decoded, s32* cache) {
    MessageContext* msgCtx = &play->msgCtx;
    Font* font = &msgCtx->font;
    s32 charTexIdx = *cache;
    s16 decodedBufPos = *decoded;
    s16 i;
    s16 digits[4];
    s16 loadChar;
    u16 value;
    u8 curChar;
    /* Match the v6 pre-DMA hook: a refusal precedes even the stock decoded
     * control-byte assignment, and must perform no font load or buffer write. */
    if (!OotfaV6_CheckDecode(msgCtx, decodedBufPos, charTexIdx)) return 0;
    curChar = MSG_BUF_DECODED[decodedBufPos] = MSG_BUF[msgCtx->msgBufPos];
    if (0) {
#include "STOCK_BLOCK"
    }
    /* Same footer placement as the adapter: stock leaves decodedBufPos on
     * the final emitted cell, before the common decoded/raw increments. */
    if (!OotfaV6_EndNumber(msgCtx, decodedBufPos + 1)) return -1;
    decodedBufPos++;
    msgCtx->msgBufPos++;
    *decoded = decodedBufPos;
    *cache = charTexIdx;
    return 1;
}
#undef Font_LoadChar

typedef struct {
    const char* label;
    u8 opcode;
    u8 index;
    s32 value;
    u32 high;
    u16 daytime;
    s32 age;
    u8 slots;
    const char* expected;
} NumericCase;
static const NumericCase cases[] = {
CASE_ROWS
};

static void begin_case(PlayState* play, const NumericCase* test, s16 decodedStart) {
    MessageContext* msg;
    u8* raw;
    u8 anchor[9] = {3, 2, 0, 10, 0, 100, 0, MESSAGE_END, MESSAGE_END};
    fixtureCase = test->label;
    memset(&gSaveContext, 0, sizeof(gSaveContext));
    fresh_play(play);
    msg = &play->msgCtx;
    fixtureAge = test->age;
    gSaveContext.save.info.inventory.gsTokens = (s16)test->value;
    gSaveContext.minigameScore = test->value;
    gSaveContext.timerSeconds = (s16)test->value;
    gSaveContext.subTimerSeconds = (s16)test->value;
    gSaveContext.save.dayTime = test->daytime;
    if (test->index < 7) gSaveContext.highScores[test->index] = test->high;
    anchor[6] = test->opcode;
    if (test->opcode == MESSAGE_HIGHSCORE) anchor[7] = test->index;
    sOotfaV6RawLength = test->opcode == MESSAGE_HIGHSCORE ? 9 : 8;
    raw = OotfaV6_Raw(&msg->font);
    memcpy(raw, anchor, sOotfaV6RawLength);
    memset(msg->font.charTexBuf, 0xA5, sizeof(msg->font.charTexBuf));
    memset(msg->msgBufDecoded, 0xA5, sizeof(msg->msgBufDecoded));
    fixtureLoadCount = 0;
    loadedCode = -123;
    REQUIRE(OotfaV6_DecodeEscape(msg, decodedStart, 0) == 2);
    REQUIRE(msg->msgBufPos == 6 && fixtureLoadCount == 0 && loadedCode == -123);
}

static void require_fill(const u8* bytes, size_t length) {
    size_t index;
    for (index = 0; index < length; ++index) REQUIRE(bytes[index] == 0xA5);
}

static void require_rejected(const NumericCase* test, s16 decodedStart, s32 cacheStart) {
    PlayState play;
    s16 decoded = decodedStart;
    s32 cache = cacheStart;
    /* Anchor placement itself needs a valid slot; the pre-DMA check receives
     * the independent malformed decoded/cache positions below. */
    begin_case(&play, test, 0);
    REQUIRE(execute_stock_numeric(&play, &decoded, &cache) == 0);
    REQUIRE(decoded == decodedStart && cache == cacheStart);
    REQUIRE(play.msgCtx.msgBufPos == 6);
    REQUIRE(fixtureLoadCount == 0 && loadedCode == -123);
    require_fill(play.msgCtx.font.charTexBuf, sizeof(play.msgCtx.font.charTexBuf));
    require_fill(play.msgCtx.msgBufDecoded, sizeof(play.msgCtx.msgBufDecoded));
}

static void require_valid(const NumericCase* test, s16 decodedStart, s32 cacheStart) {
    PlayState play;
    MessageContext* msg = &play.msgCtx;
    s16 decoded = decodedStart;
    s32 cache = cacheStart;
    size_t length = strlen(test->expected);
    size_t index;
    begin_case(&play, test, decodedStart);
    REQUIRE(execute_stock_numeric(&play, &decoded, &cache) == 1);
    REQUIRE(decoded == decodedStart + (s16)length);
    REQUIRE(cache == cacheStart + (s32)length * 128);
    REQUIRE(fixtureLoadCount == (s32)length);
    REQUIRE(msg->msgBufPos == (test->opcode == MESSAGE_HIGHSCORE ? 8 : 7));
    REQUIRE(memcmp(msg->msgBufDecoded + decodedStart, test->expected, length) == 0);
    require_fill(msg->msgBufDecoded, (size_t)decodedStart);
    require_fill(msg->msgBufDecoded + decoded, sizeof(msg->msgBufDecoded) - (size_t)decoded);
    require_fill(msg->font.charTexBuf, (size_t)cacheStart);
    require_fill(msg->font.charTexBuf + cache, sizeof(msg->font.charTexBuf) - (size_t)cache);
    for (index = 0; index < length; ++index) {
        u8 code = (u8)(test->expected[index] - ' ');
        REQUIRE(fixtureLoadCodes[index] == code);
        REQUIRE(fixtureLoadPositions[index] == cacheStart + (s32)index * 128);
        REQUIRE(memcmp(msg->font.charTexBuf + cacheStart + index * 128,
                       sOotfaV6StockPixels + code * 128, 128) == 0);
        REQUIRE(sOotfaV6Positions[decodedStart + index].kind == OOTFA_V6_DYNAMIC);
        REQUIRE(sOotfaV6Positions[decodedStart + index].run == 0);
    }
    REQUIRE(sOotfaV6PendingRun == -1);
    /* The existing independent oracle scans the real I4 pixels, rather than
     * trusting the adapter's generated ink bounds or its EndRun formula. */
    REQUIRE(sOotfaV6Runs[0].actual == reference_occupied(test->expected));
}

static void missing_and_changed_operands(void) {
    const NumericCase* test = NULL;
    PlayState play;
    s16 decoded = 0;
    s32 cache = 0;
    size_t index;
    for (index = 0; index < ARRAY_COUNT(cases); ++index) {
        if (cases[index].opcode == MESSAGE_HIGHSCORE && cases[index].expected) {
            test = &cases[index];
            break;
        }
    }
    REQUIRE(test != NULL);
    begin_case(&play, test, 0);
    sOotfaV6RawLength = 7; /* opcode present, mandatory highscore operand absent */
    REQUIRE(execute_stock_numeric(&play, &decoded, &cache) == 0);
    REQUIRE(fixtureLoadCount == 0 && loadedCode == -123);
    require_fill(play.msgCtx.font.charTexBuf, sizeof(play.msgCtx.font.charTexBuf));
    require_fill(play.msgCtx.msgBufDecoded, sizeof(play.msgCtx.msgBufDecoded));
    begin_case(&play, test, 0);
    OotfaV6_Raw(&play.msgCtx.font)[6] = MESSAGE_POINTS; /* does not match the pending anchor */
    REQUIRE(execute_stock_numeric(&play, &decoded, &cache) == 0);
    REQUIRE(fixtureLoadCount == 0 && loadedCode == -123);
    require_fill(play.msgCtx.msgBufDecoded, sizeof(play.msgCtx.msgBufDecoded));
}

int main(void) {
    size_t index;
    unsigned valid = 0;
    unsigned rejected = 0;
    initialize_fixture();
    for (index = 0; index < ARRAY_COUNT(cases); ++index) {
        const NumericCase* test = &cases[index];
        if (!test->expected) {
            require_rejected(test, 0, 0);
            rejected++;
            continue;
        }
        require_valid(test, 0, 0);
        require_valid(test, (s16)(200 - test->slots), 0);
        require_valid(test, 0, (120 - test->slots) * 128);
        require_valid(test, (s16)(200 - test->slots), (120 - test->slots) * 128);
        require_rejected(test, (s16)(201 - test->slots), 0);
        require_rejected(test, 0, (121 - test->slots) * 128);
        require_rejected(test, -1, 0);
        require_rejected(test, 200, 0);
        require_rejected(test, 0, -128);
        require_rejected(test, 0, 1);
        require_rejected(test, 0, 121 * 128);
        valid++;
    }
    missing_and_changed_operands();
    printf("exact retail numeric handlers + V6 EndNumber passed: %u valid cases x4 boundaries, %u malformed cases; pre-DMA refusals verified\n",
           valid, rejected);
    return 0;
}
'''


class ActualStockNumericHandlerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not SOURCE.is_file() or not (ROOT / "private/base-us-10.z64").is_file():
            raise unittest.SkipTest("Private pinned message source/original stock-font ROM unavailable")
        cls.compiler = shutil.which("cc")
        if cls.compiler is None:
            raise RuntimeError("A C99 compiler is required")
        source_bytes = SOURCE.read_bytes()
        if hashlib.sha256(source_bytes).hexdigest() != SOURCE_SHA256:
            raise ValueError("Present message source differs from the pinned pristine revision")
        source = source_bytes.decode("utf-8")
        if source.count(START) != 1 or source.count(END) != 1:
            raise ValueError("Exact English numeric handler extraction anchors changed")
        block = source[source.index(START):source.index(END)]
        reviews = ROOT / "private/reviews"
        reviews.mkdir(parents=True, exist_ok=True)
        cls.evidence = Path(tempfile.mkdtemp(prefix="v6-actual-numeric-handlers-", dir=reviews))
        # Reuse only the private ROM/pixel extractor; expected numeric values
        # and the stock-handler extraction are independently defined here.
        spec = importlib.util.spec_from_file_location("ootfa_v6_numeric_pixel_fixture", HERE / "test_runtime_pixels.py")
        pixel_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(pixel_module)
        pixel_manifest = pixel_module.create_fixture(cls.evidence / "actual-pixels")
        block_path = cls.evidence / "retail_numeric_handlers.inc"
        block_path.write_text(block, encoding="utf-8")
        rows = _cases()
        c_rows = []
        for row in rows:
            expected = "NULL" if row["expected"] is None else json.dumps(row["expected"])
            c_rows.append("    {%s, %s, %d, %d, 0x%08xU, %d, %d, %d, %s}" % (
                json.dumps(row["label"]), row["opcode"], row["index"], row["value"], row["high"],
                row["daytime"], row["age"], row["slots"], expected))
        fixture = WRAPPER.replace("RUNTIME_FILE", str(HERE / "test_runtime.c"))
        fixture = fixture.replace("STOCK_BLOCK", str(block_path)).replace("CASE_ROWS", ",\n".join(c_rows))
        cls.fixture = cls.evidence / "fixture.c"
        cls.fixture.write_text(fixture, encoding="utf-8")
        cls.manifest = {
            "format": "ootfa-v6-actual-retail-numeric-handlers-v1", "source_sha256": SOURCE_SHA256,
            "source_revision": "14759abf9abb4295de142cdc1452998630ea70fb",
            "retail_block_sha256": hashlib.sha256(block.encode()).hexdigest(),
            "runtime_sha256": hashlib.sha256((HERE / "ootfa_v6_runtime.inc").read_bytes()).hexdigest(),
            "existing_test_runtime_sha256": hashlib.sha256((HERE / "test_runtime.c").read_bytes()).hexdigest(),
            "private_fixture_sha256": hashlib.sha256(fixture.encode()).hexdigest(),
            "actual_pixel_fixture": pixel_manifest, "cases": rows,
            "scope": "Host execution of exact stock handlers, pre-DMA guard and V6 EndNumber; game build and emulator unrun",
            "commands": [],
        }
        cls._save_manifest()

    @classmethod
    def _save_manifest(cls):
        (cls.evidence / "manifest.json").write_text(json.dumps(cls.manifest, indent=2) + "\n")

    def _command(self, label, command):
        environment = os.environ.copy()
        environment["ASAN_OPTIONS"] = "detect_leaks=1:halt_on_error=1"
        environment["UBSAN_OPTIONS"] = "halt_on_error=1:print_stacktrace=1"
        completed = subprocess.run(command, cwd=ROOT, capture_output=True, text=True,
                                   timeout=60, env=environment, check=False)
        (self.evidence / f"{label}.stdout").write_text(completed.stdout)
        (self.evidence / f"{label}.stderr").write_text(completed.stderr)
        self.manifest["commands"].append({"name": label, "argv": command, "exit_code": completed.returncode})
        self._save_manifest()
        self.assertEqual(completed.returncode, 0,
                         f"{label} failed; evidence: {self.evidence}\n{completed.stdout}\n{completed.stderr}")
        return completed

    def _run(self, sanitized):
        label = "asan-ubsan" if sanitized else "strict-c99"
        binary = self.evidence / label
        command = [self.compiler, "-std=c99", "-Wall", "-Wextra", "-Werror", "-pedantic",
                   f'-DOOTFA_V6_PIXEL_FIXTURE="{self.manifest["actual_pixel_fixture"]["header"]}"']
        if sanitized:
            command += ["-fsanitize=address,undefined", "-fno-omit-frame-pointer", "-g", "-fno-pie", "-no-pie"]
        command += [str(self.fixture), "-o", str(binary)]
        self._command(label + "-compile", command)
        completed = self._command(label + "-run", [str(binary)])
        self.assertIn("exact retail numeric handlers + V6 EndNumber passed", completed.stdout)

    def test_exact_stock_handlers_strict_c99(self):
        self._run(False)

    def test_exact_stock_handlers_asan_ubsan(self):
        self._run(True)


if __name__ == "__main__":
    unittest.main()

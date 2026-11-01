#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "core.inc"

int main(void) {
    unsigned int state = 8312;
    unsigned char ids[8], decoded[8], raw[8], original[8], length, cursor;
    struct { unsigned char before; unsigned char raw[8]; unsigned char after; } guarded;
    OotfaNameRun run;
    int i, j, n;
    guarded.before = 0xA5; guarded.after = 0x5A;
    for (n = 0; n < 10000; n++) {
        state = state * 1664525U + 1013904223U;
        length = state % 9;
        for (i = 0; i < length; i++) {
            state = state * 1664525U + 1013904223U;
            ids[i] = 1 + state % 102;
        }
        assert(OotfaName_Encode(ids, length, guarded.raw) == 1);
        assert(OotfaName_Decode(guarded.raw, decoded, &cursor) == 1);
        assert(length == cursor);
        for (i = 0; i < length; i++) assert(ids[i] == decoded[i]);
        assert(guarded.before == 0xA5 && guarded.after == 0x5A);
        assert(OotfaName_Shape(guarded.raw, 0, &run) == 1);
        assert(run.count <= 8 && run.width == run.count * 8);
        for (i = 0; i < run.count; i++) {
            assert(run.glyphs[i].logicalIndex < length);
            assert(run.glyphs[i].code < 412);
            assert(run.glyphs[i].x == i * 8);
        }
    }
    for (i = 0; i < 0xEC; i++) {
        memset(raw, 0xDF, 8); raw[0] = (unsigned char)i;
        memcpy(original, raw, 8);
        assert(OotfaName_Decode(raw, decoded, &length) == 0);
        assert(OotfaName_Shape(raw, 0, &run) == 0);
        assert(memcmp(raw, original, 8) == 0);
    }
    memset(raw, 0xFF, 8); raw[0] = 0xF0;
    assert(OotfaName_Decode(raw, decoded, &length) == -1 && length == 0);
    for (j = 0; j < 8; j++) assert(decoded[j] == 0);
    ids[0] = 33; ids[1] = 33; ids[2] = 33;
    assert(OotfaName_Encode(ids, 3, raw) == 1);
    assert(OotfaName_Shape(raw, 0, &run) == 1);
    assert(run.glyphs[0].code == 33 * 4 + 1 && run.glyphs[1].code == 33 * 4 + 3 &&
           run.glyphs[2].code == 33 * 4 + 2);
    assert(OotfaName_CursorX(raw, 0, 0) == 24 && OotfaName_CursorX(raw, 0, 3) == 0);
    cursor = 1;
    assert(OotfaName_Insert(raw, &cursor, 35) == 1 && cursor == 2);
    assert(OotfaName_Decode(raw, decoded, &length) == 1 && length == 4 && decoded[1] == 35);
    assert(OotfaName_Backspace(raw, &cursor) == 1 && cursor == 1);
    assert(OotfaName_Decode(raw, decoded, &length) == 1 && length == 3);
    assert(OotfaName_ValidForSave(raw));
    ids[0] = 1; ids[1] = 35;
    assert(OotfaName_Encode(ids, 2, raw) == 1 && !OotfaName_ValidForSave(raw));
    assert(OotfaName_Encode(ids, 0, raw) == 1 && !OotfaName_ValidForSave(raw));
    assert(OotfaName_CursorX(raw, 0, 0) == 0 && OotfaName_CursorX(raw, 0, 1) == -1);
    cursor = 0;
    assert(OotfaName_Backspace(raw, &cursor) == 0);
    assert(OotfaName_Insert(raw, &cursor, 0) == -1);
    ids[0] = 103;
    memcpy(original, raw, 8);
    assert(OotfaName_Encode(ids, 1, raw) == -1 && memcmp(original, raw, 8) == 0);
    ids[0] = 46; ids[1] = 1; ids[2] = 47;
    assert(OotfaName_Encode(ids, 3, raw) == 1);
    assert(OotfaName_CursorX(raw, 0, 0) == 0 && OotfaName_CursorX(raw, 0, 1) == 8 &&
           OotfaName_CursorX(raw, 0, 2) == 16 && OotfaName_CursorX(raw, 0, 3) == 24);
    puts("name codec/shaping: 10000 roundtrips, legacy preservation, guards and cursor edits passed");
    return 0;
}

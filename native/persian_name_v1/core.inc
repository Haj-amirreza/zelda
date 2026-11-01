#ifndef OOTFA_PERSIAN_NAME_V1_CORE
#define OOTFA_PERSIAN_NAME_V1_CORE
#include "core.h"

/* NTSC valid filename bytes end at EB, including Japanese. F0 is reserved.
 * Untagged input is never interpreted, normalized or rewritten by this module.
 * Return: 1 packed, 0 legacy, -1 malformed. All malformed output is cleared. */
static int OotfaName_IsTagged(const OotfaNameU8 raw[8]) {
    return raw[0] == OOTFA_NAME_MARKER;
}
static int OotfaName_Decode(const OotfaNameU8 raw[8], OotfaNameU8 ids[8], OotfaNameU8* length) {
    int i, k, bit, value, padding;
    *length = 0;
    for (i = 0; i < 8; i++) ids[i] = 0;
    if (!OotfaName_IsTagged(raw)) return 0;
    padding = 0;
    for (i = 0; i < 8; i++) {
        value = 0;
        for (k = 0; k < 7; k++) {
            bit = i * 7 + k;
            value = (value << 1) | ((raw[1 + bit / 8] >> (7 - bit % 8)) & 1);
        }
        if (value >= OOTFA_NAME_ID_COUNT || (padding && value != 0)) {
            for (k = 0; k < 8; k++) ids[k] = 0;
            *length = 0;
            return -1;
        }
        ids[i] = (OotfaNameU8)value;
        if (value == 0) padding = 1;
        else (*length)++;
    }
    return 1;
}
static int OotfaName_Encode(const OotfaNameU8 ids[8], OotfaNameU8 length, OotfaNameU8 raw[8]) {
    OotfaNameU8 temporary[8];
    int i, k, bit;
    if (length > 8) return -1;
    for (i = 0; i < length; i++) if (ids[i] == 0 || ids[i] >= OOTFA_NAME_ID_COUNT) return -1;
    temporary[0] = OOTFA_NAME_MARKER;
    for (i = 1; i < 8; i++) temporary[i] = 0;
    for (i = 0; i < length; i++) {
        for (k = 0; k < 7; k++) {
            bit = i * 7 + k;
            temporary[1 + bit / 8] |= ((ids[i] >> (6 - k)) & 1) << (7 - bit % 8);
        }
    }
    for (i = 0; i < 8; i++) raw[i] = temporary[i];
    return 1;
}
/* Bit1: may connect to previous logical letter; bit2: to next logical letter. */
static int OotfaName_Joining(OotfaNameU8 id) {
    if (id < 2 || (id > 34 && id < 100)) return 0;
    if (id == 100) return 0; /* hamza */
    if (id == 2 || (id >= 11 && id <= 15) || id == 31 || id == 34 || id == 101) return 1;
    return 3;
}
static int OotfaName_Direction(OotfaNameU8 id) {
    if ((id >= 2 && id <= 34) || id >= 100) return 0; /* RTL */
    if (id >= 36 && id <= 97) return 1; /* Latin and digits LTR */
    return -1; /* space, ZWNJ and punctuation are neutral */
}
static int OotfaName_ResolvedDirection(const OotfaNameU8 ids[8], OotfaNameU8 length, int index) {
    int left, right, j, direction;
    direction = OotfaName_Direction(ids[index]);
    if (direction >= 0) return direction;
    left = right = 0;
    for (j = index - 1; j >= 0; j--) if (OotfaName_Direction(ids[j]) >= 0) {
        left = OotfaName_Direction(ids[j]); break;
    }
    for (j = index + 1; j < length; j++) if (OotfaName_Direction(ids[j]) >= 0) {
        right = OotfaName_Direction(ids[j]); break;
    }
    return left == right ? left : 0;
}
static int OotfaName_Shape(const OotfaNameU8 raw[8],
                          const OotfaNameU8 advances[OOTFA_NAME_ID_COUNT][4], OotfaNameRun* run) {
    OotfaNameU8 ids[8], length, forms[8];
    int directions[8];
    int status, i, j, before, after, end, start, index, step;
    OotfaNameGlyph* glyph;
    run->count = 0;
    run->width = 0;
    status = OotfaName_Decode(raw, ids, &length);
    if (status != 1) return status;
    for (i = 0; i < length; i++) {
        before = i > 0 && (OotfaName_Joining(ids[i - 1]) & 2) && (OotfaName_Joining(ids[i]) & 1);
        after = i + 1 < length && (OotfaName_Joining(ids[i]) & 2) && (OotfaName_Joining(ids[i + 1]) & 1);
        forms[i] = (OotfaNameU8)(before + 2 * after);
        directions[i] = OotfaName_ResolvedDirection(ids, length, i);
    }
    /* Names have RTL paragraph direction; reverse run order, retaining the
     * order of each Latin/digit run. ZWNJ has no texture or advance. */
    for (end = length; end > 0; end = start) {
        start = end - 1;
        while (start > 0 && directions[start - 1] == directions[end - 1]) start--;
        step = directions[start] ? 1 : -1;
        index = directions[start] ? start : end - 1;
        for (j = start; j < end; j++, index += step) {
            if (ids[index] == OOTFA_NAME_ZWNJ) continue;
            glyph = &run->glyphs[run->count++];
            glyph->code = ids[index] * 4 + forms[index];
            glyph->logicalIndex = (OotfaNameU8)index;
            glyph->x = run->width;
            glyph->advance = advances != 0 ? advances[ids[index]][forms[index]] : 8;
            if (glyph->advance > 16) { run->count = 0; run->width = 0; return -1; }
            run->width += glyph->advance;
        }
    }
    return 1;
}
/* Logical insertion caret. At a bidi run boundary prefer the following
 * logical glyph's leading edge; an invisible ZWNJ shares that boundary. */
static int OotfaName_CursorX(const OotfaNameU8 raw[8],
                            const OotfaNameU8 advances[OOTFA_NAME_ID_COUNT][4], OotfaNameU8 cursor) {
    OotfaNameU8 ids[8], length;
    OotfaNameRun run;
    int i, next, previous, logical;
    if (OotfaName_Decode(raw, ids, &length) != 1 || cursor > length || OotfaName_Shape(raw, advances, &run) != 1) return -1;
    next = previous = -1;
    for (i = 0; i < run.count; i++) {
        logical = run.glyphs[i].logicalIndex;
        if (logical >= cursor && (next < 0 || logical < run.glyphs[next].logicalIndex)) next = i;
        if (logical < cursor && (previous < 0 || logical > run.glyphs[previous].logicalIndex)) previous = i;
    }
    if (next >= 0) {
        logical = run.glyphs[next].logicalIndex;
        return run.glyphs[next].x + (OotfaName_ResolvedDirection(ids, length, logical) ? 0 : run.glyphs[next].advance);
    }
    if (previous >= 0) {
        logical = run.glyphs[previous].logicalIndex;
        return run.glyphs[previous].x + (OotfaName_ResolvedDirection(ids, length, logical) ? run.glyphs[previous].advance : 0);
    }
    return 0;
}
static int OotfaName_ValidForSave(const OotfaNameU8 raw[8]) {
    OotfaNameU8 ids[8], length;
    int i;
    if (OotfaName_Decode(raw, ids, &length) != 1) return 0;
    for (i = 0; i < length; i++) if (ids[i] != OOTFA_NAME_SPACE && ids[i] != OOTFA_NAME_ZWNJ) return 1;
    return 0;
}
static int OotfaName_Insert(OotfaNameU8 raw[8], OotfaNameU8* cursor, OotfaNameU8 id) {
    OotfaNameU8 ids[8], length;
    int i;
    if (id == 0 || id >= OOTFA_NAME_ID_COUNT || OotfaName_Decode(raw, ids, &length) != 1 || *cursor > length) return -1;
    if (length == 8) return 0;
    for (i = length; i > *cursor; i--) ids[i] = ids[i - 1];
    ids[*cursor] = id;
    (*cursor)++;
    return OotfaName_Encode(ids, (OotfaNameU8)(length + 1), raw);
}
static int OotfaName_Backspace(OotfaNameU8 raw[8], OotfaNameU8* cursor) {
    OotfaNameU8 ids[8], length;
    int i;
    if (OotfaName_Decode(raw, ids, &length) != 1 || *cursor > length) return -1;
    if (*cursor == 0) return 0;
    (*cursor)--;
    for (i = *cursor; i + 1 < length; i++) ids[i] = ids[i + 1];
    return OotfaName_Encode(ids, (OotfaNameU8)(length - 1), raw);
}
#endif

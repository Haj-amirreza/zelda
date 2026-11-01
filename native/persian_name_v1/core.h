#ifndef OOTFA_PERSIAN_NAME_V1_H
#define OOTFA_PERSIAN_NAME_V1_H
/* Standalone, allocation-free, C89-compatible logical name ABI. No game structs. */
typedef unsigned char OotfaNameU8;
typedef unsigned short OotfaNameU16;
typedef short OotfaNameS16;
#define OOTFA_NAME_MARKER 0xF0
#define OOTFA_NAME_CAPACITY 8
#define OOTFA_NAME_ID_COUNT 103
#define OOTFA_NAME_FORM_COUNT 4
#define OOTFA_NAME_ZWNJ 35
#define OOTFA_NAME_SPACE 1
#define OOTFA_NAME_ISOLATED 0
#define OOTFA_NAME_FINAL 1
#define OOTFA_NAME_INITIAL 2
#define OOTFA_NAME_MEDIAL 3
typedef struct {
    OotfaNameU16 code;
    OotfaNameU8 logicalIndex;
    OotfaNameU8 advance;
    OotfaNameU16 x;
} OotfaNameGlyph;
typedef struct {
    OotfaNameU8 count;
    OotfaNameU16 width;
    OotfaNameGlyph glyphs[OOTFA_NAME_CAPACITY];
} OotfaNameRun;
#endif

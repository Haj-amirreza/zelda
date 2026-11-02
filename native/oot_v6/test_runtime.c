/* Host checks of the exact runtime include, with a minimal stock ABI fixture. */
#include <assert.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

typedef uint8_t u8;
typedef uint16_t u16;
typedef uint32_t u32;
typedef int16_t s16;
typedef int32_t s32;
typedef uint64_t u64;
typedef int Gfx;
#define true 1
#define false 0
#define ARRAY_COUNT(a) (sizeof(a) / sizeof((a)[0]))
#define FONT_CHAR_TEX_SIZE 128
#define LANGUAGE_ENG 1
#define MESSAGE_NEWLINE 0x01
#define MESSAGE_END 0x02
#define MESSAGE_COLOR 0x05
#define MESSAGE_SHIFT 0x06
#define MESSAGE_TEXTID 0x07
#define MESSAGE_BOX_BREAK_DELAYED 0x0C
#define MESSAGE_FADE 0x0E
#define MESSAGE_NAME 0x0F
#define MESSAGE_OCARINA 0x10
#define MESSAGE_FADE2 0x11
#define MESSAGE_SFX 0x12
#define MESSAGE_ITEM_ICON 0x13
#define MESSAGE_TEXT_SPEED 0x14
#define MESSAGE_BACKGROUND 0x15
#define MESSAGE_MARATHON_TIME 0x16
#define MESSAGE_RACE_TIME 0x17
#define MESSAGE_POINTS 0x18
#define MESSAGE_TOKENS 0x19
#define MESSAGE_FISH_INFO 0x1D
#define MESSAGE_HIGHSCORE 0x1E
#define MESSAGE_TIME 0x1F
#define MESSAGE_TWO_CHOICE 0x1B
#define MESSAGE_THREE_CHOICE 0x1C
#define MESSAGE_CHAR_SPACE 0x20
#define MESSAGE_SPACE_WIDTH 6
#define MSGMODE_TEXT_DISPLAYING 6
#define TEXTBOX_TYPE_NONE_NO_SHADOW 5

typedef struct {
    u8 charTexBuf[120 * FONT_CHAR_TEX_SIZE];
    u8 msgBuf[1280];
} Font;
typedef struct {
    Font font;
    u8 msgBufDecoded[200];
    u16 textId;
    u16 msgBufPos;
    u16 decodedTextLen;
    u16 textDrawPos;
    u16 msgMode;
    u8 textBoxType;
    u8 choiceIndex;
    s16 textPosX;
    s16 textPosY;
} MessageContext;
typedef struct { MessageContext msgCtx; } PlayState;
static struct {
    int language;
    struct { struct { struct { s16 gsTokens; } inventory; struct { u8 playerName[8]; } playerData; } info; u16 dayTime; } save;
    s32 minigameScore;
    s16 timerSeconds, subTimerSeconds;
    u32 highScores[7];
} gSaveContext;
#define HIGH_SCORE(index) gSaveContext.highScores[(index)]
static int sTextIsCredits;
static s16 testScale;
static s16 testBoxY;
static s16 testShadowOffset = 1;
#define R_TEXT_CHAR_SCALE testScale
#define R_TEXTBOX_Y testBoxY
#define R_TEXT_DROP_SHADOW_OFFSET testShadowOffset
#ifdef OOTFA_V6_PIXEL_FIXTURE
#include OOTFA_V6_PIXEL_FIXTURE
#else
#define OOTFA_V6_GLYPH_COUNT 3
#define OOTFA_V6_STOCK_CELL_COUNT 144
static float sFontWidths[144];
static u8 sOotfaV6Atlas[3 * 128];
static u8 sOotfaV6GlyphInk[3][4] = {{0,2,3,14},{0,1,5,11},{1,2,8,11}};
static u8 sOotfaV6NameInk[95][4];
static u8 sOotfaV6NameAllowed[95];
static u8 sOotfaV6StockPixels[144 * 128];
#endif
static const struct { u16 textId; u16 rawLength; u8 compact; u8 iconOffset; } sOotfaV6Messages[] = {
    {0x086D, 512, 1, 2},
    {0x1095, 412, 0, 0}, {0x1097, 0, 0, 0}, {0x1098, 1281, 0, 0},
    {0x109A, 3802, 1, 0}, {0xFF01, 8192, 0, 0}, {0xFF02, 8193, 0, 0},
    {0xFF03, 512, 1, 2}, {0xFF04, 512, 1, 2}, {0xFF05, 512, 1, 2}, {0xFF06, 512, 1, 2},
    {0xFF07, 512, 2, 2}, {0xFF08, 512, 3, 2}
};
static const struct { u16 textId; u16 rawStart; u8 count; u8 x; u8 y[3]; } sOotfaV6Choices[] = {
    {0xFF03, 0, 2, 228, {30, 45, 0}},
    {0xFF04, 66, 3, 228, {15, 30, 45}},
    {0xFF05, 0, 2, 229, {30, 45, 0}}, /* corrupt cursor X */
    {0xFF06, 0, 2, 228, {30, 49, 0}}, /* corrupt cursor Y */
    {0xFF07, 0, 3, 228, {17, 34, 51}}
};
static s32 loadedCode;
static void Font_LoadChar(Font* font, u8 code, s32 pos) {
    assert(pos >= 0 && pos +128 <= (s32)sizeof(font->charTexBuf));
    assert(code < OOTFA_V6_STOCK_CELL_COUNT);
    memcpy(font->charTexBuf + pos, sOotfaV6StockPixels + code * 128, 128);
    loadedCode = code;
}
static void* drawnTexture;
static s16 drawnX;
static s16 drawnY;
static int drawnScale;
static int drawCalls;
static int coloredLeft;
static int coloredRight;
static int shadowRight;
static int testExpectedScale = 100;
static int testExpectedTop = 8;
static int testExpectedHeight = 64;

static void Message_DrawTextChar(PlayState* play, void* texture, Gfx** gfx) {
    (void)gfx;
    drawnTexture = texture;
    drawnX = play->msgCtx.textPosX;
    drawnY = play->msgCtx.textPosY;
    drawnScale = R_TEXT_CHAR_SCALE;
    drawCalls++;
    /* Independent draw oracle: inspect both I4 nibbles actually handed to
     * the stock draw helper. No generated bbox or runtime shrink formula is
     * used here. Coordinates are half-open colored-ink extents. */
    {
        const u8* pixels = texture;
        int x;
        int y;
        int shadow = play->msgCtx.textBoxType == TEXTBOX_TYPE_NONE_NO_SHADOW ? 0 : testShadowOffset;
        coloredLeft = 32767;
        coloredRight = -32767;
        shadowRight = -32767;
        for (y = 0; y < 16; y++) {
            for (x = 0; x < 16; x++) {
                u8 byte = pixels[(y * 16 + x) / 2];
                if ((x & 1) ? (byte & 15) : (byte >> 4)) {
                    int actualX = drawnX + x * drawnScale / 100;
                    int actualY = drawnY + y * drawnScale / 100;
                    assert(actualX >= 40 && actualX < 280);
                    assert(actualY >= testBoxY + testExpectedTop && actualY < testBoxY + testExpectedTop + testExpectedHeight);
                    assert(actualX + shadow >= 40 && actualX + shadow < 281);
                    assert(actualY + shadow >= testBoxY + testExpectedTop && actualY + shadow < testBoxY + testExpectedTop + testExpectedHeight + 1);
                    if (actualX < coloredLeft) coloredLeft = actualX;
                    if (actualX + 1 > coloredRight) coloredRight = actualX + 1;
                    if (actualX + 1 + shadow > shadowRight) shadowRight = actualX + 1 + shadow;
                }
            }
        }
    }
}

static u32 dmaCalls;
static u32 dmaLength;
static void* dmaDestination;
static void test_dma(void* destination, uintptr_t address, u32 length) {
    dmaCalls++;
    dmaLength = length;
    dmaDestination = destination;
    memcpy(destination, (const void*)address, length);
}
#define DMA_REQUEST_SYNC(destination, address, length, file, line) test_dma(destination, address, length)

#include "ootfa_v6_runtime.inc"

static void legacy_checks(void) {
    PlayState play;
    MessageContext* msg = &play.msgCtx;
    Gfx* gfx = NULL;
    const u8 glyph[] = {3, 1, 0, 2, 10, 16};
    const u8 anchor[] = {3, 2, 0, 20, 0, 120, MESSAGE_NAME, MESSAGE_END};

    memset(&play, 0, sizeof(play));
    sFontWidths['W' - ' '] = 15;
    sFontWidths['A' - ' '] = 12;
    sFontWidths['f' - ' '] = 6;
    sFontWidths['T' - ' '] = 9;
    gSaveContext.language = LANGUAGE_ENG;
    msg->textId = 0x1095;
    msg->textPosX = 65;
    msg->textPosY = 90;
    testScale = 75;
    testBoxY = 40;
    OotfaV6_BeginDecode(&play);
    assert(sOotfaV6Active);
    memcpy(msg->font.msgBuf, glyph, sizeof(glyph));
    assert(OotfaV6_CheckDecode(msg, 0, 0));
    assert(OotfaV6_DecodeEscape(msg, 0, 0) == 1);
    assert(msg->msgBufPos == 6 && msg->msgBufDecoded[0] == MESSAGE_CHAR_SPACE);
    assert(OotfaV6_DrawPosition(&play, 0, 0, &gfx) == 1);
    assert(drawnTexture == (u8*)sOotfaV6Atlas + 2 * FONT_CHAR_TEX_SIZE);
    assert(drawnX == 50 && drawnY == 64 && drawnScale == 100);
    assert(testScale == 75 && msg->textPosX == 65 && msg->textPosY == 90);

    /* Actual stock-converted NAME bytes include an interior space. No atlas
     * glyph consumes its cached texture index; the space consumes none either. */
    OotfaV6_BeginDecode(&play);
    msg->msgBufPos = 0;
    memcpy(msg->font.msgBuf, anchor, sizeof(anchor));
    assert(OotfaV6_DecodeEscape(msg, 0, 0) == 2);
    assert(OotfaV6_CheckDecode(msg, 0, 112 * 128));
    assert(!OotfaV6_CheckDecode(msg, 0, 113 * 128));
    memcpy(msg->msgBufDecoded, "W A", 3);
    assert(OotfaV6_EndName(msg, 3));
    assert(sOotfaV6Runs[0].actual == 33);
    assert(OotfaV6_DrawPosition(&play, 0, 0, &gfx) == 2);
    assert(drawnTexture == msg->font.charTexBuf && drawnX == 147);
    assert(OotfaV6_DrawPosition(&play, 1, 128, &gfx) == 1);
    assert(OotfaV6_DrawPosition(&play, 2, 128, &gfx) == 2);
    assert(drawnTexture == msg->font.charTexBuf + 128 && drawnX == 168);
    assert(drawCalls == 3);

    /* Colored I4 ink extends beyond f/T advance. Shrink must reserve the
     * actual occupied interval, not let a short saved name cross its edge. */
    OotfaV6_BeginDecode(&play);
    msg->msgBufPos = 0;
    memcpy(msg->font.msgBuf, anchor, sizeof(anchor));
    assert(OotfaV6_DecodeEscape(msg, 0, 0) == 2);
    msg->msgBufDecoded[0] = 'f';
    assert(OotfaV6_EndName(msg,1));
    assert(sOotfaV6Runs[0].actual == 8);
    assert(OotfaV6_DrawPosition(&play,0,0,&gfx) == 2);
    assert(drawnX + 8 == 40 + 20 +120);
    OotfaV6_BeginDecode(&play);
    msg->msgBufPos = 0;
    memcpy(msg->font.msgBuf, anchor, sizeof(anchor));
    assert(OotfaV6_DecodeEscape(msg,0,0) == 2);
    msg->msgBufDecoded[0] = 'T';
    assert(OotfaV6_EndName(msg,1));
    assert(sOotfaV6Runs[0].actual == 10);
    assert(OotfaV6_DrawPosition(&play,0,0,&gfx) == 2);
    assert(drawnX +10 ==40 +20 +120);

    /* Complete custom ink bounds, rather than texture origin alone. */
    {
        int before = drawCalls;
        sOotfaV6Positions[3].kind = OOTFA_V6_GLYPH;
        sOotfaV6Positions[3].glyph = 2;
        sOotfaV6Positions[3].x = 232;
        sOotfaV6Positions[3].y = 16;
        assert(OotfaV6_DrawPosition(&play,3,0,&gfx) == 1);
        assert(drawCalls == before +1);
        sOotfaV6Positions[3].x = 233;
        OotfaV6_DrawPosition(&play,3,0,&gfx);
        assert(drawCalls == before +1);
    }
    /* Positioned controller icon consumes exactly one decode/draw cache cell. */
    {
        const u8 icon[] = {3,3,0x9F,200,16,0};
        msg->msgBufPos=0;
        memcpy(msg->font.msgBuf,icon,sizeof(icon));
        assert(OotfaV6_DecodeEscape(msg,4,119*128)==3);
        assert(loadedCode==0x9F-' ' && msg->msgBufDecoded[4]==0x9F);
        assert(OotfaV6_DrawPosition(&play,4,119*128,&gfx)==2);
        msg->msgBufPos=0;
        assert(OotfaV6_DecodeEscape(msg,4,120*128)==-1);
        msg->font.msgBuf[5]=1;
        assert(OotfaV6_DecodeEscape(msg,4,0)==-1);
    }
    /* Restore the original name run before testing simultaneous reserves. */
    sOotfaV6Runs[0].actual=33;
    /* Two reserves shrink from original coordinates exactly once, including
     * a logically earlier glyph which happens to be visually left of both. */
    sOotfaV6Runs[1].present = true;
    sOotfaV6Runs[1].x = 140;
    sOotfaV6Runs[1].y = 0;
    sOotfaV6Runs[1].reserved = 60;
    sOotfaV6Runs[1].actual = 30;
    assert(OotfaV6_Shift(0, 0, -1) == 117);
    assert(OotfaV6_Shift(160, 0, -1) == 160);
    assert(OotfaV6_Shift(0, 16, -1) == 0);
    assert(OotfaV6_Shift(20, 0, 0) == 137);
    assert(OotfaV6_Shift(140, 0, 1) == 170);

    /* Quicktext ignores opcode-like values inside every remaining operand. */
    {
        const u8 quick[] = {8, MESSAGE_SFX, 9, 2, MESSAGE_COLOR, 11,
                            MESSAGE_TEXT_SPEED, 12, 'A', 9, MESSAGE_END};
        memcpy(msg->msgBufDecoded, quick, sizeof(quick));
        msg->decodedTextLen = sizeof(quick) - 1;
        assert(OotfaV6_QuicktextEnd(msg, 0) == 9);
        msg->decodedTextLen = 200;
        memset(msg->msgBufDecoded, 'A', 200);
        assert(OotfaV6_QuicktextEnd(msg, 0) == 199);
    }

    /* Decode operands remain atomic; only the decoder's opcode cursor calls
     * DecodeEscape. SFX's 03 operand merely uses the stock three-byte bound. */
    OotfaV6_BeginDecode(&play);
    msg->msgBufPos = 409;
    msg->font.msgBuf[409] = MESSAGE_SFX;
    msg->font.msgBuf[410] = 3;
    msg->font.msgBuf[411] = 2;
    assert(OotfaV6_CheckDecode(msg, 197, 0));
    assert(!OotfaV6_CheckDecode(msg, 198, 0));
    msg->msgBufPos = 410;
    assert(OotfaV6_DecodeEscape(msg, 0, 0) == -1);
    msg->msgBufPos = 0;
    memcpy(msg->font.msgBuf, glyph, sizeof(glyph));
    msg->font.msgBuf[3] = 3;
    assert(OotfaV6_DecodeEscape(msg, 0, 0) == -1);
    memcpy(msg->font.msgBuf, anchor, sizeof(anchor));
    assert(OotfaV6_DecodeEscape(msg, 0, 0) == 2);
    assert(OotfaV6_DecodeEscape(msg, 0, 0) == -1);
    OotfaV6_AbortDecode(msg, 200);
    assert(sOotfaV6DecodeError && msg->msgBufDecoded[199] == MESSAGE_END);
    assert(msg->decodedTextLen == 199 && msg->msgMode == MSGMODE_TEXT_DISPLAYING);

    msg->textId = 0x1000;
    OotfaV6_BeginDecode(&play);
    assert(!sOotfaV6Active && sOotfaV6Positions[0].kind == 0);
    msg->textId = 0x1095;
    sTextIsCredits = true;
    OotfaV6_BeginDecode(&play);
    assert(!sOotfaV6Active);
    puts("native v6 original protocol checks passed");
}

/* Synthetic fixtures keep the C-only smoke test portable. The separate
 * test_runtime_pixels.py runner replaces these with actual pinned ROM pixels
 * and a freshly rendered Vazirmatn atlas; its evidence is labeled separately. */
static void initialize_fixture(void) {
#ifndef OOTFA_V6_REAL_PIXELS
    const char* allowed = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz.- ";
    int i;
    int x;
    int y;
    for (i = 0; allowed[i]; i++) {
        int index = allowed[i] - ' ';
        sOotfaV6NameAllowed[index] = 1;
        sFontWidths[index] = 8;
        if (allowed[i] != ' ') {
            sOotfaV6NameInk[index][2] = 8;
            sOotfaV6NameInk[index][3] = 13;
        }
    }
    sFontWidths['W'-' '] = 15;
    sFontWidths['A'-' '] = 12;
    sFontWidths['K'-' '] = 10;
    sFontWidths['B'-' '] = 9;
    sFontWidths['f'-' '] = 6;
    sFontWidths['T'-' '] = 9;
    sOotfaV6NameInk['W'-' '][0] = 1;
    sOotfaV6NameInk['W'-' '][2] = 14;
    sOotfaV6NameInk['A'-' '][0] = 1;
    sOotfaV6NameInk['A'-' '][2] = 12;
    sOotfaV6NameInk['K'-' '][2] = 10;
    sOotfaV6NameInk['B'-' '][2] = 9;
    sOotfaV6NameInk['f'-' '][2] = 8;
    sOotfaV6NameInk['T'-' '][2] = 10;
    for (i = 0; i < 95; i++) {
        for (y = sOotfaV6NameInk[i][1]; y < sOotfaV6NameInk[i][3]; y++) {
            for (x = sOotfaV6NameInk[i][0]; x < sOotfaV6NameInk[i][2]; x++) {
                sOotfaV6StockPixels[i * 128 + (y * 16 + x) / 2] |= (x & 1) ? 15 : 240;
            }
        }
    }
    for (i = 0; i < 3; i++) {
        for (y = sOotfaV6GlyphInk[i][1]; y < sOotfaV6GlyphInk[i][3]; y++) {
            for (x = sOotfaV6GlyphInk[i][0]; x < sOotfaV6GlyphInk[i][2]; x++) {
                sOotfaV6Atlas[i * 128 + (y * 16 + x) / 2] |= (x & 1) ? 15 : 240;
            }
        }
    }
    memset(sOotfaV6StockPixels + (0x9F - ' ') * 128, 255, (0xAA - 0x9F + 1) * 128);
#endif
}

static void fresh_play(PlayState* play) {
    testExpectedScale = 100;
    testExpectedTop = 8;
    testExpectedHeight = 64;
    sOotfaV6UsingExpandedRaw = false;
    sOotfaV6LoadError = false;
    memset(play, 0, sizeof(*play));
    play->msgCtx.textId = 0x1095;
    play->msgCtx.textPosX = 65;
    play->msgCtx.textPosY = 90;
    gSaveContext.language = LANGUAGE_ENG;
    sTextIsCredits = false;
    testScale = 75;
    testBoxY = 40;
    testShadowOffset = 1;
    OotfaV6_BeginDecode(play);
    assert(sOotfaV6Active);
}

/* Test oracle deliberately recomputes occupied width from actual pixel bytes,
 * rather than generated metadata or OotfaV6_EndName's bbox table. */
static int reference_occupied(const char* text) {
    int pen = 0;
    int farthest = 0;
    int i;
    for (i = 0; text[i]; i++) {
        int x;
        int y;
        const u8* texture = sOotfaV6StockPixels + (text[i] - ' ') * 128;
        for (y = 0; y < 16; y++) {
            for (x = 0; x < 16; x++) {
                u8 byte = texture[(y * 16 + x) / 2];
                if (((x & 1) ? (byte & 15) : (byte >> 4)) && pen + ((x + 1) * testExpectedScale + 99) / 100 > farthest) {
                    farthest = pen + ((x + 1) * testExpectedScale + 99) / 100;
                }
            }
        }
        pen += text[i] == ' ' ? MESSAGE_SPACE_WIDTH : (int)sFontWidths[text[i] - ' '] * testExpectedScale / 100;
    }
    return pen > farthest ? pen : farthest;
}

/* Emulate only the unchanged stock NAME output contract: decoded ASCII and
 * one loaded stock texture per nonspace. The v5 include itself is tested. */
static int decode_name(PlayState* play, const char* text, u8 run, u8 x, u8 y,
                       u8 reserve, int decodedStart, int cacheStart) {
    MessageContext* msg = &play->msgCtx;
    u8 anchor[] = {3, 2, 0, 0, 0, 0, MESSAGE_NAME, MESSAGE_END};
    int i;
    int cache = cacheStart;
    size_t length = strlen(text);
    assert(length >= 1 && length <= 8);
    anchor[2] = run;
    anchor[3] = x;
    anchor[4] = y;
    anchor[5] = reserve;
    msg->msgBufPos = 0;
    memcpy(OotfaV6_Raw(&msg->font), anchor, sizeof(anchor));
    assert(OotfaV6_DecodeEscape(msg, (s16)decodedStart, cacheStart) == 2);
    assert(OotfaV6_CheckDecode(msg, (s16)decodedStart, cacheStart));
    for (i = 0; i < (int)length; i++) {
        msg->msgBufDecoded[decodedStart + i] = (u8)text[i];
        if (text[i] != ' ') {
            Font_LoadChar(&msg->font, (u8)(text[i] - ' '), cache);
            cache += FONT_CHAR_TEX_SIZE;
        }
    }
    assert(OotfaV6_EndName(msg, (s16)(decodedStart + length)));
    assert(sOotfaV6Runs[run].actual == reference_occupied(text));
    return cache;
}

static void draw_name(PlayState* play, const char* text, int decodedStart,
                      int cacheStart, int minimum, int maximum) {
    MessageContext* msg = &play->msgCtx;
    Gfx* gfx = NULL;
    int cache = cacheStart;
    int i;
    for (i = 0; text[i]; i++) {
        int before = drawCalls;
        int result = OotfaV6_DrawPosition(play, (s16)(decodedStart + i), (u16)cache, &gfx);
        if (text[i] == ' ') {
            assert(result == 1 && drawCalls == before);
        } else {
            assert(result == 2 && drawCalls == before + 1);
            assert(drawnTexture == msg->font.charTexBuf + cache);
            assert(coloredLeft >= minimum && coloredRight <= maximum);
            assert(shadowRight <= maximum + 1);
            cache += FONT_CHAR_TEX_SIZE;
        }
    }
    assert(!sOotfaV6DecodeError);
    assert(msg->textPosX == 65 && msg->textPosY == 90 && testScale == 75);
}

static void set_glyph(int pos, int glyph, int x, int y) {
    sOotfaV6Positions[pos].kind = OOTFA_V6_GLYPH;
    sOotfaV6Positions[pos].glyph = (u16)glyph;
    sOotfaV6Positions[pos].x = (u8)x;
    sOotfaV6Positions[pos].y = (u8)y;
}

static void name_ink_matrix(void) {
    const char* names[] = {"f", "T", "Wf", "WT", "fffffffT", "WWWWWWWW", "K", "A B", "K ", "        "};
    PlayState play;
    Gfx* gfx = NULL;
    size_t caseIndex;
    int character;
    int singleCharacters = 0;
    for (caseIndex = 0; caseIndex < ARRAY_COUNT(names); caseIndex++) {
        int leftRight;
        int rightLeft;
        const char* name = names[caseIndex];
        fresh_play(&play);
        decode_name(&play, name, 0, 40, 0, 120, 1, 0);
        /* These texture origins include j's negative bearing relative to
         * the pen. Colored ink has a 2px gap; shadow has a separate 1px rim. */
        set_glyph(0, 0, 35, 0);
        set_glyph(12, 0, 162, 0);
        assert(OotfaV6_DrawPosition(&play, 0, 0, &gfx) == 1);
        leftRight = coloredRight;
        assert(leftRight <= 40 + OotfaV6_Shift(40, 0, 0) - 2);
        draw_name(&play, name, 1, 0, 40 + OotfaV6_Shift(40, 0, 0), 200);
        assert(OotfaV6_DrawPosition(&play, 12, 0, &gfx) == 1);
        rightLeft = coloredLeft;
        assert(rightLeft >= 202);
        assert(rightLeft - 200 >= 2);
        assert(!sOotfaV6DecodeError);

        /* Right edge: f/T overhang is part of shrink, so colored ink fits
         * exactly inside the 240px layout and shadow in the explicit border. */
        fresh_play(&play);
        decode_name(&play, name, 0, 120, 0, 120, 0, 0);
        draw_name(&play, name, 0, 0, 160, 280);
    }
    for (character = ' '; character <= '~'; character++) {
        if (sOotfaV6NameAllowed[character - ' ']) {
            char name[2] = {(char)character, 0};
            fresh_play(&play);
            decode_name(&play, name, 0, 120, 0, 120, 0, 0);
            draw_name(&play, name, 0, 0, 160, 280);
            singleCharacters++;
        }
    }
    assert(singleCharacters == 65);
    assert(reference_occupied("f") == 8);
    assert(reference_occupied("T") == 10);
    assert(reference_occupied("WWWWWWWW") == 120);
    printf("NAME matrix: %lu strings on both j sides/right edge; %d allowed single characters\n",
           (unsigned long)ARRAY_COUNT(names), singleCharacters);
}

static void multiple_names_and_icons(void) {
    PlayState play;
    Gfx* gfx = NULL;
    u8 icon[] = {3, 3, 0x9F, 200, 0, 0};
    int leftRight;
    int code;
    fresh_play(&play);
    /* Logical run0 is visually right of run1; both are decoded before draw.
     * A glyph logically earlier than both still receives both adjustments. */
    decode_name(&play, "T", 0, 120, 0, 60, 1, 0);
    decode_name(&play, "f", 1, 20, 0, 60, 5, 128);
    play.msgCtx.msgBufDecoded[2] = MESSAGE_COLOR;
    play.msgCtx.msgBufDecoded[3] = 0x41;
    set_glyph(0, 0, 15, 0);
    set_glyph(8, 0, 182, 0);
    assert(OotfaV6_Shift(15, 0, -1) == 117);
    assert(OotfaV6_Shift(20, 0, 1) == 122);
    assert(OotfaV6_Shift(120, 0, 0) == 170);
    assert(OotfaV6_Shift(182, 0, -1) == 182);
    assert(OotfaV6_DrawPosition(&play, 0, 0, &gfx) == 1);
    leftRight = coloredRight;
    assert(leftRight <= 160);
    draw_name(&play, "T", 1, 0, 210, 220);
    assert(OotfaV6_DrawPosition(&play, 2, 128, &gfx) == 0);
    assert(play.msgCtx.msgBufDecoded[2] == MESSAGE_COLOR && play.msgCtx.msgBufDecoded[3] == 0x41);
    draw_name(&play, "f", 5, 128, 162, 170);
    assert(OotfaV6_DrawPosition(&play, 8, 0, &gfx) == 1);
    assert(coloredLeft >= 222);
    /* A second draw must produce the same coordinates, not shrink again. */
    draw_name(&play, "T", 1, 0, 210, 220);
    draw_name(&play, "f", 5, 128, 162, 170);

    for (code = 0x9F; code <= 0xAA; code++) {
        fresh_play(&play);
        icon[2] = (u8)code;
        memcpy(play.msgCtx.font.msgBuf, icon, sizeof(icon));
        assert(OotfaV6_DecodeEscape(&play.msgCtx, 1, 119 * 128) == 3);
        assert(loadedCode == code - ' ' && play.msgCtx.msgBufDecoded[1] == code);
        set_glyph(0, 0, 195, 0);
        set_glyph(2, 0, 218, 0);
        assert(OotfaV6_DrawPosition(&play, 0, 0, &gfx) == 1);
        assert(coloredRight <= 238);
        assert(OotfaV6_DrawPosition(&play, 1, 119 * 128, &gfx) == 2);
        assert(drawnTexture == play.msgCtx.font.charTexBuf + 119 * 128);
        assert(coloredLeft >= 240 && coloredLeft < coloredRight && coloredRight <= 256);
        assert(OotfaV6_DrawPosition(&play, 2, 0, &gfx) == 1);
        assert(coloredLeft >= 258);
        assert(!sOotfaV6DecodeError);
    }
    puts("Multiple NAME transforms and all 12 stock icon/j cache cases passed");
}

static void shadow_and_edge_matrix(void) {
    PlayState play;
    Gfx* gfx = NULL;
    int before;
    int shadow;
    for (shadow = 0; shadow <= 1; shadow++) {
        fresh_play(&play);
        play.msgCtx.textBoxType = shadow ? 0 : TEXTBOX_TYPE_NONE_NO_SHADOW;
        set_glyph(0, 2, 232, 53);
        before = drawCalls;
        assert(OotfaV6_DrawPosition(&play, 0, 0, &gfx) == 1);
        assert(drawCalls == before + 1 && coloredRight == 280);
        assert(shadowRight == 280 + shadow);
        set_glyph(0, 2, 233, 53);
        assert(OotfaV6_DrawPosition(&play, 0, 0, &gfx) == 1);
        assert(drawCalls == before + 1 && sOotfaV6DecodeError);
        fresh_play(&play);
        set_glyph(0, 2, 232, 54);
        before = drawCalls;
        OotfaV6_DrawPosition(&play, 0, 0, &gfx);
        assert(drawCalls == before && sOotfaV6DecodeError);
    }
    fresh_play(&play);
    set_glyph(0, 0, 0, 0);
    OotfaV6_DrawPosition(&play, 0, 0, &gfx);
    assert(coloredLeft == 40 && !sOotfaV6DecodeError);
    fresh_play(&play);
    set_glyph(0, 2, 0, 0);
    before = drawCalls;
    testShadowOffset = 2;
    OotfaV6_DrawPosition(&play, 0, 0, &gfx);
    assert(drawCalls == before && sOotfaV6DecodeError);
    play.msgCtx.textBoxType = TEXTBOX_TYPE_NONE_NO_SHADOW;
    sOotfaV6DecodeError = false;
    OotfaV6_DrawPosition(&play, 0, 0, &gfx);
    assert(drawCalls == before + 1 && !sOotfaV6DecodeError);
    play.msgCtx.textBoxType = 0;
    testShadowOffset = -1;
    OotfaV6_DrawPosition(&play, 0, 0, &gfx);
    assert(drawCalls == before + 1 && sOotfaV6DecodeError);
    testShadowOffset = 1;
    puts("Colored ink and separate stock shadow edge matrix passed");
}

static void malformed_and_cache_matrix(void) {
    PlayState play;
    MessageContext* msg = &play.msgCtx;
    Gfx* gfx = NULL;
    const u8 glyph[] = {3, 1, 0, 0, 10, 0};
    const u8 icon[] = {3, 3, 0x9F, 200, 0, 0};
    const u8 anchor[] = {3, 2, 0, 20, 0, 120, MESSAGE_NAME, MESSAGE_END};
    u8 savedBounds[4];
    int i;
    int before;
    fresh_play(&play);
    for (i = 0; i < 6; i++) {
        static const u8 invalid[] = {4, 4, 1, 3, 255, 81};
        memcpy(msg->font.msgBuf, glyph, sizeof(glyph));
        msg->font.msgBuf[i] = invalid[i];
        msg->msgBufPos = 0;
        assert(OotfaV6_DecodeEscape(msg, 0, 0) == -1);
    }
    memcpy(msg->font.msgBuf + 407, glyph, sizeof(glyph));
    msg->msgBufPos = 407;
    assert(OotfaV6_DecodeEscape(msg, 0, 0) == -1);
    msg->msgBufPos = 0;
    memcpy(msg->font.msgBuf, glyph, sizeof(glyph));
    memcpy(savedBounds, sOotfaV6GlyphInk[0], sizeof(savedBounds));
    sOotfaV6GlyphInk[0][0] = 4;
    assert(OotfaV6_DecodeEscape(msg, 0, 0) == -1);
    memcpy(sOotfaV6GlyphInk[0], savedBounds, sizeof(savedBounds));
    sOotfaV6GlyphInk[0][2] = 17;
    assert(OotfaV6_DecodeEscape(msg, 0, 0) == -1);
    memcpy(sOotfaV6GlyphInk[0], savedBounds, sizeof(savedBounds));
    memcpy(msg->font.msgBuf, icon, sizeof(icon));
    assert(OotfaV6_DecodeEscape(msg, 0, -128) == -1);
    assert(OotfaV6_DecodeEscape(msg, 0, 1) == -1);
    assert(OotfaV6_DecodeEscape(msg, 0, 120 * 128) == -1);
    msg->font.msgBuf[2] = 0x9E;
    assert(OotfaV6_DecodeEscape(msg, 0, 0) == -1);
    msg->font.msgBuf[2] = 0xAB; /* The pinned font has only139 cells: index139 is outside it. */
    loadedCode = -1;
    assert(OotfaV6_DecodeEscape(msg, 0, 0) == -1);
    assert(loadedCode == -1);
    msg->font.msgBuf[2] = 0xAC;
    assert(OotfaV6_DecodeEscape(msg, 0, 0) == -1);
    memcpy(msg->font.msgBuf, icon, sizeof(icon));
    assert(OotfaV6_DecodeEscape(msg, 0, 119 * 128) == 3);
    before = drawCalls;
    assert(OotfaV6_DrawPosition(&play, 0, 119 * 128, &gfx) == 2);
    assert(drawCalls == before + 1);
    assert(OotfaV6_DrawPosition(&play, 0, 120 * 128, &gfx) == 2);
    assert(OotfaV6_DrawPosition(&play, 0, 129, &gfx) == 2);
    assert(drawCalls == before + 1);

    fresh_play(&play);
    memcpy(msg->font.msgBuf, anchor, sizeof(anchor));
    msg->font.msgBuf[2] = 8;
    assert(OotfaV6_DecodeEscape(msg, 0, 0) == -1);
    memcpy(msg->font.msgBuf, anchor, sizeof(anchor));
    msg->font.msgBuf[5] = 0;
    assert(OotfaV6_DecodeEscape(msg, 0, 0) == -1);
    memcpy(msg->font.msgBuf, anchor, sizeof(anchor));
    msg->font.msgBuf[3] = 121;
    assert(OotfaV6_DecodeEscape(msg, 0, 0) == -1);
    memcpy(msg->font.msgBuf, anchor, sizeof(anchor));
    msg->font.msgBuf[6] = 'A';
    assert(OotfaV6_DecodeEscape(msg, 0, 0) == -1);
    memcpy(msg->font.msgBuf, anchor, sizeof(anchor));
    assert(OotfaV6_DecodeEscape(msg, 0, 112 * 128) == 2);
    assert(OotfaV6_CheckDecode(msg, 0, 112 * 128));
    assert(!OotfaV6_CheckDecode(msg, 0, 113 * 128));
    assert(!OotfaV6_CheckDecode(msg, 0, -1));
    assert(!OotfaV6_CheckDecode(msg, 0, 1));
    msg->font.msgBuf[6] = 'A';
    assert(!OotfaV6_CheckDecode(msg, 0, 0));
    msg->font.msgBuf[6] = MESSAGE_NAME;
    memset(msg->msgBufDecoded, 'W', 9);
    assert(!OotfaV6_EndName(msg, 9));
    assert(!OotfaV6_EndName(msg, -1));
    msg->msgBufDecoded[0] = '?';
    assert(!OotfaV6_EndName(msg, 1));
    msg->msgBufDecoded[0] = 'f';
    sOotfaV6Runs[0].reserved = 7;
    assert(!OotfaV6_EndName(msg, 1));
    sOotfaV6Runs[0].reserved = 120;
    assert(OotfaV6_EndName(msg, 1));
    msg->msgBufPos = 0;
    assert(OotfaV6_DecodeEscape(msg, 1, 128) == -1);

    fresh_play(&play);
    msg->font.msgBuf[0] = 'A';
    assert(!OotfaV6_CheckDecode(msg, 0, 0));
    assert(!OotfaV6_CheckDecode(msg, -1, 0));
    assert(!OotfaV6_CheckDecode(msg, 200, 0));
    assert(OotfaV6_DrawPosition(&play, -1, 0, &gfx) == 0);
    assert(OotfaV6_DrawPosition(&play, 200, 0, &gfx) == 0);
    msg->textId = 0x1097;
    OotfaV6_BeginDecode(&play);
    assert(sOotfaV6Active && !OotfaV6_CheckDecode(msg, 0, 0));
    msg->textId = 0x1098;
    OotfaV6_BeginDecode(&play);
    assert(sOotfaV6Active && !OotfaV6_CheckDecode(msg, 0, 0));
    puts("Malformed descriptors, metadata, NAME length, raw/cache/decoded guards passed");
}

static void expanded_raw_and_compact_matrix(void) {
    struct { u64 before; PlayState play; u64 after; } guarded;
    PlayState* play = &guarded.play;
    MessageContext* msg = &play->msgCtx;
    u8 source[8193];
    const u8 descriptor[6] = {3, 1, 0, 2, 232, 47};
    u32 calls;
    Gfx* gfx = NULL;
    const char* names[] = {"f", "T", "Wf", "WT", "fffffffT", "WWWWWWWW", "K", "A B", "A ", " A"};
    int i;

    guarded.before = 0x1122334455667788ULL;
    guarded.after = 0x8877665544332211ULL;
    memset(source, 0xA5, sizeof(source));
    memcpy(source + 1280, descriptor, sizeof(descriptor));
    source[3801] = MESSAGE_END;
    fresh_play(play);
    memset(msg->font.msgBuf, 0x5A, sizeof(msg->font.msgBuf));
    msg->textId = 0x109A;
    calls = dmaCalls;
    OotfaV6_LoadRaw(play, (uintptr_t)source, 3804);
    assert(dmaCalls == calls + 1 && dmaLength == 3804);
    assert(dmaDestination == (void*)sOotfaV6RawStorage && sOotfaV6UsingExpandedRaw);
    assert(OotfaV6_RawCapacity(&msg->font) == 8192);
    for (i = 0; i < 1280; i++) assert(msg->font.msgBuf[i] == 0x5A);
    assert(guarded.before == 0x1122334455667788ULL && guarded.after == 0x8877665544332211ULL);
    OotfaV6_BeginDecode(play);
    assert(sOotfaV6Active && sOotfaV6Compact);
    msg->msgBufPos = 1280;
    assert(OotfaV6_CheckDecode(msg, 0, 0));
    assert(OotfaV6_DecodeEscape(msg, 0, 0) == 1);
    testExpectedTop = 4;
    testExpectedHeight = 60;
    assert(OotfaV6_DrawPosition(play, 0, 0, &gfx) == 1);
    assert(drawnY == testBoxY + 4 + 47 && drawnScale == 100);
    assert(testScale == 75);
    msg->msgBufPos = 3798;
    assert(OotfaV6_DecodeEscape(msg, 0, 0) == -1);
    msg->msgBufPos = 3802;
    assert(!OotfaV6_CheckDecode(msg, 0, 0));

    fresh_play(play);
    msg->textId = 0xFF01;
    OotfaV6_LoadRaw(play, (uintptr_t)source, 8192);
    assert(!sOotfaV6LoadError && sOotfaV6UsingExpandedRaw && dmaLength == 8192);
    calls = dmaCalls;
    OotfaV6_LoadRaw(play, (uintptr_t)source, 8193);
    assert(dmaCalls == calls && sOotfaV6LoadError && !sOotfaV6UsingExpandedRaw);
    assert(msg->font.msgBuf[0] == MESSAGE_END);
    OotfaV6_BeginDecode(play);
    assert(!sOotfaV6Active);
    msg->textId = 0xFF02;
    OotfaV6_LoadRaw(play, (uintptr_t)source, 8193);
    assert(dmaCalls == calls && sOotfaV6LoadError);
    msg->textId = 0x109A;
    OotfaV6_LoadRaw(play, (uintptr_t)source, 3801);
    assert(dmaCalls == calls && sOotfaV6LoadError);
    msg->textId = 0x4321;
    OotfaV6_LoadRaw(play, (uintptr_t)source, 1281);
    assert(dmaCalls == calls && sOotfaV6LoadError);
    OotfaV6_LoadRaw(play, (uintptr_t)source, 1280);
    assert(dmaCalls == calls + 1 && !sOotfaV6UsingExpandedRaw && !sOotfaV6LoadError);
    assert(dmaDestination == msg->font.msgBuf && dmaLength == 1280);
    OotfaV6_LoadRaw(play, (uintptr_t)source, 0);
    assert(dmaCalls == calls + 1 && sOotfaV6LoadError);

    for (i = 0; i < (int)ARRAY_COUNT(names); i++) {
        int cache;
        fresh_play(play);
        sOotfaV6Compact = true;
        testExpectedScale = 75;
        testExpectedTop = 4;
        testExpectedHeight = 60;
        cache = decode_name(play, names[i], 0, 120, 42, 120, 0, 0);
        assert(cache <= 8 * 128);
        draw_name(play, names[i], 0, 0, 40 + 120, 280);
        assert(drawnScale == 75);
        assert(drawnY == testBoxY + 4 + 42);
    }
    puts("V6 separate8192byte raw DMA, exact-capacity/rejection, compact NAME/geometry passed");
}

static void choice_cursor_matrix(void) {
    PlayState play;
    MessageContext* msg = &play.msgCtx;
    int index;
    int box;
    const int boxYs[] = {26, 96, 158};

    fresh_play(&play);
    msg->textId = 0xFF03;
    OotfaV6_BeginDecode(&play);
    assert(sOotfaV6ChoiceCount == 2 && sOotfaV6Compact);
    msg->font.msgBuf[0] = MESSAGE_TWO_CHOICE;
    assert(OotfaV6_CheckDecode(msg, 0, 0));
    msg->font.msgBuf[0] = MESSAGE_THREE_CHOICE;
    assert(!OotfaV6_CheckDecode(msg, 0, 0));
    for (box = 0; box < 3; box++) {
        testBoxY = (s16)boxYs[box];
        for (index = 0; index < 2; index++) {
            msg->choiceIndex = (u8)index;
            msg->textPosX = 48;
            msg->textPosY = 123;
            assert(OotfaV6_ChoiceCursor(&play, 2));
            assert(msg->choiceIndex == index && testScale == 75);
            assert(msg->textPosX == 268 && msg->textPosX + 12 == 280);
            assert(msg->textPosY == testBoxY + 4 + (index ? 45 : 30));
            assert(msg->textPosY + 12 <= testBoxY + 64);
        }
    }
    msg->choiceIndex = 2;
    msg->textPosX = 48;
    assert(!OotfaV6_ChoiceCursor(&play, 2) && msg->textPosX == 48);
    msg->choiceIndex = 0;
    assert(!OotfaV6_ChoiceCursor(&play, 3));
    msg->msgBufPos = 9;
    OotfaV6_BeginDecode(&play);
    assert(sOotfaV6ChoiceCount == 0 && !OotfaV6_ChoiceCursor(&play, 2));
    msg->font.msgBuf[9] = MESSAGE_TWO_CHOICE;
    assert(!OotfaV6_CheckDecode(msg, 0, 0));

    fresh_play(&play);
    msg->textId = 0xFF04;
    OotfaV6_BeginDecode(&play);
    assert(sOotfaV6ChoiceCount == 0);
    msg->msgBufPos = 66;
    OotfaV6_BeginDecode(&play);
    assert(sOotfaV6ChoiceCount == 3);
    msg->font.msgBuf[66] = MESSAGE_THREE_CHOICE;
    assert(OotfaV6_CheckDecode(msg, 0, 0));
    for (index = 0; index < 3; index++) {
        msg->choiceIndex = (u8)index;
        assert(OotfaV6_ChoiceCursor(&play, 3));
        assert(msg->textPosY == testBoxY + 4 + 15 * (index + 1));
        assert(msg->choiceIndex == index);
    }
    sTextIsCredits = 1;
    assert(!OotfaV6_ChoiceCursor(&play, 3));
    sTextIsCredits = 0;
    gSaveContext.language = 0;
    assert(!OotfaV6_ChoiceCursor(&play, 3));
    gSaveContext.language = LANGUAGE_ENG;
    msg->msgBufPos = 67;
    OotfaV6_BeginDecode(&play);
    assert(sOotfaV6ChoiceCount == 0);

    for (index = 0; index < 2; index++) {
        fresh_play(&play);
        msg->textId = (u16)(0xFF05 + index);
        OotfaV6_BeginDecode(&play);
        assert(sOotfaV6DecodeError);
        assert(!OotfaV6_CheckDecode(msg, 0, 0));
        assert(!OotfaV6_ChoiceCursor(&play, 2));
    }
    fresh_play(&play);
    msg->textId = 0xFF07;
    OotfaV6_BeginDecode(&play);
    assert(!sOotfaV6DecodeError && sOotfaV6ChoiceCount == 3);
    assert(OotfaV6_Height() == 63 && OotfaV6_TopInset() == 1);
    for (index = 0; index < 3; index++) {
        msg->choiceIndex = (u8)index;
        assert(OotfaV6_ChoiceCursor(&play, 3));
        assert(msg->textPosY == testBoxY + 1 + 17 * (index+1));
        assert(msg->textPosY + 12 <= testBoxY + 64);
    }
    testExpectedTop = 1;
    testExpectedHeight = 63;
    set_glyph(0, 0, 210, 48);
    {
        Gfx* gfx = NULL;
        assert(OotfaV6_DrawPosition(&play, 0, 0, &gfx) == 1);
        assert(drawnY == testBoxY + 49);
    }
    fresh_play(&play);
    msg->textId = 0xFF08;
    OotfaV6_BeginDecode(&play);
    assert(sOotfaV6DecodeError && !OotfaV6_CheckDecode(msg, 0, 0));
    puts("V6 TWO/THREE stock-index cursor, top/middle/bottom, page reset, invalid metadata passed");
}

static void compact_icon_baseline_name_matrix(void) {
    PlayState play;
    MessageContext* msg = &play.msgCtx;
    Gfx* gfx = NULL;
    u8 descriptor[6] = {3, 3, 0x9F, 16, 2, 0};
    int cache;

    fresh_play(&play);
    sOotfaV6Compact = true;
    sOotfaV6IconOffset = 2;
    testExpectedTop = 4;
    testExpectedHeight = 60;
    testExpectedScale = 75;
    cache = decode_name(&play, "f", 0, 120, 0, 120, 0, 0);
    memcpy(msg->font.msgBuf + 20, descriptor, 6);
    msg->msgBufPos = 20;
    assert(OotfaV6_DecodeEscape(msg, 1, cache) == 3);
    assert(OotfaV6_DrawPosition(&play, 1, (u16)cache, &gfx) == 2);
    assert(drawnX == 40 + 16 + 120 - reference_occupied("f"));
    assert(drawnY == testBoxY + 4 + 2 && drawnScale == 75);
    assert(testScale == 75 && !sOotfaV6DecodeError);
    descriptor[4] = 1;
    memcpy(msg->font.msgBuf + 20, descriptor, 6);
    msg->msgBufPos = 20;
    assert(OotfaV6_DecodeEscape(msg, 1, cache) == -1);
    puts("V6 compact icon baseline retains NAME row shrink and real cache/pixel bounds");
}

static void ocarina_header_checks(void) {
    PlayState play;
    MessageContext* msg = &play.msgCtx;
    u8* raw;
    const u8 fits[4] = {0, 0, 8, 16};
    memset(&play, 0, sizeof(play));
    gSaveContext.language = LANGUAGE_ENG;
    sTextIsCredits = 0;
    sOotfaV6LoadError = 0;
    sOotfaV6UsingExpandedRaw = 0;
    msg->textId = 0x086D;
    msg->textBoxType = 3;
    OotfaV6_BeginDecode(&play);
    assert(sOotfaV6OcarinaHeader && OotfaV6_Height() == 16);
    raw = OotfaV6_Raw(&msg->font);
    raw[0] = MESSAGE_OCARINA; raw[1] = MESSAGE_END;
    assert(OotfaV6_CheckDecode(msg, 0, 120 * 128));
    assert(OotfaV6_DrawBounds(msg, 0, 0, fits));
    assert(!OotfaV6_DrawBounds(msg, 0, 1, fits));
    raw[1] = MESSAGE_NEWLINE;
    assert(!OotfaV6_CheckDecode(msg, 0, 0));
    raw[1] = MESSAGE_END;
    sOotfaV6PendingRun = 0;
    sOotfaV6PendingKind = MESSAGE_OCARINA;
    assert(!OotfaV6_CheckDecode(msg, 0, 0));
    msg->textId = 0x1095;
    OotfaV6_BeginDecode(&play);
    raw = OotfaV6_Raw(&msg->font);
    raw[0] = MESSAGE_OCARINA; raw[1] = MESSAGE_END;
    assert(!sOotfaV6OcarinaHeader && !OotfaV6_CheckDecode(msg, 0, 0));
}

static void numeric_checks(void) {
    PlayState play;
    MessageContext* msg = &play.msgCtx;
    u8 anchor[] = {3, 2, 0, 100, 0, 80, MESSAGE_TOKENS, MESSAGE_END};
    u8* raw;
    memset(&play, 0, sizeof(play));
    gSaveContext.language = LANGUAGE_ENG;
    sTextIsCredits = 0;
    sOotfaV6LoadError = 0;
    sOotfaV6UsingExpandedRaw = 0;
    msg->textId = 0x1095;
    OotfaV6_BeginDecode(&play);
    raw = OotfaV6_Raw(&msg->font);
    memcpy(raw, anchor, sizeof(anchor));
    assert(OotfaV6_DecodeEscape(msg, 0, 0) == 2);
    gSaveContext.save.info.inventory.gsTokens = 100;
    assert(OotfaV6_CheckDecode(msg, 0, 117 * 128));
    assert(!OotfaV6_CheckDecode(msg, 0, 118 * 128));
    assert(OotfaV6_CheckDecode(msg, 197, 0));
    assert(!OotfaV6_CheckDecode(msg, 198, 0));
    gSaveContext.save.info.inventory.gsTokens = -1;
    assert(!OotfaV6_CheckDecode(msg, 0, 0));
    gSaveContext.save.info.inventory.gsTokens = 1000;
    assert(!OotfaV6_CheckDecode(msg, 0, 0));
    gSaveContext.save.info.inventory.gsTokens = 999;
    assert(OotfaV6_CheckDecode(msg, 0, 0));
    memcpy(msg->msgBufDecoded, "999", 3);
    assert(OotfaV6_EndNumber(msg, 3));
    assert(sOotfaV6Positions[0].kind == OOTFA_V6_DYNAMIC);
    assert(sOotfaV6Runs[0].actual <= 80);

    OotfaV6_BeginDecode(&play);
    msg->msgBufPos = 0;
    anchor[6] = MESSAGE_TIME;
    memcpy(raw, anchor, sizeof(anchor));
    assert(OotfaV6_DecodeEscape(msg, 0, 0) == 2);
    assert(OotfaV6_CheckDecode(msg, 0, 115 * 128));
    assert(!OotfaV6_CheckDecode(msg, 0, 116 * 128));
    memcpy(msg->msgBufDecoded, "23:59", 5);
    assert(OotfaV6_EndNumber(msg, 5));
    OotfaV6_BeginDecode(&play);
    msg->msgBufPos = 0;
    memcpy(raw, anchor, sizeof(anchor));
    assert(OotfaV6_DecodeEscape(msg, 0, 0) == 2);
    assert(OotfaV6_CheckDecode(msg, 0, 0));
    memcpy(msg->msgBufDecoded, "23;59", 5);
    assert(!OotfaV6_EndNumber(msg, 5));

    OotfaV6_BeginDecode(&play);
    msg->msgBufPos = 0;
    anchor[6] = MESSAGE_HIGHSCORE;
    anchor[7] = 3;
    memcpy(raw, anchor, sizeof(anchor));
    assert(OotfaV6_DecodeEscape(msg, 0, 0) == 2);
    gSaveContext.highScores[3] = 5999;
    assert(OotfaV6_CheckDecode(msg, 0, 0));
    memcpy(msg->msgBufDecoded, "99\"59\"", 6);
    assert(OotfaV6_EndNumber(msg, 6));
    gSaveContext.highScores[3] = 6000;
    msg->msgBufPos = 6;
    assert(OotfaV6_NumberSlots(msg, MESSAGE_HIGHSCORE) == 0);
    raw[7] = 5;
    assert(OotfaV6_NumberSlots(msg, MESSAGE_HIGHSCORE) == 0);
    raw[7] = 7;
    assert(OotfaV6_NumberSlots(msg, MESSAGE_HIGHSCORE) == 0);
}

int main(void) {
    initialize_fixture();
    legacy_checks();
    numeric_checks();
    ocarina_header_checks();
    name_ink_matrix();
    multiple_names_and_icons();
    shadow_and_edge_matrix();
    malformed_and_cache_matrix();
    expanded_raw_and_compact_matrix();
    choice_cursor_matrix();
    compact_icon_baseline_name_matrix();
#ifdef OOTFA_V6_REAL_PIXELS
    puts("native v6 exact runtime REAL ROM/Vazirmatn pixel matrix passed");
#else
    puts("native v6 exact runtime synthetic portable matrix passed; real pixels not asserted");
#endif
    return 0;
}

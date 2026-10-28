/* Host checks of the exact runtime include, with a minimal stock ABI fixture. */
#include <assert.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

typedef uint8_t u8;
typedef uint16_t u16;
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
#define MESSAGE_FADE2 0x11
#define MESSAGE_SFX 0x12
#define MESSAGE_ITEM_ICON 0x13
#define MESSAGE_TEXT_SPEED 0x14
#define MESSAGE_BACKGROUND 0x15
#define MESSAGE_CHAR_SPACE 0x20
#define MESSAGE_SPACE_WIDTH 6
#define MSGMODE_TEXT_DISPLAYING 6
#define OOTFA_V3_GLYPH_COUNT 3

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
    s16 textPosX;
    s16 textPosY;
} MessageContext;
typedef struct { MessageContext msgCtx; } PlayState;
static struct { int language; } gSaveContext;
static int sTextIsCredits;
static s16 testScale;
static s16 testBoxY;
#define R_TEXT_CHAR_SCALE testScale
#define R_TEXTBOX_Y testBoxY
static float sFontWidths[144];
static const struct { u16 textId; u16 rawLength; } sOotfaV3Messages[] = {{0x1095, 412}};
static const u64 sOotfaV3Atlas[3 * 16] = {0};
static const u8 sOotfaV3GlyphInk[3][4] = {{0,0,16,16},{0,0,16,16},{0,0,8,16}};
static const u8 sOotfaV3NameInk[95][4] = {
    ['W'-' '] = {0,0,14,16}, ['A'-' '] = {0,0,12,16},
    ['f'-' '] = {0,0,8,16}, ['T'-' '] = {0,0,10,16}
};
static const u8 sOotfaV3NameAllowed[95] = {['W'-' ']=1,['A'-' ']=1,['f'-' ']=1,['T'-' ']=1,[0]=1};
static s32 loadedCode;
static void Font_LoadChar(Font* font, u8 code, s32 pos) {
    assert(pos >= 0 && pos +128 <= (s32)sizeof(font->charTexBuf));
    loadedCode = code;
}
static void* drawnTexture;
static s16 drawnX;
static s16 drawnY;
static int drawnScale;
static int drawCalls;

static void Message_DrawTextChar(PlayState* play, void* texture, Gfx** gfx) {
    (void)gfx;
    drawnTexture = texture;
    drawnX = play->msgCtx.textPosX;
    drawnY = play->msgCtx.textPosY;
    drawnScale = R_TEXT_CHAR_SCALE;
    drawCalls++;
}

#include "ootfa_v3_runtime.inc"

int main(void) {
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
    OotfaV3_BeginDecode(&play);
    assert(sOotfaV3Active);
    memcpy(msg->font.msgBuf, glyph, sizeof(glyph));
    assert(OotfaV3_CheckDecode(msg, 0, 0));
    assert(OotfaV3_DecodeEscape(msg, 0, 0) == 1);
    assert(msg->msgBufPos == 6 && msg->msgBufDecoded[0] == MESSAGE_CHAR_SPACE);
    assert(OotfaV3_DrawPosition(&play, 0, 0, &gfx) == 1);
    assert(drawnTexture == (u8*)sOotfaV3Atlas + 2 * FONT_CHAR_TEX_SIZE);
    assert(drawnX == 50 && drawnY == 64 && drawnScale == 100);
    assert(testScale == 75 && msg->textPosX == 65 && msg->textPosY == 90);

    /* Actual stock-converted NAME bytes include an interior space. No atlas
     * glyph consumes its cached texture index; the space consumes none either. */
    OotfaV3_BeginDecode(&play);
    msg->msgBufPos = 0;
    memcpy(msg->font.msgBuf, anchor, sizeof(anchor));
    assert(OotfaV3_DecodeEscape(msg, 0, 0) == 2);
    assert(OotfaV3_CheckDecode(msg, 0, 112 * 128));
    assert(!OotfaV3_CheckDecode(msg, 0, 113 * 128));
    memcpy(msg->msgBufDecoded, "W A", 3);
    assert(OotfaV3_EndName(msg, 3));
    assert(sOotfaV3Runs[0].actual == 33);
    assert(OotfaV3_DrawPosition(&play, 0, 0, &gfx) == 2);
    assert(drawnTexture == msg->font.charTexBuf && drawnX == 147);
    assert(OotfaV3_DrawPosition(&play, 1, 128, &gfx) == 1);
    assert(OotfaV3_DrawPosition(&play, 2, 128, &gfx) == 2);
    assert(drawnTexture == msg->font.charTexBuf + 128 && drawnX == 168);
    assert(drawCalls == 3);

    /* Colored I4 ink extends beyond f/T advance. Shrink must reserve the
     * actual occupied interval, not let a short saved name cross its edge. */
    OotfaV3_BeginDecode(&play);
    msg->msgBufPos = 0;
    memcpy(msg->font.msgBuf, anchor, sizeof(anchor));
    assert(OotfaV3_DecodeEscape(msg, 0, 0) == 2);
    msg->msgBufDecoded[0] = 'f';
    assert(OotfaV3_EndName(msg,1));
    assert(sOotfaV3Runs[0].actual == 8);
    assert(OotfaV3_DrawPosition(&play,0,0,&gfx) == 2);
    assert(drawnX + 8 == 40 + 20 +120);
    OotfaV3_BeginDecode(&play);
    msg->msgBufPos = 0;
    memcpy(msg->font.msgBuf, anchor, sizeof(anchor));
    assert(OotfaV3_DecodeEscape(msg,0,0) == 2);
    msg->msgBufDecoded[0] = 'T';
    assert(OotfaV3_EndName(msg,1));
    assert(sOotfaV3Runs[0].actual == 10);
    assert(OotfaV3_DrawPosition(&play,0,0,&gfx) == 2);
    assert(drawnX +10 ==40 +20 +120);

    /* Complete custom ink bounds, rather than texture origin alone. */
    {
        int before = drawCalls;
        sOotfaV3Positions[3].kind = OOTFA_V3_GLYPH;
        sOotfaV3Positions[3].glyph = 2;
        sOotfaV3Positions[3].x = 232;
        sOotfaV3Positions[3].y = 16;
        assert(OotfaV3_DrawPosition(&play,3,0,&gfx) == 1);
        assert(drawCalls == before +1);
        sOotfaV3Positions[3].x = 233;
        OotfaV3_DrawPosition(&play,3,0,&gfx);
        assert(drawCalls == before +1);
    }
    /* Positioned controller icon consumes exactly one decode/draw cache cell. */
    {
        const u8 icon[] = {3,3,0x9F,200,16,0};
        msg->msgBufPos=0;
        memcpy(msg->font.msgBuf,icon,sizeof(icon));
        assert(OotfaV3_DecodeEscape(msg,4,119*128)==3);
        assert(loadedCode==0x9F-' ' && msg->msgBufDecoded[4]==0x9F);
        assert(OotfaV3_DrawPosition(&play,4,119*128,&gfx)==2);
        msg->msgBufPos=0;
        assert(OotfaV3_DecodeEscape(msg,4,120*128)==-1);
        msg->font.msgBuf[5]=1;
        assert(OotfaV3_DecodeEscape(msg,4,0)==-1);
    }
    /* Restore the original name run before testing simultaneous reserves. */
    sOotfaV3Runs[0].actual=33;
    /* Two reserves shrink from original coordinates exactly once, including
     * a logically earlier glyph which happens to be visually left of both. */
    sOotfaV3Runs[1].present = true;
    sOotfaV3Runs[1].x = 140;
    sOotfaV3Runs[1].y = 0;
    sOotfaV3Runs[1].reserved = 60;
    sOotfaV3Runs[1].actual = 30;
    assert(OotfaV3_Shift(0, 0, -1) == 117);
    assert(OotfaV3_Shift(160, 0, -1) == 160);
    assert(OotfaV3_Shift(0, 16, -1) == 0);
    assert(OotfaV3_Shift(20, 0, 0) == 137);
    assert(OotfaV3_Shift(140, 0, 1) == 170);

    /* Quicktext ignores opcode-like values inside every remaining operand. */
    {
        const u8 quick[] = {8, MESSAGE_SFX, 9, 2, MESSAGE_COLOR, 11,
                            MESSAGE_TEXT_SPEED, 12, 'A', 9, MESSAGE_END};
        memcpy(msg->msgBufDecoded, quick, sizeof(quick));
        msg->decodedTextLen = sizeof(quick) - 1;
        assert(OotfaV3_QuicktextEnd(msg, 0) == 9);
        msg->decodedTextLen = 200;
        memset(msg->msgBufDecoded, 'A', 200);
        assert(OotfaV3_QuicktextEnd(msg, 0) == 199);
    }

    /* Decode operands remain atomic; only the decoder's opcode cursor calls
     * DecodeEscape. SFX's 03 operand merely uses the stock three-byte bound. */
    OotfaV3_BeginDecode(&play);
    msg->msgBufPos = 409;
    msg->font.msgBuf[409] = MESSAGE_SFX;
    msg->font.msgBuf[410] = 3;
    msg->font.msgBuf[411] = 2;
    assert(OotfaV3_CheckDecode(msg, 197, 0));
    assert(!OotfaV3_CheckDecode(msg, 198, 0));
    msg->msgBufPos = 410;
    assert(OotfaV3_DecodeEscape(msg, 0, 0) == -1);
    msg->msgBufPos = 0;
    memcpy(msg->font.msgBuf, glyph, sizeof(glyph));
    msg->font.msgBuf[3] = 3;
    assert(OotfaV3_DecodeEscape(msg, 0, 0) == -1);
    memcpy(msg->font.msgBuf, anchor, sizeof(anchor));
    assert(OotfaV3_DecodeEscape(msg, 0, 0) == 2);
    assert(OotfaV3_DecodeEscape(msg, 0, 0) == -1);
    OotfaV3_AbortDecode(msg, 200);
    assert(sOotfaV3DecodeError && msg->msgBufDecoded[199] == MESSAGE_END);
    assert(msg->decodedTextLen == 199 && msg->msgMode == MSGMODE_TEXT_DISPLAYING);

    msg->textId = 0x1000;
    OotfaV3_BeginDecode(&play);
    assert(!sOotfaV3Active && sOotfaV3Positions[0].kind == 0);
    msg->textId = 0x1095;
    sTextIsCredits = true;
    OotfaV3_BeginDecode(&play);
    assert(!sOotfaV3Active);
    puts("native v3 exact runtime checks passed");
    return 0;
}

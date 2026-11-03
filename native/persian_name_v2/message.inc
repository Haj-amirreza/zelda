/* Include AFTER ootfa_v6_runtime.inc. Uses1..8 existing stock cache cells. */
#include "core.inc"
#include "metadata.inc"

typedef struct {
    u16 code;
    u16 first;
    s16 cellX;
    u8 present;
    u8 anchored;
    u8 run;
    u8 last;
    u8 scale;
    u8 extent;
} OotfaNameMessagePosition;
static OotfaNameMessagePosition sOotfaNameMessagePositions[200];
static s16 sOotfaNameInlineX[200];
static s16 sOotfaNameInlineY[200];
static u8 sOotfaNameInlineValid[200];

static void OotfaName_BeginMessageDecode(void) {
    s32 i;
    for (i = 0; i < 200; i++) sOotfaNameMessagePositions[i].present = 0;
}
static void OotfaName_BeginMessageDraw(void) {
    s32 i;
    for (i = 0; i < 200; i++) sOotfaNameInlineValid[i] = 0;
}
static void OotfaName_AbortMessageDecode(MessageContext* msgCtx, s16 pos, s32 wide) {
    s16 capacity = wide ? 100 : 200;
    if (pos < 0) pos = 0;
    if (pos >= capacity) pos = capacity - 1;
    if (wide) msgCtx->msgBufDecodedWide[pos] = MESSAGE_WIDE_END;
    else msgCtx->msgBufDecoded[pos] = MESSAGE_END;
    msgCtx->decodedTextLen = pos;
    msgCtx->textDrawPos = 1;
    msgCtx->msgMode = MSGMODE_TEXT_DISPLAYING;
    sOotfaV6DecodeError = true;
}

/* Returns emitted decoded cells (1..8), 0 for legacy, -1 on bounds/state error.
 * Empty/malformed tagged data emits one safe blank and never enters stock DMA.
 * Normal name-cell extent <=112px. Compact renders the ENTIRE 16px cell at
 * 75%, so max ink bottom16 becomes12; no descenders/dots are cropped. */
static s32 OotfaName_DecodeMessage(PlayState* play, s16 decodedPos, s32 wide, s32* charTexIdx) {
    MessageContext* msgCtx = &play->msgCtx;
    const u8* raw = gSaveContext.save.info.playerData.playerName;
    OotfaNameRun name;
    OotfaNameMessagePosition* entry;
    s32 status, count, scale, extent, right, i, j, out, capacity, anchored, runIndex;
    if (!OotfaName_IsTagged(raw)) return 0;
    status = OotfaName_Shape(raw, sOotfaNameAdvance, &name);
    if (status != 1) { name.count = 0; name.width = 0; }
    anchored = sOotfaV6Active;
    scale = anchored ? (sOotfaV6Compact ? 75 : 100) : R_TEXT_CHAR_SCALE;
    if (scale < 1 || scale > 100) return -1;
    extent = name.count ? name.width + 4 : 0;
    for (i = 0; i < name.count; i++) {
        right = name.glyphs[i].x + 2 - sOotfaNameOrigin[name.glyphs[i].code] +
                sOotfaNameInk[name.glyphs[i].code][2];
        if (right > extent) extent = right;
    }
    extent = (extent * scale + 99) / 100;
    count = name.count ? name.count : 1;
    capacity = wide ? 100 : 200;
    if (decodedPos < 0 || decodedPos + count >= capacity || extent > 120 ||
        *charTexIdx < 0 || *charTexIdx % FONT_CHAR_TEX_SIZE != 0 ||
        *charTexIdx + count * FONT_CHAR_TEX_SIZE > (s32)sizeof(msgCtx->font.charTexBuf)) return -1;
    runIndex = -1;
    if (anchored) {
        runIndex = sOotfaV6PendingRun;
        if (wide || runIndex < 0 || runIndex >= OOTFA_V6_RUNS ||
            !sOotfaV6Runs[runIndex].present || sOotfaV6Runs[runIndex].opcode != MESSAGE_NAME ||
            sOotfaV6NameStart != decodedPos || extent > sOotfaV6Runs[runIndex].reserved) return -1;
    }
    out = 0;
    /* Reveal in logical input order, retaining the shaped visual coordinates. */
    for (i = 0; i < 8; i++) {
        for (j = 0; j < name.count; j++) {
            if (name.glyphs[j].logicalIndex != i) continue;
            entry = &sOotfaNameMessagePositions[decodedPos + out];
            entry->code = name.glyphs[j].code;
            entry->cellX = (name.glyphs[j].x + 2 - sOotfaNameOrigin[entry->code]) * scale / 100;
            out++;
        }
    }
    if (!name.count) {
        sOotfaNameMessagePositions[decodedPos].code = 0;
        sOotfaNameMessagePositions[decodedPos].cellX = 0;
    }
    for (i = 0; i < count; i++) {
        entry = &sOotfaNameMessagePositions[decodedPos + i];
        entry->first = decodedPos;
        entry->present = true;
        entry->anchored = anchored;
        entry->run = runIndex < 0 ? 0 : runIndex;
        entry->last = i == count - 1;
        entry->scale = scale;
        entry->extent = extent;
        if (wide) msgCtx->msgBufDecodedWide[decodedPos + i] = MESSAGE_WIDE_CHAR_SPACE;
        else msgCtx->msgBufDecoded[decodedPos + i] = MESSAGE_CHAR_SPACE;
        DMA_REQUEST_SYNC(&msgCtx->font.charTexBuf[*charTexIdx],
                         (uintptr_t)_nes_font_staticSegmentRomStart + OOTFA_NAME_FONT_DMA_OFFSET +
                         sOotfaNameGlyphMap[entry->code] * FONT_CHAR_TEX_SIZE,
                         FONT_CHAR_TEX_SIZE, "ootfa_name_v2", 0);
        *charTexIdx += FONT_CHAR_TEX_SIZE;
    }
    if (anchored) {
        sOotfaV6Runs[runIndex].actual = extent;
        sOotfaV6PendingRun = -1;
        sOotfaV6PendingKind = 0;
        sOotfaV6PendingSlots = 0;
    }
    return count;
}

/* Returns2 if this decoded slot belongs to a packed name; cache delta is1cell.
 * Must be called before OotfaV6_DrawPosition and before the stock switch. */
static s32 OotfaName_DrawMessage(PlayState* play, s16 pos, u16 charTexIdx, Gfx** gfxP) {
    MessageContext* msgCtx = &play->msgCtx;
    OotfaNameMessagePosition* entry;
    OotfaV6Run* run;
    u8 bounds[4];
    s16 savedX, savedY, savedScale, x, y;
    s32 i, valid, shadow;
    if (pos < 0 || pos >= 200 || !sOotfaNameMessagePositions[pos].present) return 0;
    entry = &sOotfaNameMessagePositions[pos];
    if (entry->code >= 412 || entry->first >= 200 || charTexIdx % FONT_CHAR_TEX_SIZE != 0 ||
        charTexIdx + FONT_CHAR_TEX_SIZE > (s32)sizeof(msgCtx->font.charTexBuf)) {
        sOotfaV6DecodeError = true; return 2;
    }
    savedX = msgCtx->textPosX; savedY = msgCtx->textPosY; savedScale = R_TEXT_CHAR_SCALE;
    for (i = 0; i < 4; i++) {
        bounds[i] = (sOotfaNameInk[entry->code][i] * entry->scale + (i >= 2 ? 99 : 0)) / 100;
    }
    if (entry->anchored) {
        if (entry->run >= OOTFA_V6_RUNS || !sOotfaV6Runs[entry->run].present) {
            sOotfaV6DecodeError = true; return 2;
        }
        run = &sOotfaV6Runs[entry->run];
        x = OotfaV6_Shift(run->x, run->y, entry->run) + entry->cellX;
        y = run->y;
        valid = OotfaV6_DrawBounds(msgCtx, x, y, bounds);
        msgCtx->textPosX = 40 + x;
        msgCtx->textPosY = R_TEXTBOX_Y + OotfaV6_TopInset() + y;
    } else {
        if (!sOotfaNameInlineValid[entry->first]) {
            sOotfaNameInlineValid[entry->first] = true;
            sOotfaNameInlineX[entry->first] = savedX;
            sOotfaNameInlineY[entry->first] = savedY;
        }
        x = sOotfaNameInlineX[entry->first] + entry->cellX;
        y = sOotfaNameInlineY[entry->first];
        shadow = msgCtx->textBoxType == TEXTBOX_TYPE_NONE_NO_SHADOW ? 0 : R_TEXT_DROP_SHADOW_OFFSET;
        valid = x >= 0 && y >= 0 && x + bounds[2] <= 320 && y + bounds[3] <= 240 &&
                shadow >= 0 && shadow <= 1;
        msgCtx->textPosX = x; msgCtx->textPosY = y;
    }
    if (valid && bounds[2] > bounds[0] && bounds[3] > bounds[1]) {
        R_TEXT_CHAR_SCALE = entry->scale;
        Message_DrawTextChar(play, &msgCtx->font.charTexBuf[charTexIdx], gfxP);
    } else if (!valid) sOotfaV6DecodeError = true;
    R_TEXT_CHAR_SCALE = savedScale;
    msgCtx->textPosX = savedX; msgCtx->textPosY = savedY;
    if (!entry->anchored && entry->last) {
        msgCtx->textPosX = sOotfaNameInlineX[entry->first] + entry->extent;
    }
    return 2;
}

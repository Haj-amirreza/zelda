/* Original escaped-stream adapter. Included after stock sFontWidths.
 * The game structures and the stock control state machine retain their ABI.
 * Reconstructed from saved v2 source and v3 protocol evidence.
 * ESC 03 / glyph01 / anchor02 / icon03; not yet game-validated.
 */
#define OOTFA_V3_DECODED 200
#define OOTFA_V3_RUNS 8
#define OOTFA_V3_GLYPH 1
#define OOTFA_V3_DYNAMIC 2
#define OOTFA_V3_ICON 3
#define OOTFA_V3_HEIGHT 64
#define OOTFA_V3_SHADOW_ALLOWANCE 1

typedef struct {
    u16 glyph;
    u8 x;
    u8 y;
    u8 kind;
    u8 run;
} OotfaV3Position;

typedef struct {
    u8 present;
    u8 x;
    u8 y;
    u8 reserved;
    u8 actual;
} OotfaV3Run;

static OotfaV3Position sOotfaV3Positions[OOTFA_V3_DECODED];
static OotfaV3Run sOotfaV3Runs[OOTFA_V3_RUNS];
static s16 sOotfaV3PendingRun;
static s16 sOotfaV3NameStart;
static u16 sOotfaV3RawLength;
static s32 sOotfaV3Active;
static s32 sOotfaV3DecodeError;

static void OotfaV3_BeginDecode(PlayState* play) {
    s32 i;

    sOotfaV3Active = false;
    sOotfaV3DecodeError = false;
    sOotfaV3PendingRun = -1;
    for (i = 0; i < OOTFA_V3_DECODED; i++) {
        sOotfaV3Positions[i].kind = 0;
    }
    for (i = 0; i < OOTFA_V3_RUNS; i++) {
        sOotfaV3Runs[i].present = false;
    }
    if (gSaveContext.language != LANGUAGE_ENG || sTextIsCredits) {
        return;
    }
    for (i = 0; i < (s32)ARRAY_COUNT(sOotfaV3Messages); i++) {
        if (sOotfaV3Messages[i].textId == play->msgCtx.textId) {
            sOotfaV3Active = true;
            sOotfaV3RawLength = sOotfaV3Messages[i].rawLength;
            return;
        }
    }
}

/* Called before the stock English decoder writes any byte. Generated inputs
 * have been fitted offline too; this protects the bounded stock buffers.
 */
static s32 OotfaV3_CheckDecode(MessageContext* msgCtx, s16 decodedPos, s32 charTexIdx) {
    u8 ch;
    s32 extra = 0;
    s32 rawExtra = 0;

    if (!sOotfaV3Active) {
        return true;
    }
    if (decodedPos < 0 || decodedPos >= OOTFA_V3_DECODED || sOotfaV3RawLength == 0 ||
        sOotfaV3RawLength > sizeof(msgCtx->font.msgBuf) || msgCtx->msgBufPos >= sOotfaV3RawLength ||
        msgCtx->msgBufPos >= sizeof(msgCtx->font.msgBuf) || charTexIdx < 0 ||
        charTexIdx > (s32)sizeof(msgCtx->font.charTexBuf) || charTexIdx % FONT_CHAR_TEX_SIZE != 0) {
        return false;
    }
    ch = msgCtx->font.msgBuf[msgCtx->msgBufPos];
    if (sOotfaV3PendingRun >= 0 && ch != MESSAGE_NAME) {
        return false;
    }
    if (ch == MESSAGE_NAME) {
        extra = 7;
        if (sOotfaV3PendingRun < 0 || charTexIdx + 8 * FONT_CHAR_TEX_SIZE > (s32)sizeof(msgCtx->font.charTexBuf)) {
            return false;
        }
    } else if (ch == MESSAGE_TEXTID || ch == MESSAGE_FADE2 || ch == MESSAGE_SFX) {
        extra = 2;
    } else if (ch == MESSAGE_COLOR || ch == MESSAGE_SHIFT || ch == MESSAGE_BOX_BREAK_DELAYED ||
               ch == MESSAGE_FADE || ch == MESSAGE_ITEM_ICON || ch == MESSAGE_TEXT_SPEED) {
        extra = 1;
    } else if (ch != 0x03 && ch != MESSAGE_NEWLINE && ch != MESSAGE_END && ch != 0x04 &&
               ch != 0x08 && ch != 0x09 && ch != 0x0A && ch != 0x0B && ch != 0x0D && ch != 0x1A) {
        /* All visible glyphs/icons in an active v3 stream are typed records.
         * Reject unexpected stock text/inserts before their stock DMA handler. */
        return false;
    }
    if (ch != MESSAGE_NAME) {
        rawExtra = extra;
    }
    return decodedPos + extra < OOTFA_V3_DECODED && msgCtx->msgBufPos + rawExtra < sOotfaV3RawLength;
}

static void OotfaV3_AbortDecode(MessageContext* msgCtx, s16 decodedPos) {
    if (decodedPos < 0 || decodedPos >= OOTFA_V3_DECODED) {
        decodedPos = OOTFA_V3_DECODED - 1;
    }
    sOotfaV3Positions[decodedPos].kind = 0;
    msgCtx->msgBufDecoded[decodedPos] = MESSAGE_END;
    msgCtx->decodedTextLen = decodedPos;
    msgCtx->textDrawPos = 1;
    msgCtx->msgMode = MSGMODE_TEXT_DISPLAYING;
    sOotfaV3DecodeError = true;
}

/* Return 1 for one emitted glyph, 2 for an anchor (no decoded slot), -1 on
 * malformed input. Return3 emits a positioned stock icon and consumes one cache cell.
 */
static s32 OotfaV3_DecodeEscape(MessageContext* msgCtx, s16 decodedPos, s32 charTexIdx) {
    u8* raw = (u8*)msgCtx->font.msgBuf;
    u16 pos = msgCtx->msgBufPos;
    u16 glyph;
    u8 run;
    OotfaV3Position* entry;

    if (!sOotfaV3Active || decodedPos < 0 || decodedPos >= OOTFA_V3_DECODED ||
        sOotfaV3PendingRun >= 0 || sOotfaV3RawLength > sizeof(msgCtx->font.msgBuf) ||
        pos + 6 > sOotfaV3RawLength || pos + 6 > (s32)sizeof(msgCtx->font.msgBuf) || raw[pos] != 0x03) {
        return -1;
    }
    entry = &sOotfaV3Positions[decodedPos];
    if (raw[pos + 1] == OOTFA_V3_GLYPH) {
        glyph = (raw[pos + 2] << 8) | raw[pos + 3];
        if (glyph >= OOTFA_V3_GLYPH_COUNT || raw[pos + 4] > 240 || raw[pos + 5] > 80) {
            return -1;
        }
        if (sOotfaV3GlyphInk[glyph][0] > sOotfaV3GlyphInk[glyph][2] ||
            sOotfaV3GlyphInk[glyph][1] > sOotfaV3GlyphInk[glyph][3] ||
            sOotfaV3GlyphInk[glyph][2] > 16 || sOotfaV3GlyphInk[glyph][3] > 16 ||
            raw[pos + 4] + sOotfaV3GlyphInk[glyph][2] > 240 ||
            raw[pos + 5] + sOotfaV3GlyphInk[glyph][3] > OOTFA_V3_HEIGHT) {
            return -1;
        }
        entry->glyph = glyph;
        entry->x = raw[pos + 4];
        entry->y = raw[pos + 5];
        entry->kind = OOTFA_V3_GLYPH;
        msgCtx->msgBufDecoded[decodedPos] = MESSAGE_CHAR_SPACE;
        msgCtx->msgBufPos += 6;
        return 1;
    }
    if (raw[pos + 1] == OOTFA_V3_ICON) {
        if (raw[pos + 2] < 0x9F || raw[pos + 2] > 0xAB || raw[pos + 3] + 16 > 240 ||
            raw[pos + 4] + 16 > OOTFA_V3_HEIGHT || raw[pos + 5] != 0 || charTexIdx < 0 ||
            charTexIdx + FONT_CHAR_TEX_SIZE > (s32)sizeof(msgCtx->font.charTexBuf) ||
            charTexIdx % FONT_CHAR_TEX_SIZE != 0) {
            return -1;
        }
        entry->kind = OOTFA_V3_ICON;
        entry->x = raw[pos + 3];
        entry->y = raw[pos + 4];
        msgCtx->msgBufDecoded[decodedPos] = raw[pos + 2];
        Font_LoadChar(&msgCtx->font, raw[pos + 2] - ' ', charTexIdx);
        msgCtx->msgBufPos += 6;
        return 3;
    }
    if (raw[pos + 1] == OOTFA_V3_DYNAMIC) {
        run = raw[pos + 2];
        if (run >= OOTFA_V3_RUNS || sOotfaV3Runs[run].present || raw[pos + 3] > 240 ||
            raw[pos + 4] + 16 > OOTFA_V3_HEIGHT || raw[pos + 5] == 0 || raw[pos + 3] + raw[pos + 5] > 240 ||
            pos + 6 >= sOotfaV3RawLength || pos + 6 >= (s32)sizeof(msgCtx->font.msgBuf) ||
            raw[pos + 6] != MESSAGE_NAME) {
            return -1;
        }
        sOotfaV3Runs[run].present = true;
        sOotfaV3Runs[run].x = raw[pos + 3];
        sOotfaV3Runs[run].y = raw[pos + 4];
        sOotfaV3Runs[run].reserved = raw[pos + 5];
        sOotfaV3Runs[run].actual = 0;
        sOotfaV3PendingRun = run;
        sOotfaV3NameStart = decodedPos;
        msgCtx->msgBufPos += 6;
        return 2;
    }
    return -1;
}

/* The stock NAME branch has already converted the actual saved filename and
 * loaded only its nonspace textures. Keep that cache sequence authoritative.
 */
static s32 OotfaV3_EndName(MessageContext* msgCtx, s16 endPos) {
    s32 i;
    s32 width = 0;
    s32 inkRight = 0;
    s32 occupied;
    const u8* bounds;
    u8 ch;
    OotfaV3Position* entry;
    OotfaV3Run* run;

    if (!sOotfaV3Active) {
        return true;
    }
    if (sOotfaV3PendingRun < 0 || sOotfaV3PendingRun >= OOTFA_V3_RUNS || sOotfaV3NameStart < 0 ||
        endPos < sOotfaV3NameStart || endPos > OOTFA_V3_DECODED ||
        endPos - sOotfaV3NameStart > 8) {
        return false;
    }
    run = &sOotfaV3Runs[sOotfaV3PendingRun];
    if (!run->present) {
        return false;
    }
    for (i = sOotfaV3NameStart; i < endPos; i++) {
        ch = msgCtx->msgBufDecoded[i];
        if (ch < ' ' || ch > '~' || !sOotfaV3NameAllowed[ch - ' ']) {
            return false;
        }
        entry = &sOotfaV3Positions[i];
        entry->kind = OOTFA_V3_DYNAMIC;
        entry->run = sOotfaV3PendingRun;
        entry->x = width;
        entry->y = run->y;
        bounds = sOotfaV3NameInk[ch - ' '];
        if (bounds[0] > bounds[2] || bounds[1] > bounds[3] || bounds[2] > 16 || bounds[3] > 16) {
            return false;
        }
        if (bounds[2] > bounds[0] && width + bounds[2] > inkRight) {
            inkRight = width + bounds[2];
        }
        width += ch == ' ' ? MESSAGE_SPACE_WIDTH : (s32)sFontWidths[ch - ' '];
    }
    occupied = width > inkRight ? width : inkRight;
    if (occupied > run->reserved) {
        return false;
    }
    run->actual = occupied;
    sOotfaV3PendingRun = -1;
    return true;
}

/* Transform original coordinates once. Multiple right-hand reserves can each
 * shrink; their adjustments also affect earlier logical glyphs correctly.
 */
static s16 OotfaV3_Shift(s16 x, u8 y, s16 ownRun) {
    s32 i;
    s16 shifted = x;

    for (i = 0; i < OOTFA_V3_RUNS; i++) {
        if (sOotfaV3Runs[i].present && sOotfaV3Runs[i].y == y &&
            (sOotfaV3Runs[i].x > x || i == ownRun)) {
            shifted += sOotfaV3Runs[i].reserved - sOotfaV3Runs[i].actual;
        }
    }
    return shifted;
}

/* The stock quicktext scanner only skips SHIFT operands. Descriptor operands
 * are gone by this point, but stock SFX/speed/color operands remain atomic.
 * A v3 scan must not mistake their 02/04/09/... values for control opcodes.
 */
static u16 OotfaV3_QuicktextEnd(MessageContext* msgCtx, u16 start) {
    u16 pos = start;
    u16 end = msgCtx->decodedTextLen;
    u8 ch;
    u8 extra;

    if (end >= OOTFA_V3_DECODED) {
        end = OOTFA_V3_DECODED - 1;
    }
    while (pos <= end) {
        ch = msgCtx->msgBufDecoded[pos];
        if (ch == 0x09 || ch == 0x0A || ch == 0x0B || ch == 0x0C || ch == 0x0D || ch == 0x04 ||
            ch == MESSAGE_END || ch == MESSAGE_TEXTID || ch == MESSAGE_FADE || ch == MESSAGE_FADE2 || ch == 0x10) {
            return pos;
        }
        extra = 0;
        if (ch == MESSAGE_COLOR || ch == MESSAGE_SHIFT || ch == MESSAGE_TEXT_SPEED || ch == MESSAGE_ITEM_ICON) {
            extra = 1;
        } else if (ch == MESSAGE_SFX) {
            extra = 2;
        }
        if (pos + extra >= end) {
            return end;
        }
        pos += 1 + extra;
    }
    return end;
}

/* Keep the original draw helper, including its 1px right/down shadow. Colored
 * ink obeys the 240x64 layout. Shadow may occupy the explicit outer 1px border;
 * it is not counted as a second character or added to every NAME advance.
 * The pinned initialization sets R_TEXT_DROP_SHADOW_OFFSET=1. No-shadow boxes
 * retain their stock behavior. Reject unsupported debug offsets, never crop. */
static s32 OotfaV3_DrawBounds(MessageContext* msgCtx, s16 x, u8 y, const u8* bounds) {
    s32 shadow = msgCtx->textBoxType == TEXTBOX_TYPE_NONE_NO_SHADOW ? 0 : R_TEXT_DROP_SHADOW_OFFSET;

    return bounds[0] <= bounds[2] && bounds[1] <= bounds[3] && bounds[2] <= 16 && bounds[3] <= 16 &&
           shadow >= 0 && shadow <= OOTFA_V3_SHADOW_ALLOWANCE && x >= 0 &&
           x + bounds[2] <= 240 && y + bounds[3] <= OOTFA_V3_HEIGHT &&
           x + bounds[2] + shadow <= 240 + OOTFA_V3_SHADOW_ALLOWANCE &&
           y + bounds[3] + shadow <= OOTFA_V3_HEIGHT + OOTFA_V3_SHADOW_ALLOWANCE;
}

/* Returns 0 for a stock/control byte, 1 for an atlas/space byte, and 2 for a
 * dynamic nonspace byte which consumed exactly one stock cached texture.
 */
static s32 OotfaV3_DrawPosition(PlayState* play, s16 pos, u16 charTexIdx, Gfx** gfxP) {
    MessageContext* msgCtx = &play->msgCtx;
    OotfaV3Position* entry;
    OotfaV3Run* run;
    s16 x;
    s16 savedX;
    s16 savedY;
    s16 savedScale;
    void* texture;
    s32 result = 1;
    const u8* bounds;
    static const u8 iconBounds[4] = {0, 0, 16, 16};

    if (!sOotfaV3Active || pos < 0 || pos >= OOTFA_V3_DECODED ||
        sOotfaV3Positions[pos].kind == 0) {
        return 0;
    }
    entry = &sOotfaV3Positions[pos];
    if (entry->kind == OOTFA_V3_GLYPH) {
        if (entry->glyph >= OOTFA_V3_GLYPH_COUNT) {
            sOotfaV3DecodeError = true;
            return 1;
        }
        x = OotfaV3_Shift(entry->x, entry->y, -1);
        texture = (u8*)sOotfaV3Atlas + entry->glyph * FONT_CHAR_TEX_SIZE;
        bounds = sOotfaV3GlyphInk[entry->glyph];
    } else if (entry->kind == OOTFA_V3_ICON) {
        if (charTexIdx + FONT_CHAR_TEX_SIZE > (s32)sizeof(msgCtx->font.charTexBuf) ||
            charTexIdx % FONT_CHAR_TEX_SIZE != 0) {
            sOotfaV3DecodeError = true;
            return 2;
        }
        x = OotfaV3_Shift(entry->x, entry->y, -1);
        bounds = iconBounds;
        texture = &msgCtx->font.charTexBuf[charTexIdx];
        result = 2;
    } else if (entry->kind == OOTFA_V3_DYNAMIC) {
        if (msgCtx->msgBufDecoded[pos] == MESSAGE_CHAR_SPACE) {
            return 1;
        }
        if (entry->run >= OOTFA_V3_RUNS || !sOotfaV3Runs[entry->run].present ||
            charTexIdx + FONT_CHAR_TEX_SIZE > (s32)sizeof(msgCtx->font.charTexBuf) ||
            charTexIdx % FONT_CHAR_TEX_SIZE != 0) {
            sOotfaV3DecodeError = true;
            return 2; /* Preserve the stock cache sequence even when not drawn. */
        }
        run = &sOotfaV3Runs[entry->run];
        x = OotfaV3_Shift(run->x, run->y, entry->run) + entry->x;
        texture = &msgCtx->font.charTexBuf[charTexIdx];
        result = 2;
        if (msgCtx->msgBufDecoded[pos] < ' ' || msgCtx->msgBufDecoded[pos] > '~' ||
            !sOotfaV3NameAllowed[msgCtx->msgBufDecoded[pos] - ' ']) {
            sOotfaV3DecodeError = true;
            return result;
        }
        bounds = sOotfaV3NameInk[msgCtx->msgBufDecoded[pos] - ' '];
    } else {
        sOotfaV3DecodeError = true;
        return 1;
    }
    if (!OotfaV3_DrawBounds(msgCtx, x, entry->y, bounds)) {
        sOotfaV3DecodeError = true;
        return result;
    }
    savedX = msgCtx->textPosX;
    savedY = msgCtx->textPosY;
    savedScale = R_TEXT_CHAR_SCALE;
    msgCtx->textPosX = 40 + x;
    msgCtx->textPosY = R_TEXTBOX_Y + 8 + entry->y;
    R_TEXT_CHAR_SCALE = 100;
    Message_DrawTextChar(play, texture, gfxP);
    R_TEXT_CHAR_SCALE = savedScale;
    msgCtx->textPosX = savedX;
    msgCtx->textPosY = savedY;
    return result;
}

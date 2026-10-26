/* Original escaped-stream adapter. Included after stock sFontWidths.
 * The game structures and the stock control state machine retain their ABI.
 * ESC 03 / glyph01 / anchor02 records are specified in NATIVE_V2_RUNTIME.md.
 */
#define OOTFA_V2_DECODED 200
#define OOTFA_V2_RUNS 8
#define OOTFA_V2_GLYPH 1
#define OOTFA_V2_DYNAMIC 2

typedef struct {
    u16 glyph;
    u8 x;
    u8 y;
    u8 kind;
    u8 run;
} OotfaV2Position;

typedef struct {
    u8 present;
    u8 x;
    u8 y;
    u8 reserved;
    u8 actual;
} OotfaV2Run;

static OotfaV2Position sOotfaV2Positions[OOTFA_V2_DECODED];
static OotfaV2Run sOotfaV2Runs[OOTFA_V2_RUNS];
static s16 sOotfaV2PendingRun;
static s16 sOotfaV2NameStart;
static u16 sOotfaV2RawLength;
static s32 sOotfaV2Active;
static s32 sOotfaV2DecodeError;

static void OotfaV2_BeginDecode(PlayState* play) {
    s32 i;

    sOotfaV2Active = false;
    sOotfaV2DecodeError = false;
    sOotfaV2PendingRun = -1;
    for (i = 0; i < OOTFA_V2_DECODED; i++) {
        sOotfaV2Positions[i].kind = 0;
    }
    for (i = 0; i < OOTFA_V2_RUNS; i++) {
        sOotfaV2Runs[i].present = false;
    }
    if (gSaveContext.language != LANGUAGE_ENG || sTextIsCredits) {
        return;
    }
    for (i = 0; i < (s32)ARRAY_COUNT(sOotfaV2Messages); i++) {
        if (sOotfaV2Messages[i].textId == play->msgCtx.textId) {
            sOotfaV2Active = true;
            sOotfaV2RawLength = sOotfaV2Messages[i].rawLength;
            return;
        }
    }
}

/* Called before the stock English decoder writes any byte. Generated inputs
 * have been fitted offline too; this protects the bounded stock buffers.
 */
static s32 OotfaV2_CheckDecode(MessageContext* msgCtx, s16 decodedPos, s32 charTexIdx) {
    u8 ch;
    s32 extra = 0;
    s32 rawExtra = 0;

    if (!sOotfaV2Active) {
        return true;
    }
    if (decodedPos < 0 || decodedPos >= OOTFA_V2_DECODED || msgCtx->msgBufPos >= sOotfaV2RawLength ||
        msgCtx->msgBufPos >= sizeof(msgCtx->font.msgBuf)) {
        return false;
    }
    ch = msgCtx->font.msgBuf[msgCtx->msgBufPos];
    if (sOotfaV2PendingRun >= 0 && ch != MESSAGE_NAME) {
        return false;
    }
    if (ch == MESSAGE_NAME) {
        extra = 7;
        if (sOotfaV2PendingRun < 0 || charTexIdx + 8 * FONT_CHAR_TEX_SIZE > (s32)sizeof(msgCtx->font.charTexBuf)) {
            return false;
        }
    } else if (ch == MESSAGE_TEXTID || ch == MESSAGE_FADE2 || ch == MESSAGE_SFX) {
        extra = 2;
    } else if (ch == MESSAGE_COLOR || ch == MESSAGE_SHIFT || ch == MESSAGE_BOX_BREAK_DELAYED ||
               ch == MESSAGE_FADE || ch == MESSAGE_ITEM_ICON || ch == MESSAGE_TEXT_SPEED) {
        extra = 1;
    } else if (ch == MESSAGE_BACKGROUND) {
        extra = 3;
    }
    if (ch != MESSAGE_NAME) {
        rawExtra = extra;
    }
    return decodedPos + extra < OOTFA_V2_DECODED && msgCtx->msgBufPos + rawExtra < sOotfaV2RawLength;
}

static void OotfaV2_AbortDecode(MessageContext* msgCtx, s16 decodedPos) {
    if (decodedPos < 0 || decodedPos >= OOTFA_V2_DECODED) {
        decodedPos = OOTFA_V2_DECODED - 1;
    }
    sOotfaV2Positions[decodedPos].kind = 0;
    msgCtx->msgBufDecoded[decodedPos] = MESSAGE_END;
    msgCtx->decodedTextLen = decodedPos;
    msgCtx->textDrawPos = 1;
    msgCtx->msgMode = MSGMODE_TEXT_DISPLAYING;
    sOotfaV2DecodeError = true;
}

/* Return 1 for one emitted glyph, 2 for an anchor (no decoded slot), -1 on
 * malformed input. Neither descriptor uses Font_LoadChar or charTexBuf.
 */
static s32 OotfaV2_DecodeEscape(MessageContext* msgCtx, s16 decodedPos) {
    u8* raw = (u8*)msgCtx->font.msgBuf;
    u16 pos = msgCtx->msgBufPos;
    u16 glyph;
    u8 run;
    OotfaV2Position* entry = &sOotfaV2Positions[decodedPos];

    if (pos + 6 > sOotfaV2RawLength || pos + 6 > (s32)sizeof(msgCtx->font.msgBuf)) {
        return -1;
    }
    if (raw[pos + 1] == OOTFA_V2_GLYPH) {
        glyph = (raw[pos + 2] << 8) | raw[pos + 3];
        if (glyph >= OOTFA_V2_GLYPH_COUNT || raw[pos + 4] > 240 || raw[pos + 5] > 80) {
            return -1;
        }
        entry->glyph = glyph;
        entry->x = raw[pos + 4];
        entry->y = raw[pos + 5];
        entry->kind = OOTFA_V2_GLYPH;
        msgCtx->msgBufDecoded[decodedPos] = MESSAGE_CHAR_SPACE;
        msgCtx->msgBufPos += 6;
        return 1;
    }
    if (raw[pos + 1] == OOTFA_V2_DYNAMIC) {
        run = raw[pos + 2];
        if (run >= OOTFA_V2_RUNS || sOotfaV2Runs[run].present || raw[pos + 3] > 240 ||
            raw[pos + 4] > 80 || raw[pos + 5] == 0 || raw[pos + 3] + raw[pos + 5] > 240 ||
            pos + 6 >= sOotfaV2RawLength || raw[pos + 6] != MESSAGE_NAME) {
            return -1;
        }
        sOotfaV2Runs[run].present = true;
        sOotfaV2Runs[run].x = raw[pos + 3];
        sOotfaV2Runs[run].y = raw[pos + 4];
        sOotfaV2Runs[run].reserved = raw[pos + 5];
        sOotfaV2Runs[run].actual = 0;
        sOotfaV2PendingRun = run;
        sOotfaV2NameStart = decodedPos;
        msgCtx->msgBufPos += 6;
        return 2;
    }
    return -1;
}

/* The stock NAME branch has already converted the actual saved filename and
 * loaded only its nonspace textures. Keep that cache sequence authoritative.
 */
static s32 OotfaV2_EndName(MessageContext* msgCtx, s16 endPos) {
    s32 i;
    s32 width = 0;
    u8 ch;
    OotfaV2Position* entry;
    OotfaV2Run* run;

    if (!sOotfaV2Active) {
        return true;
    }
    if (sOotfaV2PendingRun < 0 || endPos - sOotfaV2NameStart > 8) {
        return false;
    }
    run = &sOotfaV2Runs[sOotfaV2PendingRun];
    for (i = sOotfaV2NameStart; i < endPos; i++) {
        ch = msgCtx->msgBufDecoded[i];
        if (ch < ' ' || ch > '~') {
            return false;
        }
        entry = &sOotfaV2Positions[i];
        entry->kind = OOTFA_V2_DYNAMIC;
        entry->run = sOotfaV2PendingRun;
        entry->x = width;
        entry->y = run->y;
        width += ch == ' ' ? MESSAGE_SPACE_WIDTH : (s32)sFontWidths[ch - ' '];
    }
    if (width > run->reserved) {
        return false;
    }
    run->actual = width;
    sOotfaV2PendingRun = -1;
    return true;
}

/* Transform original coordinates once. Multiple right-hand reserves can each
 * shrink; their adjustments also affect earlier logical glyphs correctly.
 */
static s16 OotfaV2_Shift(s16 x, u8 y, s16 ownRun) {
    s32 i;
    s16 shifted = x;

    for (i = 0; i < OOTFA_V2_RUNS; i++) {
        if (sOotfaV2Runs[i].present && sOotfaV2Runs[i].y == y &&
            (sOotfaV2Runs[i].x > x || i == ownRun)) {
            shifted += sOotfaV2Runs[i].reserved - sOotfaV2Runs[i].actual;
        }
    }
    return shifted;
}

/* The stock quicktext scanner only skips SHIFT operands. Descriptor operands
 * are gone by this point, but stock SFX/speed/color operands remain atomic.
 * A v2 scan must not mistake their 02/04/09/... values for control opcodes.
 */
static u16 OotfaV2_QuicktextEnd(MessageContext* msgCtx, u16 start) {
    u16 pos = start;
    u16 end = msgCtx->decodedTextLen;
    u8 ch;
    u8 extra;

    if (end >= OOTFA_V2_DECODED) {
        end = OOTFA_V2_DECODED - 1;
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

/* Returns 0 for a stock/control byte, 1 for an atlas/space byte, and 2 for a
 * dynamic nonspace byte which consumed exactly one stock cached texture.
 */
static s32 OotfaV2_DrawPosition(PlayState* play, s16 pos, u16 charTexIdx, Gfx** gfxP) {
    MessageContext* msgCtx = &play->msgCtx;
    OotfaV2Position* entry;
    OotfaV2Run* run;
    s16 x;
    s16 savedX;
    s16 savedY;
    s16 savedScale;
    void* texture;
    s32 result = 1;

    if (!sOotfaV2Active || pos < 0 || pos >= OOTFA_V2_DECODED ||
        sOotfaV2Positions[pos].kind == 0) {
        return 0;
    }
    entry = &sOotfaV2Positions[pos];
    if (entry->kind == OOTFA_V2_GLYPH) {
        x = OotfaV2_Shift(entry->x, entry->y, -1);
        texture = (u8*)sOotfaV2Atlas + entry->glyph * FONT_CHAR_TEX_SIZE;
    } else {
        if (msgCtx->msgBufDecoded[pos] == MESSAGE_CHAR_SPACE) {
            return 1;
        }
        if (charTexIdx + FONT_CHAR_TEX_SIZE > (s32)sizeof(msgCtx->font.charTexBuf)) {
            return 1;
        }
        run = &sOotfaV2Runs[entry->run];
        x = OotfaV2_Shift(run->x, run->y, entry->run) + entry->x;
        texture = &msgCtx->font.charTexBuf[charTexIdx];
        result = 2;
    }
    if (x < 0 || x > 240 || entry->y > 80) {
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

/* V4 memory/layout profile: unchanged six-byte wire; bounded external raw buffer. */
/* Original escaped-stream adapter. Included after stock sFontWidths.
 * The game structures and the stock control state machine retain their ABI.
 * Reconstructed from saved v2 source and v3 protocol evidence.
 * ESC 03 / glyph01 / anchor02 / icon03; not yet game-validated.
 */
#define OOTFA_V4_DECODED 200
#define OOTFA_V4_RUNS 8
#define OOTFA_V4_GLYPH 1
#define OOTFA_V4_DYNAMIC 2
#define OOTFA_V4_ICON 3
#define OOTFA_V4_HEIGHT 64
#define OOTFA_V4_SHADOW_ALLOWANCE 1
#define OOTFA_V4_RAW_CAPACITY 8192

typedef struct {
    u16 glyph;
    u8 x;
    u8 y;
    u8 kind;
    u8 run;
} OotfaV4Position;

typedef struct {
    u8 present;
    u8 x;
    u8 y;
    u8 reserved;
    u8 actual;
} OotfaV4Run;

static OotfaV4Position sOotfaV4Positions[OOTFA_V4_DECODED];
static OotfaV4Run sOotfaV4Runs[OOTFA_V4_RUNS];
static s16 sOotfaV4PendingRun;
static s16 sOotfaV4NameStart;
static u16 sOotfaV4RawLength;
static s32 sOotfaV4Active;
static s32 sOotfaV4DecodeError;
static s32 sOotfaV4UsingExpandedRaw;
static s32 sOotfaV4LoadError;
static s32 sOotfaV4Compact;
/* u64 storage keeps DMA alignment without modifying the stock Font ABI. */
static u64 sOotfaV4RawStorage[OOTFA_V4_RAW_CAPACITY / 8];

static u8* OotfaV4_Raw(Font* font) {
    return sOotfaV4UsingExpandedRaw ? (u8*)sOotfaV4RawStorage : (u8*)font->msgBuf;
}

static s32 OotfaV4_RawCapacity(Font* font) {
    return sOotfaV4UsingExpandedRaw ? (s32)sizeof(sOotfaV4RawStorage) : (s32)sizeof(font->msgBuf);
}

static s32 OotfaV4_FindBoundMessage(u16 textId) {
    s32 i;
    for (i = 0; i < (s32)ARRAY_COUNT(sOotfaV4Messages); i++) {
        if (sOotfaV4Messages[i].textId == textId) {
            return i;
        }
    }
    return -1;
}

static s32 OotfaV4_IsBoundMessage(PlayState* play) {
    return gSaveContext.language == LANGUAGE_ENG && !sTextIsCredits &&
           OotfaV4_FindBoundMessage(play->msgCtx.textId) >= 0;
}

/* Only the version-pinned English load uses this wrapper. The exact DMA size
 * is checked before writing. Stock and font-ordered/Japanese paths keep their
 * original buffers and structs. A corrupt table produces an empty safe page. */
static void OotfaV4_LoadRaw(PlayState* play, uintptr_t address, u32 length) {
    Font* font = &play->msgCtx.font;
    s32 selected = OotfaV4_IsBoundMessage(play) ? OotfaV4_FindBoundMessage(play->msgCtx.textId) : -1;
    u32 expected;

    sOotfaV4UsingExpandedRaw = false;
    sOotfaV4LoadError = false;
    if (selected >= 0) {
        expected = sOotfaV4Messages[selected].rawLength;
        if (expected == 0 || expected > OOTFA_V4_RAW_CAPACITY || length < expected ||
            length > expected + 15 || length > OOTFA_V4_RAW_CAPACITY) {
            sOotfaV4LoadError = true;
        } else {
            sOotfaV4UsingExpandedRaw = length > sizeof(font->msgBuf);
        }
    } else if (length == 0 || length > sizeof(font->msgBuf)) {
        sOotfaV4LoadError = true;
    }
    if (sOotfaV4LoadError) {
        font->msgBuf[0] = MESSAGE_END;
        return;
    }
    DMA_REQUEST_SYNC(OotfaV4_Raw(font), address, length, "ootfa_v4_runtime.inc", 1);
}

static s32 OotfaV4_StockScale(void) {
    return sOotfaV4Compact ? 75 : 100;
}

static s32 OotfaV4_Height(void) {
    return sOotfaV4Compact ? 60 : OOTFA_V4_HEIGHT;
}

static s32 OotfaV4_TopInset(void) {
    return sOotfaV4Compact ? 4 : 8;
}

static void OotfaV4_ScaledBounds(const u8* original, u8* result) {
    s32 scale = OotfaV4_StockScale();
    result[0] = original[0] * scale / 100;
    result[1] = original[1] * scale / 100;
    result[2] = (original[2] * scale + 99) / 100;
    result[3] = (original[3] * scale + 99) / 100;
}

static void OotfaV4_BeginDecode(PlayState* play) {
    s32 i;

    sOotfaV4Active = false;
    sOotfaV4DecodeError = false;
    sOotfaV4Compact = false;
    sOotfaV4PendingRun = -1;
    for (i = 0; i < OOTFA_V4_DECODED; i++) {
        sOotfaV4Positions[i].kind = 0;
    }
    for (i = 0; i < OOTFA_V4_RUNS; i++) {
        sOotfaV4Runs[i].present = false;
    }
    if (gSaveContext.language != LANGUAGE_ENG || sTextIsCredits || sOotfaV4LoadError) {
        return;
    }
    for (i = 0; i < (s32)ARRAY_COUNT(sOotfaV4Messages); i++) {
        if (sOotfaV4Messages[i].textId == play->msgCtx.textId) {
            sOotfaV4Active = true;
            sOotfaV4RawLength = sOotfaV4Messages[i].rawLength;
            sOotfaV4Compact = sOotfaV4Messages[i].compact;
            return;
        }
    }
}

/* Called before the stock English decoder writes any byte. Generated inputs
 * have been fitted offline too; this protects the bounded stock buffers.
 */
static s32 OotfaV4_CheckDecode(MessageContext* msgCtx, s16 decodedPos, s32 charTexIdx) {
    u8 ch;
    s32 extra = 0;
    s32 rawExtra = 0;

    if (!sOotfaV4Active) {
        return true;
    }
    if (decodedPos < 0 || decodedPos >= OOTFA_V4_DECODED || sOotfaV4RawLength == 0 ||
        sOotfaV4RawLength > OotfaV4_RawCapacity(&msgCtx->font) || msgCtx->msgBufPos >= sOotfaV4RawLength ||
        msgCtx->msgBufPos >= OotfaV4_RawCapacity(&msgCtx->font) || charTexIdx < 0 ||
        charTexIdx > (s32)sizeof(msgCtx->font.charTexBuf) || charTexIdx % FONT_CHAR_TEX_SIZE != 0) {
        return false;
    }
    ch = OotfaV4_Raw(&msgCtx->font)[msgCtx->msgBufPos];
    if (sOotfaV4PendingRun >= 0 && ch != MESSAGE_NAME) {
        return false;
    }
    if (ch == MESSAGE_NAME) {
        extra = 7;
        if (sOotfaV4PendingRun < 0 || charTexIdx + 8 * FONT_CHAR_TEX_SIZE > (s32)sizeof(msgCtx->font.charTexBuf)) {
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
    return decodedPos + extra < OOTFA_V4_DECODED && msgCtx->msgBufPos + rawExtra < sOotfaV4RawLength;
}

static void OotfaV4_AbortDecode(MessageContext* msgCtx, s16 decodedPos) {
    if (decodedPos < 0 || decodedPos >= OOTFA_V4_DECODED) {
        decodedPos = OOTFA_V4_DECODED - 1;
    }
    sOotfaV4Positions[decodedPos].kind = 0;
    msgCtx->msgBufDecoded[decodedPos] = MESSAGE_END;
    msgCtx->decodedTextLen = decodedPos;
    msgCtx->textDrawPos = 1;
    msgCtx->msgMode = MSGMODE_TEXT_DISPLAYING;
    sOotfaV4DecodeError = true;
}

/* Return 1 for one emitted glyph, 2 for an anchor (no decoded slot), -1 on
 * malformed input. Return3 emits a positioned stock icon and consumes one cache cell.
 */
static s32 OotfaV4_DecodeEscape(MessageContext* msgCtx, s16 decodedPos, s32 charTexIdx) {
    u8* raw = OotfaV4_Raw(&msgCtx->font);
    u16 pos = msgCtx->msgBufPos;
    u16 glyph;
    u8 run;
    OotfaV4Position* entry;

    if (!sOotfaV4Active || decodedPos < 0 || decodedPos >= OOTFA_V4_DECODED ||
        sOotfaV4PendingRun >= 0 || sOotfaV4RawLength > OotfaV4_RawCapacity(&msgCtx->font) ||
        pos + 6 > sOotfaV4RawLength || pos + 6 > OotfaV4_RawCapacity(&msgCtx->font) || raw[pos] != 0x03) {
        return -1;
    }
    entry = &sOotfaV4Positions[decodedPos];
    if (raw[pos + 1] == OOTFA_V4_GLYPH) {
        glyph = (raw[pos + 2] << 8) | raw[pos + 3];
        if (glyph >= OOTFA_V4_GLYPH_COUNT || raw[pos + 4] > 240 || raw[pos + 5] > 80) {
            return -1;
        }
        if (sOotfaV4GlyphInk[glyph][0] > sOotfaV4GlyphInk[glyph][2] ||
            sOotfaV4GlyphInk[glyph][1] > sOotfaV4GlyphInk[glyph][3] ||
            sOotfaV4GlyphInk[glyph][2] > 16 || sOotfaV4GlyphInk[glyph][3] > 16 ||
            raw[pos + 4] + sOotfaV4GlyphInk[glyph][2] > 240 ||
            raw[pos + 5] + sOotfaV4GlyphInk[glyph][3] > OotfaV4_Height()) {
            return -1;
        }
        entry->glyph = glyph;
        entry->x = raw[pos + 4];
        entry->y = raw[pos + 5];
        entry->kind = OOTFA_V4_GLYPH;
        msgCtx->msgBufDecoded[decodedPos] = MESSAGE_CHAR_SPACE;
        msgCtx->msgBufPos += 6;
        return 1;
    }
    if (raw[pos + 1] == OOTFA_V4_ICON) {
        if (raw[pos + 2] < 0x9F || raw[pos + 2] > 0xAA || raw[pos + 3] + 16 > 240 ||
            raw[pos + 4] + (sOotfaV4Compact ? 12 : 16) > OotfaV4_Height() || raw[pos + 5] != 0 || charTexIdx < 0 ||
            charTexIdx + FONT_CHAR_TEX_SIZE > (s32)sizeof(msgCtx->font.charTexBuf) ||
            charTexIdx % FONT_CHAR_TEX_SIZE != 0) {
            return -1;
        }
        entry->kind = OOTFA_V4_ICON;
        entry->x = raw[pos + 3];
        entry->y = raw[pos + 4];
        msgCtx->msgBufDecoded[decodedPos] = raw[pos + 2];
        Font_LoadChar(&msgCtx->font, raw[pos + 2] - ' ', charTexIdx);
        msgCtx->msgBufPos += 6;
        return 3;
    }
    if (raw[pos + 1] == OOTFA_V4_DYNAMIC) {
        run = raw[pos + 2];
        if (run >= OOTFA_V4_RUNS || sOotfaV4Runs[run].present || raw[pos + 3] > 240 ||
            raw[pos + 4] + (sOotfaV4Compact ? 12 : 16) > OotfaV4_Height() || raw[pos + 5] == 0 || raw[pos + 3] + raw[pos + 5] > 240 ||
            pos + 6 >= sOotfaV4RawLength || pos + 6 >= OotfaV4_RawCapacity(&msgCtx->font) ||
            raw[pos + 6] != MESSAGE_NAME) {
            return -1;
        }
        sOotfaV4Runs[run].present = true;
        sOotfaV4Runs[run].x = raw[pos + 3];
        sOotfaV4Runs[run].y = raw[pos + 4];
        sOotfaV4Runs[run].reserved = raw[pos + 5];
        sOotfaV4Runs[run].actual = 0;
        sOotfaV4PendingRun = run;
        sOotfaV4NameStart = decodedPos;
        msgCtx->msgBufPos += 6;
        return 2;
    }
    return -1;
}

/* The stock NAME branch has already converted the actual saved filename and
 * loaded only its nonspace textures. Keep that cache sequence authoritative.
 */
static s32 OotfaV4_EndName(MessageContext* msgCtx, s16 endPos) {
    s32 i;
    s32 width = 0;
    s32 inkRight = 0;
    s32 occupied;
    const u8* bounds;
    u8 scaledBounds[4];
    u8 ch;
    OotfaV4Position* entry;
    OotfaV4Run* run;

    if (!sOotfaV4Active) {
        return true;
    }
    if (sOotfaV4PendingRun < 0 || sOotfaV4PendingRun >= OOTFA_V4_RUNS || sOotfaV4NameStart < 0 ||
        endPos < sOotfaV4NameStart || endPos > OOTFA_V4_DECODED ||
        endPos - sOotfaV4NameStart > 8) {
        return false;
    }
    run = &sOotfaV4Runs[sOotfaV4PendingRun];
    if (!run->present) {
        return false;
    }
    for (i = sOotfaV4NameStart; i < endPos; i++) {
        ch = msgCtx->msgBufDecoded[i];
        if (ch < ' ' || ch > '~' || !sOotfaV4NameAllowed[ch - ' ']) {
            return false;
        }
        entry = &sOotfaV4Positions[i];
        entry->kind = OOTFA_V4_DYNAMIC;
        entry->run = sOotfaV4PendingRun;
        entry->x = width;
        entry->y = run->y;
        bounds = sOotfaV4NameInk[ch - ' '];
        if (bounds[0] > bounds[2] || bounds[1] > bounds[3] || bounds[2] > 16 || bounds[3] > 16) {
            return false;
        }
        OotfaV4_ScaledBounds(bounds, scaledBounds);
        bounds = scaledBounds;
        if (bounds[2] > bounds[0] && width + bounds[2] > inkRight) {
            inkRight = width + bounds[2];
        }
        width += ch == ' ' ? MESSAGE_SPACE_WIDTH : (s32)sFontWidths[ch - ' '] * OotfaV4_StockScale() / 100;
    }
    occupied = width > inkRight ? width : inkRight;
    if (occupied > run->reserved) {
        return false;
    }
    run->actual = occupied;
    sOotfaV4PendingRun = -1;
    return true;
}

/* Transform original coordinates once. Multiple right-hand reserves can each
 * shrink; their adjustments also affect earlier logical glyphs correctly.
 */
static s16 OotfaV4_Shift(s16 x, u8 y, s16 ownRun) {
    s32 i;
    s16 shifted = x;

    for (i = 0; i < OOTFA_V4_RUNS; i++) {
        if (sOotfaV4Runs[i].present && sOotfaV4Runs[i].y == y &&
            (sOotfaV4Runs[i].x > x || i == ownRun)) {
            shifted += sOotfaV4Runs[i].reserved - sOotfaV4Runs[i].actual;
        }
    }
    return shifted;
}

/* The stock quicktext scanner only skips SHIFT operands. Descriptor operands
 * are gone by this point, but stock SFX/speed/color operands remain atomic.
 * A v3 scan must not mistake their 02/04/09/... values for control opcodes.
 */
static u16 OotfaV4_QuicktextEnd(MessageContext* msgCtx, u16 start) {
    u16 pos = start;
    u16 end = msgCtx->decodedTextLen;
    u8 ch;
    u8 extra;

    if (end >= OOTFA_V4_DECODED) {
        end = OOTFA_V4_DECODED - 1;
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
static s32 OotfaV4_DrawBounds(MessageContext* msgCtx, s16 x, u8 y, const u8* bounds) {
    s32 shadow = msgCtx->textBoxType == TEXTBOX_TYPE_NONE_NO_SHADOW ? 0 : R_TEXT_DROP_SHADOW_OFFSET;

    return bounds[0] <= bounds[2] && bounds[1] <= bounds[3] && bounds[2] <= 16 && bounds[3] <= 16 &&
           shadow >= 0 && shadow <= OOTFA_V4_SHADOW_ALLOWANCE && x >= 0 &&
           x + bounds[2] <= 240 && y + bounds[3] <= OotfaV4_Height() &&
           x + bounds[2] + shadow <= 240 + OOTFA_V4_SHADOW_ALLOWANCE &&
           y + bounds[3] + shadow <= OotfaV4_Height() + OOTFA_V4_SHADOW_ALLOWANCE;
}

/* Returns 0 for a stock/control byte, 1 for an atlas/space byte, and 2 for a
 * dynamic nonspace byte which consumed exactly one stock cached texture.
 */
static s32 OotfaV4_DrawPosition(PlayState* play, s16 pos, u16 charTexIdx, Gfx** gfxP) {
    MessageContext* msgCtx = &play->msgCtx;
    OotfaV4Position* entry;
    OotfaV4Run* run;
    s16 x;
    s16 savedX;
    s16 savedY;
    s16 savedScale;
    void* texture;
    s32 result = 1;
    s32 drawScale = 100;
    const u8* bounds;
    u8 scaledBounds[4];
    static const u8 iconBounds[4] = {0, 0, 16, 16};

    if (!sOotfaV4Active || pos < 0 || pos >= OOTFA_V4_DECODED ||
        sOotfaV4Positions[pos].kind == 0) {
        return 0;
    }
    entry = &sOotfaV4Positions[pos];
    if (entry->kind == OOTFA_V4_GLYPH) {
        if (entry->glyph >= OOTFA_V4_GLYPH_COUNT) {
            sOotfaV4DecodeError = true;
            return 1;
        }
        x = OotfaV4_Shift(entry->x, entry->y, -1);
        texture = (u8*)sOotfaV4Atlas + entry->glyph * FONT_CHAR_TEX_SIZE;
        bounds = sOotfaV4GlyphInk[entry->glyph];
    } else if (entry->kind == OOTFA_V4_ICON) {
        if (charTexIdx + FONT_CHAR_TEX_SIZE > (s32)sizeof(msgCtx->font.charTexBuf) ||
            charTexIdx % FONT_CHAR_TEX_SIZE != 0) {
            sOotfaV4DecodeError = true;
            return 2;
        }
        x = OotfaV4_Shift(entry->x, entry->y, -1);
        bounds = iconBounds;
        texture = &msgCtx->font.charTexBuf[charTexIdx];
        result = 2;
    } else if (entry->kind == OOTFA_V4_DYNAMIC) {
        if (msgCtx->msgBufDecoded[pos] == MESSAGE_CHAR_SPACE) {
            return 1;
        }
        if (entry->run >= OOTFA_V4_RUNS || !sOotfaV4Runs[entry->run].present ||
            charTexIdx + FONT_CHAR_TEX_SIZE > (s32)sizeof(msgCtx->font.charTexBuf) ||
            charTexIdx % FONT_CHAR_TEX_SIZE != 0) {
            sOotfaV4DecodeError = true;
            return 2; /* Preserve the stock cache sequence even when not drawn. */
        }
        run = &sOotfaV4Runs[entry->run];
        x = OotfaV4_Shift(run->x, run->y, entry->run) + entry->x;
        texture = &msgCtx->font.charTexBuf[charTexIdx];
        result = 2;
        if (msgCtx->msgBufDecoded[pos] < ' ' || msgCtx->msgBufDecoded[pos] > '~' ||
            !sOotfaV4NameAllowed[msgCtx->msgBufDecoded[pos] - ' ']) {
            sOotfaV4DecodeError = true;
            return result;
        }
        bounds = sOotfaV4NameInk[msgCtx->msgBufDecoded[pos] - ' '];
    } else {
        sOotfaV4DecodeError = true;
        return 1;
    }
    if (sOotfaV4Compact && entry->kind != OOTFA_V4_GLYPH) {
        if (bounds[0] > bounds[2] || bounds[1] > bounds[3] || bounds[2] > 16 || bounds[3] > 16) {
            sOotfaV4DecodeError = true;
            return result;
        }
        OotfaV4_ScaledBounds(bounds, scaledBounds);
        bounds = scaledBounds;
        drawScale = OotfaV4_StockScale();
    }
    if (!OotfaV4_DrawBounds(msgCtx, x, entry->y, bounds)) {
        sOotfaV4DecodeError = true;
        return result;
    }
    savedX = msgCtx->textPosX;
    savedY = msgCtx->textPosY;
    savedScale = R_TEXT_CHAR_SCALE;
    msgCtx->textPosX = 40 + x;
    msgCtx->textPosY = R_TEXTBOX_Y + OotfaV4_TopInset() + entry->y;
    R_TEXT_CHAR_SCALE = drawScale;
    Message_DrawTextChar(play, texture, gfxP);
    R_TEXT_CHAR_SCALE = savedScale;
    msgCtx->textPosX = savedX;
    msgCtx->textPosY = savedY;
    return result;
}

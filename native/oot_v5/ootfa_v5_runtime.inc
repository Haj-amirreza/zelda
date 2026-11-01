/* V4 memory/layout profile: unchanged six-byte wire; bounded external raw buffer. */
/* Original escaped-stream adapter. Included after stock sFontWidths.
 * The game structures and the stock control state machine retain their ABI.
 * Reconstructed from saved v2 source and v3 protocol evidence.
 * ESC 03 / glyph01 / anchor02 / icon03; not yet game-validated.
 */
#define OOTFA_V5_DECODED 200
#define OOTFA_V5_RUNS 8
#define OOTFA_V5_GLYPH 1
#define OOTFA_V5_DYNAMIC 2
#define OOTFA_V5_ICON 3
#define OOTFA_V5_HEIGHT 64
#define OOTFA_V5_SHADOW_ALLOWANCE 1
#define OOTFA_V5_RAW_CAPACITY 8192

typedef struct {
    u16 glyph;
    u8 x;
    u8 y;
    u8 kind;
    u8 run;
} OotfaV5Position;

typedef struct {
    u8 present;
    u8 x;
    u8 y;
    u8 reserved;
    u8 actual;
} OotfaV5Run;

static OotfaV5Position sOotfaV5Positions[OOTFA_V5_DECODED];
static OotfaV5Run sOotfaV5Runs[OOTFA_V5_RUNS];
static s16 sOotfaV5PendingRun;
static s16 sOotfaV5NameStart;
static u16 sOotfaV5RawLength;
static s32 sOotfaV5Active;
static s32 sOotfaV5DecodeError;
static s32 sOotfaV5UsingExpandedRaw;
static s32 sOotfaV5LoadError;
static s32 sOotfaV5Compact;
static u8 sOotfaV5IconOffset;
static u8 sOotfaV5ChoiceCount;
static u8 sOotfaV5ChoiceX;
static u8 sOotfaV5ChoiceY[3];
/* u64 storage keeps DMA alignment without modifying the stock Font ABI. */
static u64 sOotfaV5RawStorage[OOTFA_V5_RAW_CAPACITY / 8];

static u8* OotfaV5_Raw(Font* font) {
    return sOotfaV5UsingExpandedRaw ? (u8*)sOotfaV5RawStorage : (u8*)font->msgBuf;
}

static s32 OotfaV5_RawCapacity(Font* font) {
    return sOotfaV5UsingExpandedRaw ? (s32)sizeof(sOotfaV5RawStorage) : (s32)sizeof(font->msgBuf);
}

static s32 OotfaV5_FindBoundMessage(u16 textId) {
    s32 i;
    for (i = 0; i < (s32)ARRAY_COUNT(sOotfaV5Messages); i++) {
        if (sOotfaV5Messages[i].textId == textId) {
            return i;
        }
    }
    return -1;
}

static s32 OotfaV5_IsBoundMessage(PlayState* play) {
    return gSaveContext.language == LANGUAGE_ENG && !sTextIsCredits &&
           OotfaV5_FindBoundMessage(play->msgCtx.textId) >= 0;
}

/* Only the version-pinned English load uses this wrapper. The exact DMA size
 * is checked before writing. Stock and font-ordered/Japanese paths keep their
 * original buffers and structs. A corrupt table produces an empty safe page. */
static void OotfaV5_LoadRaw(PlayState* play, uintptr_t address, u32 length) {
    Font* font = &play->msgCtx.font;
    s32 selected = OotfaV5_IsBoundMessage(play) ? OotfaV5_FindBoundMessage(play->msgCtx.textId) : -1;
    u32 expected;

    sOotfaV5UsingExpandedRaw = false;
    sOotfaV5LoadError = false;
    if (selected >= 0) {
        expected = sOotfaV5Messages[selected].rawLength;
        if (expected == 0 || expected > OOTFA_V5_RAW_CAPACITY || length < expected ||
            length > expected + 15 || length > OOTFA_V5_RAW_CAPACITY) {
            sOotfaV5LoadError = true;
        } else {
            sOotfaV5UsingExpandedRaw = length > sizeof(font->msgBuf);
        }
    } else if (length == 0 || length > sizeof(font->msgBuf)) {
        sOotfaV5LoadError = true;
    }
    if (sOotfaV5LoadError) {
        font->msgBuf[0] = MESSAGE_END;
        return;
    }
    DMA_REQUEST_SYNC(OotfaV5_Raw(font), address, length, "ootfa_v5_runtime.inc", 1);
}

static s32 OotfaV5_StockScale(void) {
    return sOotfaV5Compact ? 75 : 100;
}

static s32 OotfaV5_Height(void) {
    return sOotfaV5Compact == 2 ? 63 : (sOotfaV5Compact ? 60 : OOTFA_V5_HEIGHT);
}

static s32 OotfaV5_TopInset(void) {
    return sOotfaV5Compact == 2 ? 1 : (sOotfaV5Compact ? 4 : 8);
}

static void OotfaV5_ScaledBounds(const u8* original, u8* result) {
    s32 scale = OotfaV5_StockScale();
    result[0] = original[0] * scale / 100;
    result[1] = original[1] * scale / 100;
    result[2] = (original[2] * scale + 99) / 100;
    result[3] = (original[3] * scale + 99) / 100;
}

static void OotfaV5_BeginDecode(PlayState* play) {
    s32 i;
    s32 j;

    sOotfaV5Active = false;
    sOotfaV5DecodeError = false;
    sOotfaV5Compact = false;
    sOotfaV5IconOffset = 0;
    sOotfaV5ChoiceCount = 0;
    sOotfaV5PendingRun = -1;
    for (i = 0; i < OOTFA_V5_DECODED; i++) {
        sOotfaV5Positions[i].kind = 0;
    }
    for (i = 0; i < OOTFA_V5_RUNS; i++) {
        sOotfaV5Runs[i].present = false;
    }
    if (gSaveContext.language != LANGUAGE_ENG || sTextIsCredits || sOotfaV5LoadError) {
        return;
    }
    for (i = 0; i < (s32)ARRAY_COUNT(sOotfaV5Messages); i++) {
        if (sOotfaV5Messages[i].textId == play->msgCtx.textId) {
            sOotfaV5Active = true;
            sOotfaV5RawLength = sOotfaV5Messages[i].rawLength;
            sOotfaV5Compact = sOotfaV5Messages[i].compact;
            sOotfaV5IconOffset = sOotfaV5Messages[i].iconOffset;
            if (sOotfaV5Compact > 2 || sOotfaV5IconOffset > 2 ||
                (!sOotfaV5Compact && sOotfaV5IconOffset != 0)) {
                sOotfaV5DecodeError = true;
                return;
            }
            for (j = 0; j < (s32)ARRAY_COUNT(sOotfaV5Choices); j++) {
                if (sOotfaV5Choices[j].textId == play->msgCtx.textId &&
                    sOotfaV5Choices[j].rawStart == play->msgCtx.msgBufPos) {
                    s32 row;
                    u8 count = sOotfaV5Choices[j].count;

                    if (sOotfaV5ChoiceCount != 0 || !sOotfaV5Compact || (count != 2 && count != 3) ||
                        sOotfaV5Choices[j].x + 12 > 240) {
                        sOotfaV5DecodeError = true;
                        return;
                    }
                    for (row = 0; row < count; row++) {
                        u8 y = sOotfaV5Choices[j].y[row];
                        if (y + 12 > OotfaV5_Height() ||
                            (row > 0 && y < sOotfaV5ChoiceY[row - 1] + 13)) {
                            sOotfaV5DecodeError = true;
                            return;
                        }
                        sOotfaV5ChoiceY[row] = y;
                    }
                    sOotfaV5ChoiceCount = count;
                    sOotfaV5ChoiceX = sOotfaV5Choices[j].x;
                }
            }
            return;
        }
    }
}

/* Stock code owns stick repeat/clamping and choiceIndex. Only its cursor
 * position is adapted, after Message_HandleChoiceSelection has run. */
static s32 OotfaV5_ChoiceCursor(PlayState* play, s32 count) {
    MessageContext* msgCtx = &play->msgCtx;
    u8 index = msgCtx->choiceIndex;

    if (!sOotfaV5Active || !sOotfaV5Compact || sOotfaV5DecodeError ||
        gSaveContext.language != LANGUAGE_ENG || sTextIsCredits ||
        count != sOotfaV5ChoiceCount || index >= count || (count != 2 && count != 3)) {
        return false;
    }
    msgCtx->textPosX = 40 + sOotfaV5ChoiceX;
    msgCtx->textPosY = R_TEXTBOX_Y + OotfaV5_TopInset() + sOotfaV5ChoiceY[index];
    return true;
}

/* Called before the stock English decoder writes any byte. Generated inputs
 * have been fitted offline too; this protects the bounded stock buffers.
 */
static s32 OotfaV5_CheckDecode(MessageContext* msgCtx, s16 decodedPos, s32 charTexIdx) {
    u8 ch;
    s32 extra = 0;
    s32 rawExtra = 0;

    if (!sOotfaV5Active) {
        return true;
    }
    if (sOotfaV5DecodeError || decodedPos < 0 || decodedPos >= OOTFA_V5_DECODED || sOotfaV5RawLength == 0 ||
        sOotfaV5RawLength > OotfaV5_RawCapacity(&msgCtx->font) || msgCtx->msgBufPos >= sOotfaV5RawLength ||
        msgCtx->msgBufPos >= OotfaV5_RawCapacity(&msgCtx->font) || charTexIdx < 0 ||
        charTexIdx > (s32)sizeof(msgCtx->font.charTexBuf) || charTexIdx % FONT_CHAR_TEX_SIZE != 0) {
        return false;
    }
    ch = OotfaV5_Raw(&msgCtx->font)[msgCtx->msgBufPos];
    if (sOotfaV5PendingRun >= 0 && ch != MESSAGE_NAME) {
        return false;
    }
    if (ch == MESSAGE_NAME) {
        extra = 7;
        if (sOotfaV5PendingRun < 0 || charTexIdx + 8 * FONT_CHAR_TEX_SIZE > (s32)sizeof(msgCtx->font.charTexBuf)) {
            return false;
        }
    } else if (ch == MESSAGE_TWO_CHOICE || ch == MESSAGE_THREE_CHOICE) {
        if (sOotfaV5ChoiceCount != (ch == MESSAGE_TWO_CHOICE ? 2 : 3)) {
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
    return decodedPos + extra < OOTFA_V5_DECODED && msgCtx->msgBufPos + rawExtra < sOotfaV5RawLength;
}

static void OotfaV5_AbortDecode(MessageContext* msgCtx, s16 decodedPos) {
    if (decodedPos < 0 || decodedPos >= OOTFA_V5_DECODED) {
        decodedPos = OOTFA_V5_DECODED - 1;
    }
    sOotfaV5Positions[decodedPos].kind = 0;
    msgCtx->msgBufDecoded[decodedPos] = MESSAGE_END;
    msgCtx->decodedTextLen = decodedPos;
    msgCtx->textDrawPos = 1;
    msgCtx->msgMode = MSGMODE_TEXT_DISPLAYING;
    sOotfaV5DecodeError = true;
}

/* Return 1 for one emitted glyph, 2 for an anchor (no decoded slot), -1 on
 * malformed input. Return3 emits a positioned stock icon and consumes one cache cell.
 */
static s32 OotfaV5_DecodeEscape(MessageContext* msgCtx, s16 decodedPos, s32 charTexIdx) {
    u8* raw = OotfaV5_Raw(&msgCtx->font);
    u16 pos = msgCtx->msgBufPos;
    u16 glyph;
    u8 run;
    OotfaV5Position* entry;

    if (!sOotfaV5Active || decodedPos < 0 || decodedPos >= OOTFA_V5_DECODED ||
        sOotfaV5PendingRun >= 0 || sOotfaV5RawLength > OotfaV5_RawCapacity(&msgCtx->font) ||
        pos + 6 > sOotfaV5RawLength || pos + 6 > OotfaV5_RawCapacity(&msgCtx->font) || raw[pos] != 0x03) {
        return -1;
    }
    entry = &sOotfaV5Positions[decodedPos];
    if (raw[pos + 1] == OOTFA_V5_GLYPH) {
        glyph = (raw[pos + 2] << 8) | raw[pos + 3];
        if (glyph >= OOTFA_V5_GLYPH_COUNT || raw[pos + 4] > 240 || raw[pos + 5] > 80) {
            return -1;
        }
        if (sOotfaV5GlyphInk[glyph][0] > sOotfaV5GlyphInk[glyph][2] ||
            sOotfaV5GlyphInk[glyph][1] > sOotfaV5GlyphInk[glyph][3] ||
            sOotfaV5GlyphInk[glyph][2] > 16 || sOotfaV5GlyphInk[glyph][3] > 16 ||
            raw[pos + 4] + sOotfaV5GlyphInk[glyph][2] > 240 ||
            raw[pos + 5] + sOotfaV5GlyphInk[glyph][3] > OotfaV5_Height()) {
            return -1;
        }
        entry->glyph = glyph;
        entry->x = raw[pos + 4];
        entry->y = raw[pos + 5];
        entry->kind = OOTFA_V5_GLYPH;
        msgCtx->msgBufDecoded[decodedPos] = MESSAGE_CHAR_SPACE;
        msgCtx->msgBufPos += 6;
        return 1;
    }
    if (raw[pos + 1] == OOTFA_V5_ICON) {
        if (raw[pos + 2] < 0x9F || raw[pos + 2] > 0xAA || raw[pos + 3] + 16 > 240 ||
            raw[pos + 4] < sOotfaV5IconOffset ||
            raw[pos + 4] + (sOotfaV5Compact ? 12 : 16) > OotfaV5_Height() || raw[pos + 5] != 0 || charTexIdx < 0 ||
            charTexIdx + FONT_CHAR_TEX_SIZE > (s32)sizeof(msgCtx->font.charTexBuf) ||
            charTexIdx % FONT_CHAR_TEX_SIZE != 0) {
            return -1;
        }
        entry->kind = OOTFA_V5_ICON;
        entry->x = raw[pos + 3];
        entry->y = raw[pos + 4];
        msgCtx->msgBufDecoded[decodedPos] = raw[pos + 2];
        Font_LoadChar(&msgCtx->font, raw[pos + 2] - ' ', charTexIdx);
        msgCtx->msgBufPos += 6;
        return 3;
    }
    if (raw[pos + 1] == OOTFA_V5_DYNAMIC) {
        run = raw[pos + 2];
        if (run >= OOTFA_V5_RUNS || sOotfaV5Runs[run].present || raw[pos + 3] > 240 ||
            raw[pos + 4] + (sOotfaV5Compact ? 12 : 16) > OotfaV5_Height() || raw[pos + 5] == 0 || raw[pos + 3] + raw[pos + 5] > 240 ||
            pos + 6 >= sOotfaV5RawLength || pos + 6 >= OotfaV5_RawCapacity(&msgCtx->font) ||
            raw[pos + 6] != MESSAGE_NAME) {
            return -1;
        }
        sOotfaV5Runs[run].present = true;
        sOotfaV5Runs[run].x = raw[pos + 3];
        sOotfaV5Runs[run].y = raw[pos + 4];
        sOotfaV5Runs[run].reserved = raw[pos + 5];
        sOotfaV5Runs[run].actual = 0;
        sOotfaV5PendingRun = run;
        sOotfaV5NameStart = decodedPos;
        msgCtx->msgBufPos += 6;
        return 2;
    }
    return -1;
}

/* The stock NAME branch has already converted the actual saved filename and
 * loaded only its nonspace textures. Keep that cache sequence authoritative.
 */
static s32 OotfaV5_EndName(MessageContext* msgCtx, s16 endPos) {
    s32 i;
    s32 width = 0;
    s32 inkRight = 0;
    s32 occupied;
    const u8* bounds;
    u8 scaledBounds[4];
    u8 ch;
    OotfaV5Position* entry;
    OotfaV5Run* run;

    if (!sOotfaV5Active) {
        return true;
    }
    if (sOotfaV5PendingRun < 0 || sOotfaV5PendingRun >= OOTFA_V5_RUNS || sOotfaV5NameStart < 0 ||
        endPos < sOotfaV5NameStart || endPos > OOTFA_V5_DECODED ||
        endPos - sOotfaV5NameStart > 8) {
        return false;
    }
    run = &sOotfaV5Runs[sOotfaV5PendingRun];
    if (!run->present) {
        return false;
    }
    for (i = sOotfaV5NameStart; i < endPos; i++) {
        ch = msgCtx->msgBufDecoded[i];
        if (ch < ' ' || ch > '~' || !sOotfaV5NameAllowed[ch - ' ']) {
            return false;
        }
        entry = &sOotfaV5Positions[i];
        entry->kind = OOTFA_V5_DYNAMIC;
        entry->run = sOotfaV5PendingRun;
        entry->x = width;
        entry->y = run->y;
        bounds = sOotfaV5NameInk[ch - ' '];
        if (bounds[0] > bounds[2] || bounds[1] > bounds[3] || bounds[2] > 16 || bounds[3] > 16) {
            return false;
        }
        OotfaV5_ScaledBounds(bounds, scaledBounds);
        bounds = scaledBounds;
        if (bounds[2] > bounds[0] && width + bounds[2] > inkRight) {
            inkRight = width + bounds[2];
        }
        width += ch == ' ' ? MESSAGE_SPACE_WIDTH : (s32)sFontWidths[ch - ' '] * OotfaV5_StockScale() / 100;
    }
    occupied = width > inkRight ? width : inkRight;
    if (occupied > run->reserved) {
        return false;
    }
    run->actual = occupied;
    sOotfaV5PendingRun = -1;
    return true;
}

/* Transform original coordinates once. Multiple right-hand reserves can each
 * shrink; their adjustments also affect earlier logical glyphs correctly.
 */
static s16 OotfaV5_Shift(s16 x, u8 y, s16 ownRun) {
    s32 i;
    s16 shifted = x;

    for (i = 0; i < OOTFA_V5_RUNS; i++) {
        if (sOotfaV5Runs[i].present && sOotfaV5Runs[i].y == y &&
            (sOotfaV5Runs[i].x > x || i == ownRun)) {
            shifted += sOotfaV5Runs[i].reserved - sOotfaV5Runs[i].actual;
        }
    }
    return shifted;
}

/* The stock quicktext scanner only skips SHIFT operands. Descriptor operands
 * are gone by this point, but stock SFX/speed/color operands remain atomic.
 * A v3 scan must not mistake their 02/04/09/... values for control opcodes.
 */
static u16 OotfaV5_QuicktextEnd(MessageContext* msgCtx, u16 start) {
    u16 pos = start;
    u16 end = msgCtx->decodedTextLen;
    u8 ch;
    u8 extra;

    if (end >= OOTFA_V5_DECODED) {
        end = OOTFA_V5_DECODED - 1;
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
static s32 OotfaV5_DrawBounds(MessageContext* msgCtx, s16 x, u8 y, const u8* bounds) {
    s32 shadow = msgCtx->textBoxType == TEXTBOX_TYPE_NONE_NO_SHADOW ? 0 : R_TEXT_DROP_SHADOW_OFFSET;

    return bounds[0] <= bounds[2] && bounds[1] <= bounds[3] && bounds[2] <= 16 && bounds[3] <= 16 &&
           shadow >= 0 && shadow <= OOTFA_V5_SHADOW_ALLOWANCE && x >= 0 &&
           x + bounds[2] <= 240 && y + bounds[3] <= OotfaV5_Height() &&
           x + bounds[2] + shadow <= 240 + OOTFA_V5_SHADOW_ALLOWANCE &&
           y + bounds[3] + shadow <= OotfaV5_Height() + OOTFA_V5_SHADOW_ALLOWANCE;
}

/* Returns 0 for a stock/control byte, 1 for an atlas/space byte, and 2 for a
 * dynamic nonspace byte which consumed exactly one stock cached texture.
 */
static s32 OotfaV5_DrawPosition(PlayState* play, s16 pos, u16 charTexIdx, Gfx** gfxP) {
    MessageContext* msgCtx = &play->msgCtx;
    OotfaV5Position* entry;
    OotfaV5Run* run;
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

    if (!sOotfaV5Active || pos < 0 || pos >= OOTFA_V5_DECODED ||
        sOotfaV5Positions[pos].kind == 0) {
        return 0;
    }
    entry = &sOotfaV5Positions[pos];
    if (entry->kind == OOTFA_V5_GLYPH) {
        if (entry->glyph >= OOTFA_V5_GLYPH_COUNT) {
            sOotfaV5DecodeError = true;
            return 1;
        }
        x = OotfaV5_Shift(entry->x, entry->y, -1);
        texture = (u8*)sOotfaV5Atlas + entry->glyph * FONT_CHAR_TEX_SIZE;
        bounds = sOotfaV5GlyphInk[entry->glyph];
    } else if (entry->kind == OOTFA_V5_ICON) {
        if (charTexIdx + FONT_CHAR_TEX_SIZE > (s32)sizeof(msgCtx->font.charTexBuf) ||
            charTexIdx % FONT_CHAR_TEX_SIZE != 0) {
            sOotfaV5DecodeError = true;
            return 2;
        }
        /* Icon pixels have a small baseline offset. NAME shrinking is grouped
         * by the logical row, while draw Y remains the exact encoded origin. */
        x = OotfaV5_Shift(entry->x, entry->y - sOotfaV5IconOffset, -1);
        bounds = iconBounds;
        texture = &msgCtx->font.charTexBuf[charTexIdx];
        result = 2;
    } else if (entry->kind == OOTFA_V5_DYNAMIC) {
        if (msgCtx->msgBufDecoded[pos] == MESSAGE_CHAR_SPACE) {
            return 1;
        }
        if (entry->run >= OOTFA_V5_RUNS || !sOotfaV5Runs[entry->run].present ||
            charTexIdx + FONT_CHAR_TEX_SIZE > (s32)sizeof(msgCtx->font.charTexBuf) ||
            charTexIdx % FONT_CHAR_TEX_SIZE != 0) {
            sOotfaV5DecodeError = true;
            return 2; /* Preserve the stock cache sequence even when not drawn. */
        }
        run = &sOotfaV5Runs[entry->run];
        x = OotfaV5_Shift(run->x, run->y, entry->run) + entry->x;
        texture = &msgCtx->font.charTexBuf[charTexIdx];
        result = 2;
        if (msgCtx->msgBufDecoded[pos] < ' ' || msgCtx->msgBufDecoded[pos] > '~' ||
            !sOotfaV5NameAllowed[msgCtx->msgBufDecoded[pos] - ' ']) {
            sOotfaV5DecodeError = true;
            return result;
        }
        bounds = sOotfaV5NameInk[msgCtx->msgBufDecoded[pos] - ' '];
    } else {
        sOotfaV5DecodeError = true;
        return 1;
    }
    if (sOotfaV5Compact && entry->kind != OOTFA_V5_GLYPH) {
        if (bounds[0] > bounds[2] || bounds[1] > bounds[3] || bounds[2] > 16 || bounds[3] > 16) {
            sOotfaV5DecodeError = true;
            return result;
        }
        OotfaV5_ScaledBounds(bounds, scaledBounds);
        bounds = scaledBounds;
        drawScale = OotfaV5_StockScale();
    }
    if (!OotfaV5_DrawBounds(msgCtx, x, entry->y, bounds)) {
        sOotfaV5DecodeError = true;
        return result;
    }
    savedX = msgCtx->textPosX;
    savedY = msgCtx->textPosY;
    savedScale = R_TEXT_CHAR_SCALE;
    msgCtx->textPosX = 40 + x;
    msgCtx->textPosY = R_TEXTBOX_Y + OotfaV5_TopInset() + entry->y;
    R_TEXT_CHAR_SCALE = drawScale;
    Message_DrawTextChar(play, texture, gfxP);
    R_TEXT_CHAR_SCALE = savedScale;
    msgCtx->textPosX = savedX;
    msgCtx->textPosY = savedY;
    return result;
}

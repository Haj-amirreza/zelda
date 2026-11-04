/* v8: cluster bearings plus OCARINA icons immune to stock cache blanking.
 * Internal v6 ABI names and existing cache/reveal accounting are preserved. */
/* V4 memory/layout profile: unchanged six-byte wire; bounded external raw buffer. */
/* Original escaped-stream adapter. Included after stock sFontWidths.
 * The game structures and the stock control state machine retain their ABI.
 * Reconstructed from saved v2 source and v3 protocol evidence.
 * ESC 03 / glyph01 / anchor02 / icon03; not yet game-validated.
 */
#define OOTFA_V6_DECODED 200
#define OOTFA_V6_RUNS 8
#define OOTFA_V6_GLYPH 1
#define OOTFA_V6_DYNAMIC 2
#define OOTFA_V6_ICON 3
#define OOTFA_V6_HEIGHT 64
#define OOTFA_V6_SHADOW_ALLOWANCE 1
#define OOTFA_V6_RAW_CAPACITY 8192

typedef struct {
    u16 glyph;
    u8 x;
    u8 y;
    u8 kind;
    u8 run;
} OotfaV6Position;

typedef struct {
    u8 present;
    u8 x;
    u8 y;
    u8 reserved;
    u8 actual;
    u8 opcode;
} OotfaV6Run;

static OotfaV6Position sOotfaV6Positions[OOTFA_V6_DECODED];
static OotfaV6Run sOotfaV6Runs[OOTFA_V6_RUNS];
static s16 sOotfaV6PendingRun;
static s16 sOotfaV6NameStart;
static u8 sOotfaV6PendingKind;
static u8 sOotfaV6PendingSlots;
static u16 sOotfaV6PendingRawStart;
static u16 sOotfaV6RawLength;
static s32 sOotfaV6Active;
static s32 sOotfaV6DecodeError;
static s32 sOotfaV6UsingExpandedRaw;
static s32 sOotfaV6LoadError;
static s32 sOotfaV6Compact;
static u8 sOotfaV6IconOffset;
static u8 sOotfaV6OcarinaHeader;
static u8 sOotfaV6ChoiceCount;
static u8 sOotfaV6ChoiceX;
static u8 sOotfaV6ChoiceY[3];
/* u64 storage keeps DMA alignment without modifying the stock Font ABI. */
static u64 sOotfaV6RawStorage[OOTFA_V6_RAW_CAPACITY / 8];

static u8* OotfaV6_Raw(Font* font) {
    return sOotfaV6UsingExpandedRaw ? (u8*)sOotfaV6RawStorage : (u8*)font->msgBuf;
}

static s32 OotfaV6_RawCapacity(Font* font) {
    return sOotfaV6UsingExpandedRaw ? (s32)sizeof(sOotfaV6RawStorage) : (s32)sizeof(font->msgBuf);
}

static s32 OotfaV6_FindBoundMessage(u16 textId) {
    s32 i;
    for (i = 0; i < (s32)ARRAY_COUNT(sOotfaV6Messages); i++) {
        if (sOotfaV6Messages[i].textId == textId) {
            return i;
        }
    }
    return -1;
}

static s32 OotfaV6_IsBoundMessage(PlayState* play) {
    return gSaveContext.language == LANGUAGE_ENG && !sTextIsCredits &&
           OotfaV6_FindBoundMessage(play->msgCtx.textId) >= 0;
}

/* Only the version-pinned English load uses this wrapper. The exact DMA size
 * is checked before writing. Stock and font-ordered/Japanese paths keep their
 * original buffers and structs. A corrupt table produces an empty safe page. */
static void OotfaV6_LoadRaw(PlayState* play, uintptr_t address, u32 length) {
    Font* font = &play->msgCtx.font;
    s32 selected = OotfaV6_IsBoundMessage(play) ? OotfaV6_FindBoundMessage(play->msgCtx.textId) : -1;
    u32 expected;

    sOotfaV6UsingExpandedRaw = false;
    sOotfaV6LoadError = false;
    if (selected >= 0) {
        expected = sOotfaV6Messages[selected].rawLength;
        if (expected == 0 || expected > OOTFA_V6_RAW_CAPACITY || length < expected ||
            length > expected + 15 || length > OOTFA_V6_RAW_CAPACITY) {
            sOotfaV6LoadError = true;
        } else {
            sOotfaV6UsingExpandedRaw = length > sizeof(font->msgBuf);
        }
    } else if (length == 0 || length > sizeof(font->msgBuf)) {
        sOotfaV6LoadError = true;
    }
    if (sOotfaV6LoadError) {
        font->msgBuf[0] = MESSAGE_END;
        return;
    }
    DMA_REQUEST_SYNC(OotfaV6_Raw(font), address, length, "ootfa_v5_runtime.inc", 1);
}

static s32 OotfaV6_StockScale(void) {
    return sOotfaV6Compact ? 75 : 100;
}

static s32 OotfaV6_Height(void) {
    if (sOotfaV6OcarinaHeader) return 16;
    return sOotfaV6Compact == 2 ? 63 : (sOotfaV6Compact ? 60 : OOTFA_V6_HEIGHT);
}

static s32 OotfaV6_TopInset(void) {
    return sOotfaV6Compact == 2 ? 1 : (sOotfaV6Compact ? 4 : 8);
}

static void OotfaV6_ScaledBounds(const u8* original, u8* result) {
    s32 scale = OotfaV6_StockScale();
    result[0] = original[0] * scale / 100;
    result[1] = original[1] * scale / 100;
    result[2] = (original[2] * scale + 99) / 100;
    result[3] = (original[3] * scale + 99) / 100;
}

static void OotfaV6_BeginDecode(PlayState* play) {
    s32 i;
    s32 j;

    sOotfaV6Active = false;
    sOotfaV6DecodeError = false;
    sOotfaV6Compact = false;
    sOotfaV6IconOffset = 0;
    sOotfaV6OcarinaHeader = 0;
    sOotfaV6ChoiceCount = 0;
    sOotfaV6PendingRun = -1;
    sOotfaV6PendingKind = 0;
    sOotfaV6PendingSlots = 0;
    for (i = 0; i < OOTFA_V6_DECODED; i++) {
        sOotfaV6Positions[i].kind = 0;
    }
    for (i = 0; i < OOTFA_V6_RUNS; i++) {
        sOotfaV6Runs[i].present = false;
    }
    if (gSaveContext.language != LANGUAGE_ENG || sTextIsCredits || sOotfaV6LoadError) {
        return;
    }
    for (i = 0; i < (s32)ARRAY_COUNT(sOotfaV6Messages); i++) {
        if (sOotfaV6Messages[i].textId == play->msgCtx.textId) {
            sOotfaV6Active = true;
            sOotfaV6RawLength = sOotfaV6Messages[i].rawLength;
            sOotfaV6Compact = sOotfaV6Messages[i].compact;
            sOotfaV6IconOffset = sOotfaV6Messages[i].iconOffset;
            sOotfaV6OcarinaHeader = play->msgCtx.textId >= 0x086D && play->msgCtx.textId <= 0x087C &&
                                     play->msgCtx.textBoxType == 3 && sOotfaV6Compact == 1;
            if (sOotfaV6Compact > 2 || sOotfaV6IconOffset > 2 ||
                (!sOotfaV6Compact && sOotfaV6IconOffset != 0)) {
                sOotfaV6DecodeError = true;
                return;
            }
            for (j = 0; j < (s32)ARRAY_COUNT(sOotfaV6Choices); j++) {
                if (sOotfaV6Choices[j].textId == play->msgCtx.textId &&
                    sOotfaV6Choices[j].rawStart == play->msgCtx.msgBufPos) {
                    s32 row;
                    u8 count = sOotfaV6Choices[j].count;

                    if (sOotfaV6ChoiceCount != 0 || !sOotfaV6Compact || (count != 2 && count != 3) ||
                        sOotfaV6Choices[j].x + 12 > 240) {
                        sOotfaV6DecodeError = true;
                        return;
                    }
                    for (row = 0; row < count; row++) {
                        u8 y = sOotfaV6Choices[j].y[row];
                        if (y + 12 > OotfaV6_Height() ||
                            (row > 0 && y < sOotfaV6ChoiceY[row - 1] + 13)) {
                            sOotfaV6DecodeError = true;
                            return;
                        }
                        sOotfaV6ChoiceY[row] = y;
                    }
                    sOotfaV6ChoiceCount = count;
                    sOotfaV6ChoiceX = sOotfaV6Choices[j].x;
                }
            }
            return;
        }
    }
}

/* Stock code owns stick repeat/clamping and choiceIndex. Only its cursor
 * position is adapted, after Message_HandleChoiceSelection has run. */
static s32 OotfaV6_ChoiceCursor(PlayState* play, s32 count) {
    MessageContext* msgCtx = &play->msgCtx;
    u8 index = msgCtx->choiceIndex;

    if (!sOotfaV6Active || !sOotfaV6Compact || sOotfaV6DecodeError ||
        gSaveContext.language != LANGUAGE_ENG || sTextIsCredits ||
        count != sOotfaV6ChoiceCount || index >= count || (count != 2 && count != 3)) {
        return false;
    }
    msgCtx->textPosX = 40 + sOotfaV6ChoiceX;
    msgCtx->textPosY = R_TEXTBOX_Y + OotfaV6_TopInset() + sOotfaV6ChoiceY[index];
    return true;
}

/* Called before the stock English decoder writes any byte. Generated inputs
 * have been fitted offline too; this protects the bounded stock buffers.
 */
static s32 OotfaV6_IsNumber(u8 ch) {
    return ch == MESSAGE_TOKENS || ch == MESSAGE_TIME || ch == MESSAGE_POINTS ||
           ch == MESSAGE_FISH_INFO || ch == MESSAGE_HIGHSCORE ||
           ch == MESSAGE_RACE_TIME || ch == MESSAGE_MARATHON_TIME;
}

/* These limits protect the unmodified retail handler before its first font DMA.
 * Values are never clamped or substituted; inactive stock messages stay stock. */
static s32 OotfaV6_NumberSlots(MessageContext* msgCtx, u8 ch) {
    s32 value;
    u8 index;
    if (ch == MESSAGE_TIME) {
        return 5;
    }
    if (ch == MESSAGE_TOKENS) {
        value = gSaveContext.save.info.inventory.gsTokens;
        return value >= 0 && value <= 999 ? 3 : 0;
    }
    if (ch == MESSAGE_POINTS || ch == MESSAGE_FISH_INFO) {
        value = gSaveContext.minigameScore;
        return value >= 0 && value <= (ch == MESSAGE_POINTS ? 9999 : 99) ?
               (ch == MESSAGE_POINTS ? 4 : 2) : 0;
    }
    if (ch == MESSAGE_RACE_TIME || ch == MESSAGE_MARATHON_TIME) {
        value = ch == MESSAGE_RACE_TIME ? gSaveContext.timerSeconds : gSaveContext.subTimerSeconds;
        return value >= 0 && value <= 5999 ? 6 : 0;
    }
    if (ch != MESSAGE_HIGHSCORE || msgCtx->msgBufPos + 1 >= sOotfaV6RawLength ||
        msgCtx->msgBufPos + 1 >= OotfaV6_RawCapacity(&msgCtx->font)) {
        return 0;
    }
    index = OotfaV6_Raw(&msgCtx->font)[msgCtx->msgBufPos + 1];
    if (index > 6 || index == 5) {
        return 0;
    }
    if (index == 2) {
        /* Retail masks each fishing value to seven bits, then converts weight.
         * Even its largest input produces fewer than four decimal digits. */
        return 4;
    }
    value = (u16)HIGH_SCORE(index);
    if (index == 0 || index == 1) {
        return value <= 9999 ? 4 : 0;
    }
    return value <= 5999 ? 6 : 0;
}

static s32 OotfaV6_NumberChar(u8 ch) {
    return (ch >= '0' && ch <= '9') || ch == ':' || ch == '"';
}

static s32 OotfaV6_CheckDecode(MessageContext* msgCtx, s16 decodedPos, s32 charTexIdx) {
    u8 ch;
    s32 extra = 0;
    s32 rawExtra = 0;
    s32 slots;

    if (!sOotfaV6Active) {
        return true;
    }
    if (sOotfaV6DecodeError || decodedPos < 0 || decodedPos >= OOTFA_V6_DECODED || sOotfaV6RawLength == 0 ||
        sOotfaV6RawLength > OotfaV6_RawCapacity(&msgCtx->font) || msgCtx->msgBufPos >= sOotfaV6RawLength ||
        msgCtx->msgBufPos >= OotfaV6_RawCapacity(&msgCtx->font) || charTexIdx < 0 ||
        charTexIdx > (s32)sizeof(msgCtx->font.charTexBuf) || charTexIdx % FONT_CHAR_TEX_SIZE != 0) {
        return false;
    }
    ch = OotfaV6_Raw(&msgCtx->font)[msgCtx->msgBufPos];
    if (sOotfaV6PendingRun >= 0 &&
        (ch != sOotfaV6PendingKind || msgCtx->msgBufPos != sOotfaV6PendingRawStart)) {
        return false;
    }
    if (ch == MESSAGE_NAME) {
        extra = 7;
        if (sOotfaV6PendingRun < 0 ||
            charTexIdx + 8 * FONT_CHAR_TEX_SIZE > (s32)sizeof(msgCtx->font.charTexBuf)) {
            return false;
        }
    } else if (OotfaV6_IsNumber(ch)) {
        slots = OotfaV6_NumberSlots(msgCtx, ch);
        if (sOotfaV6PendingRun < 0 || !slots ||
            charTexIdx + slots * FONT_CHAR_TEX_SIZE > (s32)sizeof(msgCtx->font.charTexBuf)) {
            return false;
        }
        sOotfaV6PendingSlots = slots;
        extra = slots - 1;
        rawExtra = ch == MESSAGE_HIGHSCORE ? 1 : 0;
    } else if (ch == MESSAGE_OCARINA) {
        if (!sOotfaV6OcarinaHeader || sOotfaV6PendingRun >= 0 ||
            msgCtx->msgBufPos + 1 >= sOotfaV6RawLength ||
            OotfaV6_Raw(&msgCtx->font)[msgCtx->msgBufPos + 1] != MESSAGE_END) return false;
    } else if (ch == MESSAGE_TWO_CHOICE || ch == MESSAGE_THREE_CHOICE) {
        if (sOotfaV6ChoiceCount != (ch == MESSAGE_TWO_CHOICE ? 2 : 3)) {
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
    if (ch != MESSAGE_NAME && !OotfaV6_IsNumber(ch)) {
        rawExtra = extra;
    }
    return decodedPos + extra < OOTFA_V6_DECODED && msgCtx->msgBufPos + rawExtra < sOotfaV6RawLength;
}

static void OotfaV6_AbortDecode(MessageContext* msgCtx, s16 decodedPos) {
    if (decodedPos < 0 || decodedPos >= OOTFA_V6_DECODED) {
        decodedPos = OOTFA_V6_DECODED - 1;
    }
    sOotfaV6Positions[decodedPos].kind = 0;
    msgCtx->msgBufDecoded[decodedPos] = MESSAGE_END;
    msgCtx->decodedTextLen = decodedPos;
    msgCtx->textDrawPos = 1;
    msgCtx->msgMode = MSGMODE_TEXT_DISPLAYING;
    sOotfaV6DecodeError = true;
}

/* Return 1 for one emitted glyph, 2 for an anchor (no decoded slot), -1 on
 * malformed input. Return3 emits a positioned stock icon and consumes one cache cell.
 */
static s32 OotfaV6_DecodeEscape(MessageContext* msgCtx, s16 decodedPos, s32 charTexIdx) {
    u8* raw = OotfaV6_Raw(&msgCtx->font);
    u16 pos = msgCtx->msgBufPos;
    u16 glyph;
    u8 run;
    OotfaV6Position* entry;

    if (!sOotfaV6Active || decodedPos < 0 || decodedPos >= OOTFA_V6_DECODED ||
        sOotfaV6PendingRun >= 0 || sOotfaV6RawLength > OotfaV6_RawCapacity(&msgCtx->font) ||
        pos + 6 > sOotfaV6RawLength || pos + 6 > OotfaV6_RawCapacity(&msgCtx->font) || raw[pos] != 0x03) {
        return -1;
    }
    entry = &sOotfaV6Positions[decodedPos];
    if (raw[pos + 1] == OOTFA_V6_GLYPH) {
        glyph = (raw[pos + 2] << 8) | raw[pos + 3];
        if (glyph >= OOTFA_V6_GLYPH_COUNT || raw[pos + 4] > 240 || raw[pos + 5] > 80) {
            return -1;
        }
        if (sOotfaV6GlyphInk[glyph][0] > sOotfaV6GlyphInk[glyph][2] ||
            sOotfaV6GlyphInk[glyph][1] > sOotfaV6GlyphInk[glyph][3] ||
            sOotfaV6GlyphInk[glyph][2] > 16 || sOotfaV6GlyphInk[glyph][3] > 16 ||
            raw[pos + 4] + sOotfaV6GlyphInk[glyph][2] > 240 ||
            raw[pos + 5] + sOotfaV6GlyphInk[glyph][3] > OotfaV6_Height()) {
            return -1;
        }
        /* The draw origin differs from the logical row for attached marks.
         * Recover only through the bounded per-index table, never proximity. */
        if ((s16)raw[pos + 5] + (s16)sOotfaV7GlyphRowShift[glyph] < 0 ||
            (s16)raw[pos + 5] + (s16)sOotfaV7GlyphRowShift[glyph] > 80) {
            return -1;
        }
        entry->glyph = glyph;
        entry->x = raw[pos + 4];
        entry->y = raw[pos + 5];
        entry->kind = OOTFA_V6_GLYPH;
        msgCtx->msgBufDecoded[decodedPos] = MESSAGE_CHAR_SPACE;
        msgCtx->msgBufPos += 6;
        return 1;
    }
    if (raw[pos + 1] == OOTFA_V6_ICON) {
        if (raw[pos + 2] < 0x9F || raw[pos + 2] > 0xAA || raw[pos + 3] + 16 > 240 ||
            raw[pos + 4] < sOotfaV6IconOffset ||
            raw[pos + 4] + (sOotfaV6Compact ? 12 : 16) > OotfaV6_Height() || raw[pos + 5] != 0 || charTexIdx < 0 ||
            charTexIdx + FONT_CHAR_TEX_SIZE > (s32)sizeof(msgCtx->font.charTexBuf) ||
            charTexIdx % FONT_CHAR_TEX_SIZE != 0) {
            return -1;
        }
        /* Message_StartOcarinaImpl decodes MEMORY_GAME, then deliberately
         * blanks the first48 stock cache cells. Header icons must therefore
         * draw from exact immutable stock pixels appended to our atlas.
         * Keep the original cache allocation/return code for stock callers. */
        glyph = raw[pos + 2] - 0x9F;
        if (sOotfaV6OcarinaHeader &&
            (sOotfaV8IconGlyph[glyph] == 0xFFFF || sOotfaV8IconGlyph[glyph] >= OOTFA_V6_GLYPH_COUNT)) {
            return -1;
        }
        entry->glyph = glyph; /* Existing field, unused by positioned icons. */
        entry->kind = OOTFA_V6_ICON;
        entry->x = raw[pos + 3];
        entry->y = raw[pos + 4];
        msgCtx->msgBufDecoded[decodedPos] = raw[pos + 2];
        Font_LoadChar(&msgCtx->font, raw[pos + 2] - ' ', charTexIdx);
        msgCtx->msgBufPos += 6;
        return 3;
    }
    if (raw[pos + 1] == OOTFA_V6_DYNAMIC) {
        run = raw[pos + 2];
        if (run >= OOTFA_V6_RUNS || sOotfaV6Runs[run].present || raw[pos + 3] > 240 ||
            raw[pos + 4] + (sOotfaV6Compact ? 12 : 16) > OotfaV6_Height() || raw[pos + 5] == 0 || raw[pos + 3] + raw[pos + 5] > 240 ||
            pos + 6 >= sOotfaV6RawLength || pos + 6 >= OotfaV6_RawCapacity(&msgCtx->font) ||
            (raw[pos + 6] != MESSAGE_NAME && !OotfaV6_IsNumber(raw[pos + 6]))) {
            return -1;
        }
        sOotfaV6Runs[run].present = true;
        sOotfaV6Runs[run].x = raw[pos + 3];
        sOotfaV6Runs[run].y = raw[pos + 4];
        sOotfaV6Runs[run].reserved = raw[pos + 5];
        sOotfaV6Runs[run].actual = 0;
        sOotfaV6Runs[run].opcode = raw[pos + 6];
        sOotfaV6PendingRun = run;
        sOotfaV6PendingKind = raw[pos + 6];
        sOotfaV6PendingRawStart = pos + 6;
        sOotfaV6NameStart = decodedPos;
        msgCtx->msgBufPos += 6;
        return 2;
    }
    return -1;
}

/* The stock NAME branch has already converted the actual saved filename and
 * loaded only its nonspace textures. Keep that cache sequence authoritative.
 */
static s32 OotfaV6_EndRun(MessageContext* msgCtx, s16 endPos, s32 numeric) {
    s32 i;
    s32 width = 0;
    s32 inkRight = 0;
    s32 occupied;
    const u8* bounds;
    u8 scaledBounds[4];
    u8 ch;
    OotfaV6Position* entry;
    OotfaV6Run* run;

    if (!sOotfaV6Active) {
        return true;
    }
    if (sOotfaV6PendingRun < 0 || sOotfaV6PendingRun >= OOTFA_V6_RUNS || sOotfaV6NameStart < 0 ||
        endPos < sOotfaV6NameStart || endPos > OOTFA_V6_DECODED ||
        endPos - sOotfaV6NameStart > (numeric ? sOotfaV6PendingSlots : 8)) {
        return false;
    }
    run = &sOotfaV6Runs[sOotfaV6PendingRun];
    if (!run->present) {
        return false;
    }
    for (i = sOotfaV6NameStart; i < endPos; i++) {
        ch = msgCtx->msgBufDecoded[i];
        if (ch < ' ' || ch > '~' ||
            (numeric ? !OotfaV6_NumberChar(ch) : !sOotfaV6NameAllowed[ch - ' '])) {
            return false;
        }
        entry = &sOotfaV6Positions[i];
        entry->kind = OOTFA_V6_DYNAMIC;
        entry->run = sOotfaV6PendingRun;
        entry->x = width;
        entry->y = run->y;
        bounds = sOotfaV6NameInk[ch - ' '];
        if (bounds[0] > bounds[2] || bounds[1] > bounds[3] || bounds[2] > 16 || bounds[3] > 16) {
            return false;
        }
        OotfaV6_ScaledBounds(bounds, scaledBounds);
        bounds = scaledBounds;
        if (bounds[2] > bounds[0] && width + bounds[2] > inkRight) {
            inkRight = width + bounds[2];
        }
        width += ch == ' ' ? MESSAGE_SPACE_WIDTH : (s32)sFontWidths[ch - ' '] * OotfaV6_StockScale() / 100;
    }
    occupied = width > inkRight ? width : inkRight;
    if (occupied > run->reserved) {
        return false;
    }
    run->actual = occupied;
    sOotfaV6PendingRun = -1;
    return true;
}

static s32 OotfaV6_EndName(MessageContext* msgCtx, s16 endPos) {
    return OotfaV6_EndRun(msgCtx, endPos, false);
}

/* Called once after the original numeric handler, before the common decoded
 * increment. Every retail numeric branch leaves decodedPos on its last cell. */
static s32 OotfaV6_EndNumber(MessageContext* msgCtx, s16 endPos) {
    s32 length = endPos - sOotfaV6NameStart;
    const u8* chars;
    s32 i;
    if (!sOotfaV6Active || sOotfaV6PendingRun < 0 || !OotfaV6_IsNumber(sOotfaV6PendingKind) ||
        sOotfaV6NameStart < 0 || endPos > OOTFA_V6_DECODED || length < 1 ||
        length > sOotfaV6PendingSlots) {
        return false;
    }
    chars = msgCtx->msgBufDecoded + sOotfaV6NameStart;
    for (i = 0; i < length; ++i) {
        if (sOotfaV6PendingSlots == 5 && i == 2) {
            if (chars[i] != ':') return false;
        } else if (sOotfaV6PendingSlots == 6 && (i == 2 || i == 5)) {
            if (chars[i] != '"') return false;
        } else if (chars[i] < '0' || chars[i] > '9') {
            return false;
        }
    }
    if ((sOotfaV6PendingSlots >= 5 && length != sOotfaV6PendingSlots) ||
        !OotfaV6_EndRun(msgCtx, endPos, true)) {
        return false;
    }
    return true;
}

/* Transform original coordinates once. Multiple right-hand reserves can each
 * shrink; their adjustments also affect earlier logical glyphs correctly.
 */
static s16 OotfaV6_Shift(s16 x, u8 y, s16 ownRun) {
    s32 i;
    s16 shifted = x;

    for (i = 0; i < OOTFA_V6_RUNS; i++) {
        if (sOotfaV6Runs[i].present && sOotfaV6Runs[i].y == y &&
            (sOotfaV6Runs[i].x > x || i == ownRun)) {
            shifted += sOotfaV6Runs[i].reserved - sOotfaV6Runs[i].actual;
        }
    }
    return shifted;
}

/* The stock quicktext scanner only skips SHIFT operands. Descriptor operands
 * are gone by this point, but stock SFX/speed/color operands remain atomic.
 * A v3 scan must not mistake their 02/04/09/... values for control opcodes.
 */
static u16 OotfaV6_QuicktextEnd(MessageContext* msgCtx, u16 start) {
    u16 pos = start;
    u16 end = msgCtx->decodedTextLen;
    u8 ch;
    u8 extra;

    if (end >= OOTFA_V6_DECODED) {
        end = OOTFA_V6_DECODED - 1;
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
static s32 OotfaV6_DrawBounds(MessageContext* msgCtx, s16 x, u8 y, const u8* bounds) {
    s32 shadow = msgCtx->textBoxType == TEXTBOX_TYPE_NONE_NO_SHADOW ? 0 : R_TEXT_DROP_SHADOW_OFFSET;

    return bounds[0] <= bounds[2] && bounds[1] <= bounds[3] && bounds[2] <= 16 && bounds[3] <= 16 &&
           shadow >= 0 && shadow <= OOTFA_V6_SHADOW_ALLOWANCE && x >= 0 &&
           x + bounds[2] <= 240 && y + bounds[3] <= OotfaV6_Height() &&
           x + bounds[2] + shadow <= 240 + OOTFA_V6_SHADOW_ALLOWANCE &&
           y + bounds[3] + shadow <= OotfaV6_Height() + OOTFA_V6_SHADOW_ALLOWANCE;
}

/* Returns 0 for a stock/control byte, 1 for an atlas/space byte, and 2 for a
 * dynamic nonspace byte which consumed exactly one stock cached texture.
 */
static s32 OotfaV6_DrawPosition(PlayState* play, s16 pos, u16 charTexIdx, Gfx** gfxP) {
    MessageContext* msgCtx = &play->msgCtx;
    OotfaV6Position* entry;
    OotfaV6Run* run;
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

    if (!sOotfaV6Active || pos < 0 || pos >= OOTFA_V6_DECODED ||
        sOotfaV6Positions[pos].kind == 0) {
        return 0;
    }
    entry = &sOotfaV6Positions[pos];
    if (entry->kind == OOTFA_V6_GLYPH) {
        if (entry->glyph >= OOTFA_V6_GLYPH_COUNT) {
            sOotfaV6DecodeError = true;
            return 1;
        }
        /* Keep physical Y for pixel bounds/drawing; use recovered logical Y
         * for NAME/number reserve shrinking across all clusters on this row. */
        if ((s16)entry->y + (s16)sOotfaV7GlyphRowShift[entry->glyph] < 0 ||
            (s16)entry->y + (s16)sOotfaV7GlyphRowShift[entry->glyph] > 80) {
            sOotfaV6DecodeError = true;
            return 1;
        }
        x = OotfaV6_Shift(entry->x, (s16)entry->y + (s16)sOotfaV7GlyphRowShift[entry->glyph], -1);
        texture = (u8*)sOotfaV6Atlas + entry->glyph * FONT_CHAR_TEX_SIZE;
        bounds = sOotfaV6GlyphInk[entry->glyph];
    } else if (entry->kind == OOTFA_V6_ICON) {
        if (charTexIdx + FONT_CHAR_TEX_SIZE > (s32)sizeof(msgCtx->font.charTexBuf) ||
            charTexIdx % FONT_CHAR_TEX_SIZE != 0) {
            sOotfaV6DecodeError = true;
            return 2;
        }
        /* Icon pixels have a small baseline offset. NAME shrinking is grouped
         * by the logical row, while draw Y remains the exact encoded origin. */
        x = OotfaV6_Shift(entry->x, entry->y - sOotfaV6IconOffset, -1);
        bounds = iconBounds;
        if (sOotfaV6OcarinaHeader) {
            if (entry->glyph >= 12 || sOotfaV8IconGlyph[entry->glyph] == 0xFFFF ||
                sOotfaV8IconGlyph[entry->glyph] >= OOTFA_V6_GLYPH_COUNT) {
                sOotfaV6DecodeError = true;
                return 2;
            }
            texture = (u8*)sOotfaV6Atlas + sOotfaV8IconGlyph[entry->glyph] * FONT_CHAR_TEX_SIZE;
        } else {
            texture = &msgCtx->font.charTexBuf[charTexIdx];
        }
        result = 2;
    } else if (entry->kind == OOTFA_V6_DYNAMIC) {
        if (msgCtx->msgBufDecoded[pos] == MESSAGE_CHAR_SPACE) {
            return 1;
        }
        if (entry->run >= OOTFA_V6_RUNS || !sOotfaV6Runs[entry->run].present ||
            charTexIdx + FONT_CHAR_TEX_SIZE > (s32)sizeof(msgCtx->font.charTexBuf) ||
            charTexIdx % FONT_CHAR_TEX_SIZE != 0) {
            sOotfaV6DecodeError = true;
            return 2; /* Preserve the stock cache sequence even when not drawn. */
        }
        run = &sOotfaV6Runs[entry->run];
        x = OotfaV6_Shift(run->x, run->y, entry->run) + entry->x;
        texture = &msgCtx->font.charTexBuf[charTexIdx];
        result = 2;
        if (msgCtx->msgBufDecoded[pos] < ' ' || msgCtx->msgBufDecoded[pos] > '~' ||
            !(sOotfaV6NameAllowed[msgCtx->msgBufDecoded[pos] - ' '] ||
              (OotfaV6_IsNumber(run->opcode) && OotfaV6_NumberChar(msgCtx->msgBufDecoded[pos])))) {
            sOotfaV6DecodeError = true;
            return result;
        }
        bounds = sOotfaV6NameInk[msgCtx->msgBufDecoded[pos] - ' '];
    } else {
        sOotfaV6DecodeError = true;
        return 1;
    }
    if (sOotfaV6Compact && entry->kind != OOTFA_V6_GLYPH) {
        if (bounds[0] > bounds[2] || bounds[1] > bounds[3] || bounds[2] > 16 || bounds[3] > 16) {
            sOotfaV6DecodeError = true;
            return result;
        }
        OotfaV6_ScaledBounds(bounds, scaledBounds);
        bounds = scaledBounds;
        drawScale = OotfaV6_StockScale();
    }
    if (!OotfaV6_DrawBounds(msgCtx, x, entry->y, bounds)) {
        sOotfaV6DecodeError = true;
        return result;
    }
    savedX = msgCtx->textPosX;
    savedY = msgCtx->textPosY;
    savedScale = R_TEXT_CHAR_SCALE;
    msgCtx->textPosX = 40 + x;
    msgCtx->textPosY = R_TEXTBOX_Y + OotfaV6_TopInset() + entry->y;
    R_TEXT_CHAR_SCALE = drawScale;
    Message_DrawTextChar(play, texture, gfxP);
    R_TEXT_CHAR_SCALE = savedScale;
    msgCtx->textPosX = savedX;
    msgCtx->textPosY = savedY;
    return result;
}

/* Four measured compact rows can use the whole64px textbox. The original
 * end-square/triangle Y can intersect their last colored pixels. Move ONLY
 * end markers below that bounded text rectangle; choice cursors and the
 * ocarina staff retain their original positions. No state/buffer growth. */
static s16 OotfaV8_EndIconY(s16 stockY) {
    s32 y;
    if (!sOotfaV6Active || !sOotfaV6Compact || sOotfaV6OcarinaHeader || sOotfaV6ChoiceCount != 0) {
        return stockY;
    }
    y = (s32)R_TEXTBOX_Y + OotfaV6_TopInset() + OotfaV6_Height() + 2;
    /* Cutscene scissoring may end at224. Only move when the entire16px
     * marker remains above that edge. Nonstandard bottom/no-background
     * textboxes retain stock behavior rather than hiding their marker. */
    if (y > 208) return stockY;
    if (y < 0) y = 0;
    if (y < stockY) return stockY;
    return (s16)y;
}

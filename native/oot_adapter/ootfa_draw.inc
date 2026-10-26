/* Original OoT adapter: stock decoding/state machine remains authoritative.
 * Only explicitly compiled ID+source-page pairs receive a Persian overlay.
 */
static void Ootfa_SelectPage(PlayState* play) {
    MessageContext* msgCtx = &play->msgCtx;
    s32 i;

    sOotfaCurrentPage = NULL;
    if (gSaveContext.language != LANGUAGE_ENG || sTextIsCredits) {
        return;
    }
    for (i = 0; i < ARRAY_COUNT(sOotfaPages); i++) {
        if (sOotfaPages[i].textId == msgCtx->textId &&
            sOotfaPages[i].sourceStart == msgCtx->msgBufPos) {
            sOotfaCurrentPage = &sOotfaPages[i];
            return;
        }
    }
}

typedef struct {
    PlayState* play;
    Gfx** gfxP;
    s16 baseY;
} OotfaGameDrawContext;

static void Ootfa_DrawGameGlyph(void* user, const uint8_t* texture, int16_t x,
                               int16_t y, uint16_t glyphIndex) {
    OotfaGameDrawContext* context = user;
    MessageContext* msgCtx = &context->play->msgCtx;

    msgCtx->textPosX = 40 + x;
    msgCtx->textPosY = context->baseY + y;
    Message_DrawTextChar(context->play, (void*)texture, context->gfxP);
}

void Message_DrawText(PlayState* play, Gfx** gfxP) {
    MessageContext* msgCtx = &play->msgCtx;
    const OotfaGamePage* page = sOotfaCurrentPage;
    OotfaGameDrawContext context;
    s16 savedX;
    s16 savedY;
    s16 savedScale;
    s32 savedSize;
    s32 savedTexScale;
    s16 savedR;
    s16 savedG;
    s16 savedB;
    u32 visible;

    if (page == NULL || gSaveContext.language != LANGUAGE_ENG || sTextIsCredits ||
        page->textId != msgCtx->textId) {
        Ootfa_Message_DrawTextStock(play, gfxP);
        return;
    }

    /* Run every stock control opcode, including end/event/fade/next-page.
     * Suppress only its character textures, never its state transitions.
     */
    sOotfaSuppressStock = true;
    Ootfa_Message_DrawTextStock(play, gfxP);
    sOotfaSuppressStock = false;

    visible = page->layout.cluster_count;
    if (msgCtx->msgMode == MSGMODE_TEXT_DISPLAYING && msgCtx->decodedTextLen > 0 &&
        msgCtx->textDrawPos < msgCtx->decodedTextLen) {
        visible = ((u32)msgCtx->textDrawPos * page->layout.cluster_count) / msgCtx->decodedTextLen;
    }
    /* The proof maps reveal progress to the source page's timing. Glyphs
     * still appear in Persian logical order at their precomputed RTL x/y.
     * A full translation must replace this proportional timing with typed
     * translated streams and preserve inline styling/dynamic inserts.
     */
    savedX = msgCtx->textPosX;
    savedY = msgCtx->textPosY;
    savedScale = R_TEXT_CHAR_SCALE;
    savedSize = sCharTexSize;
    savedTexScale = sCharTexScale;
    savedR = msgCtx->textColorR;
    savedG = msgCtx->textColorG;
    savedB = msgCtx->textColorB;
    R_TEXT_CHAR_SCALE = 100;
    if (msgCtx->textBoxType == TEXTBOX_TYPE_NONE_NO_SHADOW) {
        msgCtx->textColorR = msgCtx->textColorG = msgCtx->textColorB = 0;
    } else {
        msgCtx->textColorR = msgCtx->textColorG = msgCtx->textColorB = 255;
    }
    context.play = play;
    context.gfxP = gfxP;
    context.baseY = R_TEXTBOX_Y + 8;
    if (msgCtx->textBoxType != TEXTBOX_TYPE_NONE_BOTTOM) {
        if (page->lineCount == 1) {
            context.baseY = R_TEXTBOX_Y + 26;
        } else if (page->lineCount == 2) {
            context.baseY = R_TEXTBOX_Y + 20;
        } else if (page->lineCount == 3) {
            context.baseY = R_TEXTBOX_Y + 12;
        }
    }
    ootfa_draw(&page->layout, (const uint8_t*)sOotfaAtlas, sizeof(sOotfaAtlas),
               (uint16_t)visible, Ootfa_DrawGameGlyph, &context);
    R_TEXT_CHAR_SCALE = savedScale;
    sCharTexSize = savedSize;
    sCharTexScale = savedTexScale;
    msgCtx->textPosX = savedX;
    msgCtx->textPosY = savedY;
    msgCtx->textColorR = savedR;
    msgCtx->textColorG = savedG;
    msgCtx->textColorB = savedB;
}

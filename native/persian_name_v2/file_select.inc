/* Name-only adapter: ordinary save structs/checksums and legacy fonts retained. */
#include "core.inc"
#include "file_atlas.inc"

static int OotfaName_Extent(const OotfaNameRun* run) {
    int i, right, extent;
    extent = run->width + 4;
    for (i = 0; i < run->count; i++) {
        right = run->glyphs[i].x + 2 - sOotfaNameOrigin[run->glyphs[i].code] +
                sOotfaNameInk[run->glyphs[i].code][2];
        if (right > extent) extent = right;
    }
    return extent;
}

/* Existing quads supply transform/animation coordinates; allocate independent
 * glyph quads so copy/erase/open animations keep their original geometry. */
static void OotfaName_DrawFileName(FileSelectState* this, const u8 raw[8], Vtx* base, int maxWidth, int height) {
    OotfaNameRun run;
    Vtx* vertices;
    int i, j, x, y, extent, scale, left, size;
    if (OotfaName_Shape(raw, sOotfaNameAdvance, &run) != 1 || run.count == 0) return;
    extent = OotfaName_Extent(&run);
    scale = extent > maxWidth ? maxWidth * 100 / extent : 100;
    left = base[0].v.ob[0] + maxWidth - extent * scale / 100;
    y = base[0].v.ob[1] + 3;
    size = height * scale / 100;
    vertices = GRAPH_ALLOC(this->state.gfxCtx, run.count * 4 * sizeof(Vtx));
    for (i = 0; i < run.count; i++) {
        for (j = 0; j < 4; j++) vertices[i * 4 + j] = base[j];
        x = left + (run.glyphs[i].x + 2 - sOotfaNameOrigin[run.glyphs[i].code]) * scale / 100;
        vertices[i * 4].v.ob[0] = vertices[i * 4 + 2].v.ob[0] = x;
        vertices[i * 4 + 1].v.ob[0] = vertices[i * 4 + 3].v.ob[0] = x + size;
        vertices[i * 4].v.ob[1] = vertices[i * 4 + 1].v.ob[1] = y;
        vertices[i * 4 + 2].v.ob[1] = vertices[i * 4 + 3].v.ob[1] = y - size;
        vertices[i * 4].v.tc[0] = vertices[i * 4].v.tc[1] = vertices[i * 4 + 1].v.tc[1] =
            vertices[i * 4 + 2].v.tc[0] = 0;
        vertices[i * 4 + 1].v.tc[0] = vertices[i * 4 + 2].v.tc[1] =
            vertices[i * 4 + 3].v.tc[0] = vertices[i * 4 + 3].v.tc[1] = 512;
    }
    OPEN_DISPS(this->state.gfxCtx, "ootfa-name-v1", 0);
    gSPVertex(POLY_OPA_DISP++, vertices, run.count * 4, 0);
    for (i = 0; i < run.count; i++) {
        FileSelect_DrawCharacter(this->state.gfxCtx, (void*)OotfaName_Texture(run.glyphs[i].code), i * 4);
    }
    CLOSE_DISPS(this->state.gfxCtx, "ootfa-name-v1", 0);
}

#ifdef OOTFA_NAME_ENTRY_ADAPTER
static u8 sOotfaNameKeyboardPage;
/* Persian rows read from right to left. R selects the ASCII mixed-name page. */
static const u8 sOotfaNamePersianKeys[65] = {
    14,13,12,11,10,9,8,7,6,5,4,3,2,
    27,26,25,24,23,22,21,20,19,18,17,16,15,
    0,35,1,102,101,100,34,33,32,31,30,29,28,
    0,99,98,45,44,43,42,41,40,39,38,37,36,
    0,0,0,0,0,0,0,0,0,0,0,0,0
};
static u8 OotfaName_Key(int index) {
    if (index < 0 || index >= 65) return 0;
    if (!sOotfaNameKeyboardPage) return sOotfaNamePersianKeys[index];
    if (index < 52) return (u8)(46 + index);
    if (index < 62) return (u8)(36 + index - 52);
    return index == 62 ? 99 : index == 63 ? 98 : 1;
}
static void OotfaName_DrawKeyboard(FileSelectState* this) {
    int i, id;
    OPEN_DISPS(this->state.gfxCtx, "ootfa-name-keyboard-v1", 0);
    Gfx_SetupDL_42Opa(this->state.gfxCtx);
    gDPSetCycleType(POLY_OPA_DISP++, G_CYC_1CYCLE);
    gDPSetCombineLERP(POLY_OPA_DISP++, 0,0,0,PRIMITIVE,TEXEL0,0,PRIMITIVE,0,
                      0,0,0,PRIMITIVE,TEXEL0,0,PRIMITIVE,0);
    for (i = 0; i < 65; i++) {
        id = OotfaName_Key(i);
        if (id == 0) continue;
        gDPSetPrimColor(POLY_OPA_DISP++,0,0,255,255,this->charIndex == i && this->kbdY != 5 ? 0 : 255,255);
        gSPVertex(POLY_OPA_DISP++, &this->keyboardVtx[i * 4],4,0);
        if (id == OOTFA_NAME_ZWNJ) {
            FileSelect_DrawCharacter(this->state.gfxCtx,(void*)sOotfaNameZwnjKey,0);
        } else if (id == OOTFA_NAME_SPACE) {
            FileSelect_DrawCharacter(this->state.gfxCtx,(void*)sOotfaNameSpaceKey,0);
        } else {
            FileSelect_DrawCharacter(this->state.gfxCtx,(void*)OotfaName_Texture(id * 4),0);
        }
    }
    CLOSE_DISPS(this->state.gfxCtx, "ootfa-name-keyboard-v1", 0);
}
static void OotfaName_Navigate(FileSelectState* this) {
    int x, y;
    x = this->kbdX; y = this->kbdY;
    if (y == 5) {
        if (this->stickAdjX < -30 || this->stickAdjX > 30) x = x == 3 ? 4 : 3;
        if (this->stickAdjY > 30) { y = 4; x = x == 3 ? 9 : 11; }
        else if (this->stickAdjY < -30) { y = 0; x = x == 3 ? 9 : 11; }
    } else {
        if (this->stickAdjX < -30) x = (x + 12) % 13;
        else if (this->stickAdjX > 30) x = (x + 1) % 13;
        if (this->stickAdjY > 30) y--;
        else if (this->stickAdjY < -30) y++;
        if (y < 0 || y > 4) { y = 5; x = x < 10 ? 3 : 4; }
    }
    if (x != this->kbdX || y != this->kbdY) SFX_PLAY_CENTERED(NA_SE_SY_FSEL_CURSOR);
    this->kbdX = x; this->kbdY = y;
    this->kbdButton = y == 5 ? x : FS_KBD_BTN_NONE;
    if (y != 5) this->charIndex = y * 13 + x;
    this->charPage = FS_CHAR_PAGE_ENG;
}
static void OotfaName_EntryCursor(FileSelectState* this) {
    OotfaNameRun run;
    u8 ids[8], length;
    int cursor, extent, scale, left, x;
    if (OotfaName_Shape(this->fileNames[this->buttonIndex], sOotfaNameAdvance, &run) != 1) return;
    OotfaName_Decode(this->fileNames[this->buttonIndex], ids, &length);
    cursor = this->newFileNameCharCount;
    if (cursor < 0) cursor = 0;
    if (cursor > length) cursor = length;
    extent = OotfaName_Extent(&run);
    scale = extent > 80 ? 8000 / extent : 100;
    left = this->nameEntryVtx[4].v.ob[0] + 80 - extent * scale / 100;
    x = 2 + OotfaName_CursorX(this->fileNames[this->buttonIndex], sOotfaNameAdvance, cursor);
    x = left + x * scale / 100;
    this->nameEntryVtx[36].v.ob[0] = this->nameEntryVtx[38].v.ob[0] = x - 6;
    this->nameEntryVtx[37].v.ob[0] = this->nameEntryVtx[39].v.ob[0] = x + 6;
}
static void OotfaName_HandleEntry(FileSelectState* this) {
    Input* input = &this->state.input[0];
    u8* raw = this->fileNames[this->buttonIndex];
    u8 ids[8], length, cursor, id;
    u16 dayTime;
    int result;
    if (OotfaName_Decode(raw, ids, &length) != 1) return;
    cursor = this->newFileNameCharCount;
    if (cursor > length) cursor = length;
    if (CHECK_BTN_ALL(input->press.button, BTN_START)) {
        this->kbdY = 5; this->kbdX = this->kbdButton = FS_KBD_BTN_END;
        SFX_PLAY_CENTERED(NA_SE_SY_FSEL_DECIDE_L);
    } else if (CHECK_BTN_ALL(input->press.button, BTN_R)) {
        sOotfaNameKeyboardPage ^= 1;
        this->kbdY = 0;
        this->kbdX = this->charIndex = sOotfaNameKeyboardPage ? 0 : 12;
        this->kbdButton = FS_KBD_BTN_NONE;
        SFX_PLAY_CENTERED(NA_SE_SY_WIN_OPEN);
    } else if (CHECK_BTN_ALL(input->press.button, BTN_CLEFT)) {
        if (cursor < length) cursor++;
    } else if (CHECK_BTN_ALL(input->press.button, BTN_CRIGHT)) {
        if (cursor > 0) cursor--;
    } else if (CHECK_BTN_ALL(input->press.button, BTN_B) ||
               (CHECK_BTN_ALL(input->press.button, BTN_A) && this->kbdY == 5 && this->kbdX == FS_KBD_BTN_BACKSPACE)) {
        if (length == 0 && CHECK_BTN_ALL(input->press.button, BTN_B)) this->configMode = CM_NAME_ENTRY_TO_MAIN;
        else if (OotfaName_Backspace(raw, &cursor) == 1) SFX_PLAY_CENTERED(NA_SE_SY_FSEL_DECIDE_S);
    } else if (CHECK_BTN_ALL(input->press.button, BTN_A)) {
        if (this->kbdY == 5 && this->kbdX == FS_KBD_BTN_END) {
            if (OotfaName_ValidForSave(raw)) {
                SFX_PLAY_CENTERED(NA_SE_SY_FSEL_DECIDE_L);
                gSaveContext.fileNum = this->buttonIndex;
                dayTime = gSaveContext.save.dayTime;
                Sram_InitSave(this, &this->sramCtx);
                gSaveContext.save.dayTime = dayTime;
                this->configMode = CM_NAME_ENTRY_TO_MAIN;
                this->nameBoxAlpha[this->buttonIndex] = this->nameAlpha[this->buttonIndex] = 200;
                this->connectorAlpha[this->buttonIndex] = 255;
                Rumble_Request(300.0f,180,20,100);
            } else SFX_PLAY_CENTERED(NA_SE_SY_FSEL_ERROR);
        } else if (this->kbdY != 5) {
            id = OotfaName_Key(this->charIndex);
            result = id ? OotfaName_Insert(raw, &cursor, id) : 0;
            SFX_PLAY_CENTERED(result == 1 ? NA_SE_SY_FSEL_DECIDE_S : NA_SE_SY_FSEL_ERROR);
        }
    }
    this->newFileNameCharCount = cursor;
}
#endif

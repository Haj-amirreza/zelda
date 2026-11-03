#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <stdint.h>
typedef unsigned char u8;
typedef unsigned short u16;
typedef short s16;
typedef int s32;
typedef struct { int unused; } Gfx;
#define true 1
#define false 0
#define MESSAGE_NAME 15
#define MESSAGE_END 2
#define MESSAGE_CHAR_SPACE 32
#define MESSAGE_WIDE_END 0x8170
#define MESSAGE_WIDE_CHAR_SPACE 0x8140
#define MSGMODE_TEXT_DISPLAYING 6
#define TEXTBOX_TYPE_NONE_NO_SHADOW 5
#define OOTFA_V6_RUNS 8
#define FONT_CHAR_TEX_SIZE 128
static int R_TEXT_CHAR_SCALE = 75;
static int R_TEXT_DROP_SHADOW_OFFSET = 1;
static int R_TEXTBOX_Y = 40;
typedef struct {
    struct { u8 charTexBuf[120*128]; } font;
    u8 msgBufDecoded[200];
    u16 msgBufDecodedWide[100];
    s16 decodedTextLen, textDrawPos, msgMode, textPosX, textPosY;
    u8 textBoxType;
} MessageContext;
typedef struct { MessageContext msgCtx; } PlayState;
static struct { struct { struct { struct { u8 playerName[8]; } playerData; } info; } save; } gSaveContext;
typedef struct { u8 present,x,y,reserved,actual,opcode; } OotfaV6Run;
static OotfaV6Run sOotfaV6Runs[8];
static s16 sOotfaV6PendingRun, sOotfaV6NameStart;
static u8 sOotfaV6PendingKind, sOotfaV6PendingSlots;
static s32 sOotfaV6Active, sOotfaV6Compact, sOotfaV6DecodeError;
static int drawCount, minimumX, maximumX;
static unsigned char sFontRom[17792+24064];
#define _nes_font_staticSegmentRomStart sFontRom
static int dmaCount, expectedCache;
static uintptr_t dmaOffsets[8];
static void MockDma(void* dest,uintptr_t src,int size) {
    assert(size==128 && src>=(uintptr_t)sFontRom+17792 && src+128<=(uintptr_t)sFontRom+sizeof(sFontRom));
    assert((src-(uintptr_t)sFontRom-17792)%128==0);
    dmaOffsets[dmaCount%8]=src-(uintptr_t)sFontRom;
    dmaCount++;
    memcpy(dest,(void*)src,128);
    assert(memcmp(dest,(void*)src,128)==0);
}
#define DMA_REQUEST_SYNC(dest,src,size,file,line) MockDma(dest,src,size)
static s16 OotfaV6_Shift(s16 x,u8 y,s16 run) {
    (void)y;
    return x+sOotfaV6Runs[run].reserved-sOotfaV6Runs[run].actual;
}
static s32 OotfaV6_DrawBounds(MessageContext* ctx,s16 x,u8 y,const u8* b) {
    (void)ctx;
    return x>=0 && x+b[2]<=240 && y+b[3]<=(sOotfaV6Compact?60:64);
}
static s16 OotfaV6_TopInset(void) { return sOotfaV6Compact?4:8; }
static void Message_DrawTextChar(PlayState* play,void* texture,Gfx** p) {
    (void)p;
    assert(texture==&play->msgCtx.font.charTexBuf[expectedCache]);
    expectedCache+=128;
    drawCount++;
    if (play->msgCtx.textPosX<minimumX) minimumX=play->msgCtx.textPosX;
    if (play->msgCtx.textPosX>maximumX) maximumX=play->msgCtx.textPosX;
    assert(R_TEXT_CHAR_SCALE==75 || R_TEXT_CHAR_SCALE==100 || R_TEXT_CHAR_SCALE==88);
}
#include "message.inc"

int main(int argc,char** argv) {
    PlayState play;
    Gfx* gfx=0;
    u8 ids[8]={33,33,33,33,33,33,33,33};
    u8 legacy[8]={0x81,0x87,0x61,0xDF,0xDF,0xDF,0xDF,0xDF};
    int i,count,extent,cache,id;
    FILE* oracle;
    assert(argc==2);
    oracle=fopen(argv[1],"rb");assert(oracle!=0);
    memset(sFontRom,0xA5,17792);
    assert(fread(sFontRom+17792,1,24064,oracle)==24064 && fgetc(oracle)==EOF);fclose(oracle);
    memset(&play,0,sizeof(play));
    memcpy(gSaveContext.save.info.playerData.playerName,legacy,8);
    cache=0;
    assert(OotfaName_DecodeMessage(&play,0,0,&cache)==0 && cache==0 && dmaCount==0);
    assert(memcmp(gSaveContext.save.info.playerData.playerName,legacy,8)==0);
    assert(OotfaName_Encode(ids,8,gSaveContext.save.info.playerData.playerName)==1);
    sOotfaV6Active=1; sOotfaV6Compact=1; sOotfaV6PendingRun=0; sOotfaV6NameStart=10;
    sOotfaV6Runs[0].present=1; sOotfaV6Runs[0].x=40; sOotfaV6Runs[0].y=45;
    sOotfaV6Runs[0].reserved=120; sOotfaV6Runs[0].opcode=MESSAGE_NAME;
    OotfaName_BeginMessageDecode();
    assert(OotfaName_DecodeMessage(&play,10,0,&cache)==8 && cache==8*128 && dmaCount==8);
    assert(sOotfaV6PendingRun==-1 && sOotfaV6PendingKind==0 && sOotfaV6Runs[0].actual<=84);
    OotfaName_BeginMessageDraw();
    minimumX=1000; maximumX=0;
    for (i=10;i<18;i++) {
        assert(play.msgCtx.msgBufDecoded[i]==MESSAGE_CHAR_SPACE);
        assert(sOotfaNameMessagePositions[i].scale==75);
        assert(dmaOffsets[i-10]==17792+sOotfaNameGlyphMap[sOotfaNameMessagePositions[i].code]*128U);
        assert(memcmp(&play.msgCtx.font.charTexBuf[(i-10)*128],
                      sFontRom+dmaOffsets[i-10],128)==0);
        assert(OotfaName_DrawMessage(&play,i,(i-10)*128,&gfx)==2);
    }
    assert(drawCount==8 && !sOotfaV6DecodeError && minimumX<maximumX);
    assert(sOotfaNameMessagePositions[10].cellX>sOotfaNameMessagePositions[17].cellX);
    assert(OotfaName_DrawMessage(&play,18,8*128,&gfx)==0);
    OotfaName_BeginMessageDecode();
    assert(OotfaName_DrawMessage(&play,10,0,&gfx)==0);
    sOotfaV6Active=0; R_TEXT_CHAR_SCALE=88;
    play.msgCtx.textPosX=60; play.msgCtx.textPosY=100;
    cache=0;expectedCache=0;
    count=OotfaName_DecodeMessage(&play,4,1,&cache);
    assert(count==8 && play.msgCtx.msgBufDecodedWide[4]==MESSAGE_WIDE_CHAR_SPACE);
    extent=sOotfaNameMessagePositions[4].extent;
    OotfaName_BeginMessageDraw();
    for (i=4;i<12;i++) assert(OotfaName_DrawMessage(&play,i,(i-4)*128,&gfx)==2);
    assert(play.msgCtx.textPosX==60+extent && play.msgCtx.textPosY==100 && R_TEXT_CHAR_SCALE==88);
    assert(OotfaName_DecodeMessage(&play,92,1,&cache)==-1);
    assert(OotfaName_DecodeMessage(&play,192,0,&cache)==-1);
    cache=113*128;i=dmaCount;
    assert(OotfaName_DecodeMessage(&play,4,0,&cache)==-1 && cache==113*128 && dmaCount==i);
    cache=112*128;
    assert(OotfaName_DecodeMessage(&play,4,0,&cache)==8 && cache==120*128);
    cache=1;i=dmaCount;
    assert(OotfaName_DecodeMessage(&play,4,0,&cache)==-1 && cache==1 && dmaCount==i);
    memset(gSaveContext.save.info.playerData.playerName,0xFF,8);
    gSaveContext.save.info.playerData.playerName[0]=0xF0;
    OotfaName_BeginMessageDecode();
    cache=0;
    assert(OotfaName_DecodeMessage(&play,0,0,&cache)==1 && cache==128);
    assert(sOotfaNameMessagePositions[0].extent==0 && sOotfaNameMessagePositions[0].code==0);
    OotfaName_BeginMessageDraw();
    assert(OotfaName_DrawMessage(&play,0,0,&gfx)==2); /* blank still consumes1cachecell */
    for (id=1;id<103;id++) {
        for (i=0;i<8;i++) ids[i]=id;
        assert(OotfaName_Encode(ids,8,gSaveContext.save.info.playerData.playerName)==1);
        cache=0;
        assert(OotfaName_DecodeMessage(&play,0,0,&cache)>=1);
        for (i=0;i<cache/128;i++) {
            assert(memcmp(&play.msgCtx.font.charTexBuf[i*128],sFontRom+17792+
                   sOotfaNameGlyphMap[sOotfaNameMessagePositions[i].code]*128,128)==0);
        }
    }
    OotfaName_AbortMessageDecode(&play.msgCtx,150,1);
    assert(play.msgCtx.msgBufDecodedWide[99]==MESSAGE_WIDE_END);
    assert(play.msgCtx.decodedTextLen==99 && sOotfaV6DecodeError);
    puts("packed NAME v2: per-glyph ROM DMA oracle,8cache limit,75% bounds,logical reveal,inline JP/ENG,blank cache passed");
    return 0;
}

/* Paired SAT color. Sprite geometry and 4bpp pen zero stay with the VDP.
 * Extra Y bits carry a palette selector on this custom board only. */
#include "sprite_data.h"
#define SPR_Y(value,slot) (0x8000u|(((unsigned)(slot)&7u)<<9)|((unsigned)(value)&511u))
static int original_inks;
static u16 actor_sector[8];
static void sprite_mode(int source){
    original_inks=source;
    VCE(7)=source?0xb1:0xb2;
}
static void sprite_shade(int tile,const u32 *packed,int tiles){
    copy32((volatile u32 *)(0x22a100u+(unsigned)tile*16u),packed,(unsigned)tiles*4);
}
/* Map 0..31 onto 0..63 by replicating bit four. The high five bits
 * remain exactly reversible. The sixth bit is available for tonal steps.
 * No post-scaling filter or time-dependent palette cycling is needed. */
static void sprite_palette(int slot,const u16 *words){
    u16 high[16],low[16];
    for(int i=0;i<16;i++){
        unsigned c=words[i],r=c&31,g=(c>>5)&31,b=(c>>10)&31;
        unsigned lr=((r&3)<<1)|(r>>4);
        unsigned lg=((g&3)<<1)|(g>>4);
        unsigned lb=((b&3)<<1)|(b>>4);
        low[i]=(lg<<6)|(lr<<3)|lb;
        high[i]=slot<4?((b>>2)<<9)|((g>>2)<<5)|((r>>2)<<1):
                       ((g>>2)<<6)|((r>>2)<<3)|(b>>2);
    }
    if(slot<4){
        VC=0x8f02;VC=0xc000|(slot<<5);VC=0;
        for(int i=0;i<16;i++)VD=high[i];
    }else palette(384+slot*16,high,16);
    palette(256+slot*16,low,16);
    actor_sector[slot]=0;
}
/* Keep a lighting key per row. Zero means the row is uninitialized or
 * was replaced by another scene. Avoid converting invisible actor banks
 * on the 68000 when the frame crosses a lighting boundary. */
static void sprite_field_palette(unsigned slot){
    unsigned id=(night_time()<<8)|(group<<3)|variant;
    if(actor_sector[slot]==id+1)return;
    const u16 *rows=(const u16 *)(SPRITE_BANK+(id<<8));
    sprite_palette(slot,rows+slot*16);
    actor_sector[slot]=id+1;
}

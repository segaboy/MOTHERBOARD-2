/* Mechanical HP reels on Genesis Plane A for up to four party members.
 * Font slots 10..12 draw Ness; 13..15 Paula; 16..18 Jeff; 19..21 Poo.
 * init_video() restores these control-code patterns on return to the field. */
#pragma once
enum { METER_UNIT=10, METER_STEPS=5 };
static int meter_position[4],meter_goal[4],meter_dirty[4];
static u8 meter_pattern[4][3];

static void meter_target_at(int slot,int value){
    if(value<0)value=0;
    if(value>999)value=999;
    meter_goal[slot]=value*METER_STEPS;
    meter_dirty[slot]=1;
}
static void meter_start_at(int slot,int value){
    meter_target_at(slot,value);
    meter_position[slot]=meter_goal[slot];
    for(int i=0;i<3;i++)meter_pattern[slot][i]=0xff;
}
/* Keep the last HP alive until the wheel has actually stopped at zero. */
static int meter_value_at(int slot){
    return (u16)(meter_position[slot]+METER_STEPS-1)/METER_STEPS;
}
static void meter_tiles_at(int slot){
    if(!meter_dirty[slot])return;
    meter_dirty[slot]=0;
    static const u8 phase[METER_STEPS]={0,2,3,5,6};
    unsigned whole=(u16)meter_position[slot]/METER_STEPS;
    unsigned offset=phase[meter_position[slot]-whole*METER_STEPS];
    /* Invert the 5x7 font for a dark digit on ivory. An amber reel signals
     * pending lethal damage. Each tile's rightmost column is a separator. */
    u32 amber=meter_goal[slot]==0?0x44444440u:0;
    int base=METER_UNIT+slot*3;
    for(int i=0;i<3;i++){
        unsigned next=(u16)whole/10u;
        unsigned digit=whole-next*10;
        whole=next;
        unsigned shift=offset;
        if(digit!=9)offset=0;
        unsigned key=digit|(shift<<4)|(amber?128:0);
        if(meter_pattern[slot][i]==key)continue;
        meter_pattern[slot][i]=key;
        vram((base+i)*32);
        const u32 *a=font+('0'+digit)*8;
        const u32 *b=digit==9?font+'0'*8:a+8;
        for(unsigned j=shift;j<shift+8;j++){
            u32 glyph=j<8?a[j]:b[j-8];
            u32 line=((glyph^0x33333333u)&0xfffffff0u)|((glyph<<2)&amber)|1u;
            VD=line>>16;VD=line;
        }
    }
}
static void meter_draw_at(int slot,int col,int row){
    meter_tiles_at(slot);
    int base=METER_UNIT+slot*3;
    cell(col,row);
    VD=UI|(base+2);VD=UI|(base+1);VD=UI|base;
}
static void meter_tick_at(int slot,int draw){
    if(meter_position[slot]!=meter_goal[slot]){
        meter_position[slot]+=meter_position[slot]<meter_goal[slot]?1:-1;
        meter_dirty[slot]=1;
    }
    if(draw)meter_tiles_at(slot);
}
static void meter_draw(void){meter_draw_at(0,14,20);}

/* Three mechanical HP reels on Genesis Plane A. The first nine patterns
 * draw the window. The next three are unused control codes, restored by
 * init_video() on the way back to the field. */
#pragma once
enum { METER_UNIT=10, METER_STEPS=5 };
static int meter_position,meter_goal,meter_dirty;
static u8 meter_pattern[3];

static void meter_target(int value){
    if(value<0)value=0;
    if(value>999)value=999;
    meter_goal=value*METER_STEPS;
    meter_dirty=1;
}
static void meter_start(int value){
    meter_target(value);
    meter_position=meter_goal;
    for(int i=0;i<3;i++)meter_pattern[i]=0xff;
}
/* Keep the last HP alive until the wheel has actually stopped at zero. */
static int meter_value(void){
    return (u16)(meter_position+METER_STEPS-1)/METER_STEPS;
}

static void meter_tiles(void){
    if(!meter_dirty)return;
    meter_dirty=0;
    static const u8 phase[METER_STEPS]={0,2,3,5,6};
    unsigned whole=(u16)meter_position/METER_STEPS;
    unsigned offset=phase[meter_position-whole*METER_STEPS];
    /* Invert the 5x7 font for a dark digit on ivory. An amber reel signals
     * pending lethal damage. Each tile's rightmost column is a separator. */
    u32 amber=meter_goal==0?0x11111110u:0;
    for(int i=0;i<3;i++){
        unsigned next=(u16)whole/10u;
        unsigned digit=whole-next*10;
        whole=next;
        unsigned shift=offset;
        /* Only a nine crossing to zero carries into the next wheel.
         * Reading a fractional position makes healing reverse the very
         * same animation, even mid-borrow at 100 -> 099. */
        if(digit!=9)offset=0;
        /* A normal tick touches just one 32-byte tile. */
        unsigned key=digit|(shift<<4)|(amber?128:0);
        if(meter_pattern[i]==key)continue;
        meter_pattern[i]=key;
        vram((METER_UNIT+i)*32);
        const u32 *a=font+('0'+digit)*8;
        const u32 *b=digit==9?font+'0'*8:a+8;
        for(unsigned j=shift;j<shift+8;j++){
            u32 glyph=j<8?a[j]:b[j-8];
            u32 line=((glyph^0x33333333u)&0xfffffff0u)|(glyph&amber)|1u;
            VD=line>>16;VD=line;
        }
    }
}
static void meter_draw(void){
    meter_tiles();
    cell(14,20);
    VD=UI|(METER_UNIT+2);VD=UI|(METER_UNIT+1);VD=UI|METER_UNIT;
}
/* One tick per 60 Hz battle frame. A hidden meter keeps counting but
 * writes neither patterns nor cells until the HUD becomes visible. */
static void meter_tick(int draw){
    if(meter_position!=meter_goal){
        meter_position+=meter_position<meter_goal?1:-1;
        meter_dirty=1;
    }
    if(draw)meter_tiles();
}

/* The panorama is a second view of the Onett atlas. VDC background and
 * Genesis Plane A have different tile formats and independent origins.
 * One camera moves both. The 64 columns span exactly two viewports. */
#include "dawn_data.h"
static void morning_colors(const u16 *p){
    VC=0x8f02; /* CRAM words are adjacent. Scroll A uses every other word. */
    VC=0xc000;VC=0;
    for(int i=0;i<64;i++)VD=*p++;
    VC=0x8f04;
}
static void sunrise(void){
    no_sprites();exposure(0);
    draw_area(284,30,64,28);
    palette(32,DAWN_AMBER,96);
    vram(128*32);putdata(DAWN_ART,4096);
    vram(PLANE);
    for(int j=0;j<28;j++){
        for(int i=0;i<64;i++){
            int a=2272+i*8,b=240+j*8;
            unsigned w=blocks[(field_block(a,b)<<4)+atlas_cell(a,b)];
            VD=(128+(w&511))|((w>>3)&0x1800)|((((w>>10)&7)-2)<<13);
        }
    }
    morning_colors(DAWN_NIGHT);
    VC=0x8b03;VC=0x8d38;
    BTN(3)=64;
    cinematic=1;
    unsigned last=BTN(3);
    for(int t=0;t<240;t++){
        /* At zero Genesis gain, swap its palette invisibly. The VDC
         * carries the entire warm image across this midpoint. */
        if(t==120)morning_colors(DAWN_DAY);
        unsigned light=t<120?rise(t-16,103):255-rise(t-120,112);
        gains(light,t<16?rise(t,16):255-light);
        int offset=DAWN_SCROLL[t];
        camx=2272+offset;camy=240;
        vram(0xe000);
        for(int line=0;line<224;line++)VD=(-offset)&511;
        /* Alternate clocked and scroll-only acknowledgments so each
         * coprocessor advances its musical phrase exactly 120 times. */
        music((t&1)?3:1);INFO(19)=1;INFO(20)=t;
        publish(WALK,camx+128,352);
        wait_frame(last);last=BTN(3);
    }
    music(0);INFO(19)=0;cinematic=0;
    VC=0x8b00;VC=0x8f02;
    BTN(3)=0;exposure(255);clear();init_video();
    for(int i=0;i<64;i++)CACHE[i]=0;
    palette(32,atlas_palette(group,variant),96);
    field(x,y,0);render_cast(0);
    take_pan=0;reveal_pending=0;prev=read_buttons();
}

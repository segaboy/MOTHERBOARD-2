/* No-input title reel. VDC scrolls a circular window of world cells,
 * VDP Plane A opens and closes the iris and carries the two credits.
 * All multi-byte command fields are in 68000 byte order. */
#include "attract_data.h"
#define ATTRACT_BASE 0xd00000UL

static int attract_tick(u8 *last){
    publish(13,0,0);
    wait_frame(*last);
    *last=BTN(3);
    if(BTN(0)||BTN(1)){
        BTN(3)=63;
        return 1;
    }
    return 0;
}

static int attract_play(void){
    const u16 *p=(const u16 *)ATTRACT_BASE;
    u8 last=BTN(3);
    BTN(3)=63;
    VC=0x8f02;VC=0x8230;VC=0x857e;VC=0x8b00;
    no_sprites();
    for(int i=0;i<64;i++)CACHE[i]=0;
    for(int scene=0;scene<ATTRACT_SCENES;scene++){
        unsigned dark=*p++,length=*p++,ntiles=*p++,nworld=*p++;
        const u16 *colors=p;
        const u16 *credit=colors+256;
        const u32 *iris=(const u32 *)(credit+256);
        const u32 *world=iris+(ntiles<<3);
        p=(const u16 *)(world+(nworld<<3));
        /* EarthBound's normal black intervals double as load windows.
         * Slot zero masks the screen between apertures. */
        unsigned loaded=0;
        for(unsigned i=0;i<dark;i++){
            if(!i){
                BTN(3)=63;
                clear();
            }else if(i==1){
                palette(0,colors,256);
            }else if(loaded<ntiles){
                unsigned rows=ntiles-loaded;
                if(rows>32)rows=32;
                vram(loaded<<5);
                putdata(iris+(loaded<<3),rows<<3);
                loaded+=rows;
            }
            if(attract_tick(&last))return 1;
        }
        int brightness=-1;
        for(unsigned i=0;i<length;i++){
            camx=*p++;camy=*p++;
            /* The lower nibble selects a credit palette. The upper
             * bits carry the attenuation for the two-chip mixer. */
            unsigned level=*p++;
            int light=smooth_fades?15:(level&15);
            unsigned cells=*p++,names=*p++;
            if(light!=brightness){
                const u16 *row=credit+(light<<4);
                VC=0xc000;VC=0;
                for(int j=0;j<16;j++)VD=*row++;
                brightness=light;
            }
            while(cells--){
                unsigned offset=*p++,attr=*p++,slot=*p++,tile=*p++;
                W(0x220000UL+offset)=attr;
                copy32((volatile u32 *)(0x220000UL+slot),world+(tile<<3),8);
            }
            while(names--){
                vram(PLANE+*p++);
                VD=*p++;
            }
            if(smooth_fades){
                /* At the start, the closed iris hides tick zero in six
                 * scenes, two ticks in scene 6, and none in scene 8. */
                int span=scene==5?27:scene==7?29:28;
                unsigned gain=i<28?rise(i+1,span):rise(length-i,29);
                exposure(gain);
                BTN(3)=level>>10;
            }else BTN(3)=(level>>4)&63;
            if(attract_tick(&last))return 1;
        }
    }
    BTN(3)=63;
    for(int i=0;i<ATTRACT_TAIL;i++)if(attract_tick(&last))return 1;
    return 0;
}


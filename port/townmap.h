/* Onett and Twoson pocket guides. The VDC supplies the original town map and the
 * 68000 positions independent VDP pins from live world coordinates. */
#pragma once
#include "townmap_data.h"

enum { TOWN_PIN=1152, TOWN_LABEL=1164 };
typedef struct {
    const u16 *colors,*labels;
    const u32 *cells,*patterns,*guide;
    const u8 *exits,*points;
    int words,guide_words,total,city,ox,oy;
} TownSheet;
static const TownSheet town_sheets[]={
    {TOWN_COLORS,TOWN_LABELS,TOWN_CELLS,TOWN_PATTERNS,TOWN_GUIDE,
     TOWN_EXITS,TOWN_POINTS,TOWN_WORDS,TOWN_GUIDE_WORDS,TOWN_COUNT,1,888,128},
    {TOWN_TWO_COLORS,TOWN_TWO_LABELS,TOWN_TWO_CELLS,TOWN_TWO_PATTERNS,TOWN_TWO_GUIDE,
     TOWN_TWO_EXITS,TOWN_TWO_POINTS,TOWN_TWO_WORDS,TOWN_TWO_GUIDE_WORDS,TOWN_TWO_COUNT,2,768,5888}
};
static const TownSheet *town_sheet;
static int town_focus,town_clock,town_here;
static COLD void townmap_label(int pos,int id){
    const u16 *src=town_sheet->labels+64*id;
    for(int row=0;row<2;row++){
        cell(0,pos+row);
        for(int i=0;i<32;i++)VD=UI|(TOWN_LABEL+*src++);
    }
}
static COLD void townmap_cycle(int delta){
    int first=town_here?0:1;
    town_focus+=delta;
    if(town_focus<first)town_focus=town_sheet->total-1;
    if(town_focus>=town_sheet->total)town_focus=first;
    townmap_label(0,town_focus);
}
static COLD void townmap_pin(int px,int py,int attr){
    u16 *p=sat[count++];
    p[0]=128+py;p[1]=0x500|count;
    p[2]=UI|attr;p[3]=128+px-8;
}
static COLD int townmap_point(int wx,int wy,int *px,int *py){
    unsigned area=atlas_sector(wx,wy);
    if((int)(area>>3)==town_sheet->city){
        *px=(wx-town_sheet->ox)>>3;*py=(wy-town_sheet->oy)>>3;
        /* The Twoson title panel covers the first steps from Onett.
         * Pin that short stretch to the visible trail below the panel. */
        if(town_sheet->city==2&&*py<50&&*px>=15&&*px<88){
            *py=50;*px=49;
        }
        return *px>=15&&*px<=240&&*py>=15&&*py<=208;
    }
    *px=town_sheet->exits[area*2];*py=town_sheet->exits[area*2+1];
    return *px!=0;
}
static COLD void townmap_tick(int wx,int wy){
    static const u8 bob[]={0,1,2,3,3,2,1,0};
    int lift=bob[(town_clock++>>2)&7],px,py;
    count=0;
    if(town_focus){
        const u8 *target=town_sheet->points+2*(town_focus-1);
        townmap_pin(target[0],target[1]-8,TOWN_PIN+(lift<2?4:8));
    }
    if(townmap_point(wx,wy,&px,&py)){
        /* Flip the marker by the northern edge to keep the tip visible. */
        if(town_focus)lift=0;
        if(py<33)townmap_pin(px,py+lift,TOWN_PIN|0x1000);
        else townmap_pin(px,py-15-lift,TOWN_PIN);
    }
    flush_actors();
}
static COLD void townmap_show(int wx,int wy){
    unsigned sector=atlas_sector(wx,wy);
    int outside=(sector>>3)==2&&wx>=768&&wx<2816&&wy>=5888&&wy<7680;
    int inside=wx>=6400&&wy>=7040&&wy<8960&&TOWN_TWO_EXITS[sector*2];
    town_sheet=&town_sheets[outside||inside];
    clear();no_sprites();camx=camy=0;
    copy32((volatile u32 *)0x220000,town_sheet->cells,896);
    copy32((volatile u32 *)0x222000,town_sheet->patterns,town_sheet->words);
    palette(0,town_sheet->colors,32);
    VC=0xc06c;VC=0;VD=0xeca;VD=0x42e;VD=0x2ce;VD=0x622;VD=0xa64;
    vram(TOWN_PIN*32);putdata(TOWN_PINS,96);
    vram(TOWN_LABEL*32);putdata(town_sheet->guide,town_sheet->guide_words);
    townmap_label(26,town_sheet->total);
    int px,py;
    town_here=townmap_point(wx,wy,&px,&py);
    town_focus=town_here?0:1;town_clock=0;
    townmap_cycle(0);townmap_tick(wx,wy);
}

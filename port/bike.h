/* Punk-Sure bicycle. The rental lives in the save. The display tiles
 * and sound patches are reconstructed when a mounted rider is loaded. */
#pragma once
#include "bike_data.h"
enum { BIKE_OFFER=90, BIKE_CONFIRM, BIKE_GIVE_BACK };
static int bike_rented,bike_riding;

static int bike_outside(void){
    unsigned area=atlas_group(x,y);
    return (area==1||area==2)&&(!story||story>=FAREWELL);
}
static COLD void bike_patch(int riding){
    /* Replace only the WALK effect, never a music page. The next serial
       starts a 16-step cue using the two workers' existing envelopes. */
    const u8 *fx=BIKE_PATCH+96*riding;
    for(int i=0;i<16;i++){
        PCERAM(0x1710+i)=fx[i];PCERAM(0x1810+i)=fx[16+i];
        PCERAM(0x1910+i)=fx[32+i];
        ZRAM(0x1010+i)=fx[48+i];ZRAM(0x1110+i)=fx[64+i];
        ZRAM(0x1210+i)=fx[80+i];
    }
}
static COLD void bike_restore(unsigned flags){
    bike_rented=flags==1||flags==3;
    bike_riding=flags==3&&bike_outside()&&!paula_in_party()&&!jeff_in_party()&&!poo_in_party();
    if(bike_riding)bike_patch(1);
}
static COLD void bike_park(void){
    if(bike_riding){
        bike_riding=0;bike_patch(0);autosave=1;
    }
}
static COLD void bike_toggle(void){
    clear();mode=WALK;motion=0;cool=6;
    if(bike_riding){bike_park();return;}
    if(paula_in_party()||jeff_in_party()||poo_in_party()){
        say("You can't ride a bicycle with two people!");return;
    }
    if(!bike_outside()){
        say("Ride outside in Onett or Twoson.");return;
    }
    bike_riding=1;bike_patch(1);autosave=1;
}
static void bike_bell(void){++serial;}
static unsigned bike_speed(unsigned inc){
    /* 2.5 times walking speed. Keep the terrain and diagonal factors. */
    return inc*2+(inc>>1);
}
static COLD void bike_talk(void){
    pending=bike_rented?BIKE_GIVE_BACK:BIKE_OFFER;
    say(bike_rented?BIKE_RETURN:BIKE_WELCOME);
}
static COLD void bike_event(int event){
    if(event==BIKE_GIVE_BACK){
        if(answer){say(BIKE_KEEP);return;}
        bike_park();bike_rented=0;autosave=1;say(BIKE_THANKS);
    }else if(answer){
        say(BIKE_REFUSE);
    }else if(event==BIKE_OFFER){
        pending=BIKE_CONFIRM;say(BIKE_RENT);
    }else{
        bike_rented=1;autosave=1;say(BIKE_LEND);
    }
}
static void bike_actor(void){
    if(count>62)return;
    int pose=(dir&7)*2+((motion>>4)&1);
    const u32 *src=(const u32 *)(BIKE_BASE+pose*960);
    sprite_field_palette(BIKE_SLOT);
    for(int part=0;part<2;part++){
        int tile=128+count*16,tiles=part?4:16;
        u16 key=0x7000|(pose<<1)|part;
        if(CACHE[count]!=key){
            CACHE[count]=key;
            vram(tile<<5);putdata(src,tiles*8);
            sprite_shade(tile,src+tiles*8,tiles);
        }
        src+=tiles*12;
        ground[count]=112;
        u16 *p=sat[count++];
        p[0]=SPR_Y(128+112-32+part*32,BIKE_SLOT)|field_stencil(128,112);
        p[1]=part?0xc00:0xf00;
        p[2]=((BIKE_SLOT&3)<<13)|tile;p[3]=128+128-16;
    }
}

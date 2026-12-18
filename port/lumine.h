/* Tenda Cave Talking Rock, Lumine Hall #7 (Electro Specter, Melody #7),
 * Lost Underworld (World-Wise Tenda & Chomposaur), and Fire Spring #8
 * (Carbon Dog, Melody #8 -> ALL 8/8 Sound Stone melodies complete!).
 * Persistent progress occupies 0x5f002b (lumine_flags), preserving every
 * v0.5-v0.15 save byte and 256-byte .bhs. */
#pragma once
#include "lumine_data.h"

enum {
    LF_ROCK=1, LF_SPECTER=2, LF_MELODY7=4,
    LF_TENDA_UW=8, LF_CARBON=16, LF_MELODY8=32
};
enum {
    LM_EV_SPECTER_FIGHT=260, LM_EV_CARBON_FIGHT
};

static int lumine_met;

static void lumine_reset(void){lumine_flags=0;lumine_met=0;}
static COLD void lumine_start(void){
    scaraba_start();
    story=LUMINE_TALK;location=LAND_TENDA_VILLAGE;
    x=152;y=416;dir=0;
    victories=36;cash=28000;
    scaraba_flags=0x7f;
    lumine_flags=0;lumine_met=0;
}
static void lumine_load(void){lumine_flags=B(0x5f002b);}
static void lumine_save(void){
    if(lumine_flags)B(0x5f002b)=lumine_flags;
}
static COLD void lumine_say(unsigned id,int next){
    pending=next;say(lumine_str(id));
}

/* Draw a pose from lumine.bin at world (wx, wy). Cache tag 0x3800..0x38ff. */
static __attribute__((noinline)) void lumine_pose(unsigned id,int wx,int wy){
    int px=wx-camx,py=wy-camy;
    if(px < -48||px>304||py < -48||py>288)return;
    while(id&&count<64){
        const CastPose *s=LUMINE_POSES+id;
        int tile=128+count*16;
        sprite_field_palette(s->pal);
        u16 key=0x3800u|id;
        if(CACHE[count]!=key){
            const u32 *source=(const u32 *)(LUMINE_BASE+s->offset);
            CACHE[count]=key;
            vram(tile<<5);putdata(source,s->w*s->h*8);
            sprite_shade(tile,source+s->w*s->h*8,s->w*s->h);
        }
        u16 *p=sat[count++];
        p[0]=SPR_Y(py+s->y+128,s->pal);p[1]=((s->w-1)<<10)|((s->h-1)<<8)|count;
        p[2]=((s->pal&3)<<13)|tile;p[3]=px+s->x+128;
        id=s->next;
    }
}
static void lumine_actor(unsigned who,int wx,int wy,int facing,int phase){
    unsigned idx=who*8u+((unsigned)(facing&6)|(unsigned)(phase&1));
    lumine_pose(lumine_actor_poses[idx],wx,wy);
}

static int lumine_visible(int n){
    if(story<LUMINE_TALK)return 1;
    if(n==1246&&(lumine_flags&LF_SPECTER))return 0;
    if(n==1276&&(lumine_flags&LF_CARBON))return 0;
    return 1;
}

static int lumine_patrol(int reach){
    if(story<LUMINE_TALK)return 0;
    int phase=(frames>>1)&63;
    int drift=(phase<32?phase:63-phase)-16;
    if(group==26&&variant==0&&!(lumine_met&1)){
        int a=3864+drift,b=912;
        if(!reach)lumine_actor(0,a,b,phase>=32?6:2,frames>>3);
        else if(mag(x-a)+mag(y-b)<reach){lumine_met|=1;fight(49);return 1;}
    }
    if(group==0&&variant==1&&!(lumine_met&2)){
        int a=2560+drift,b=2920;
        if(!reach)lumine_actor(1,a,b,phase>=32?6:2,frames>>3);
        else if(mag(x-a)+mag(y-b)<reach){lumine_met|=2;fight(51);return 1;}
    }
    return 0;
}

static void lumine_cast(void){
    if(story<LUMINE_TALK)return;
    lumine_patrol(0);
}

static COLD void sanctuary_lumine(void){
    if(lumine_flags&LF_MELODY7)return;
    lumine_flags|=LF_MELODY7;
    if(story<UNDERWORLD_TREK)story=UNDERWORLD_TREK;
    party_full_heal();motion=0;autosave=1;
    say(lumine_str(LM_LUMINE_SANCTUARY));
    play_melody_id(6);
}
static COLD void sanctuary_fire(void){
    if(lumine_flags&LF_MELODY8)return;
    lumine_flags|=LF_MELODY8;
    if(story<LUMINE_CLEAR)story=LUMINE_CLEAR;
    party_full_heal();motion=0;autosave=1;
    say(lumine_str(LM_FIRE_SANCTUARY));
    play_melody_id(7);
}

static int lumine_door(const AtlasDoor *d){
    if(story<LUMINE_TALK)return 0;
    if(d->tx==7320&&d->ty==4792&&!(lumine_flags&LF_SPECTER)){
        lumine_say(LM_SPECTER_PRE,LM_EV_SPECTER_FIGHT);return 1;
    }
    if(d->tx==6352&&d->ty==9880&&!(lumine_flags&LF_CARBON)){
        lumine_say(LM_CARBON_PRE,LM_EV_CARBON_FIGHT);return 1;
    }
    return 0;
}

static COLD int lumine_check(int dx,int dy){
    if(story<LUMINE_TALK)return 0;
    (void)dx;(void)dy;
    if(group==26&&variant==2&&!(lumine_flags&LF_MELODY7)&&x<=7296){
        sanctuary_lumine();return 1;
    }
    if(group==26&&variant==3&&(lumine_flags&LF_CARBON)&&!(lumine_flags&LF_MELODY8)&&
       y>=9600&&x<=6320){
        sanctuary_fire();return 1;
    }
    return lumine_patrol(28);
}

static COLD int lumine_talk(int n){
    if(story<LUMINE_TALK)return 0;
    if(n==1260){
        lumine_flags|=LF_ROCK;autosave=1;
        say(lumine_str(LM_TALKING_ROCK));return 1;
    }
    if(n==1246&&!(lumine_flags&LF_SPECTER)){
        lumine_say(LM_SPECTER_PRE,LM_EV_SPECTER_FIGHT);return 1;
    }
    if(n==1291||n==1288){
        lumine_flags|=LF_TENDA_UW;party_full_heal();autosave=1;
        say(lumine_str(LM_WORLD_TENDA));return 1;
    }
    if(n==1276&&!(lumine_flags&LF_CARBON)){
        lumine_say(LM_CARBON_PRE,LM_EV_CARBON_FIGHT);return 1;
    }
    return 0;
}

static void lumine_events(void){
    if(story<LUMINE_TALK)return;
    if(group==26&&variant==2&&!(lumine_flags&LF_MELODY7)&&x<=7288){
        sanctuary_lumine();return;
    }
    if(group==26&&variant==3&&(lumine_flags&LF_CARBON)&&!(lumine_flags&LF_MELODY8)&&
       y>=9600&&x<=6304){
        sanctuary_fire();return;
    }
    lumine_patrol(14);
}

static COLD void lumine_event(int event){
    switch(event){
    case LM_EV_SPECTER_FIGHT:boss=22;fight(50);break;
    case LM_EV_CARBON_FIGHT:boss=23;fight(52);break;
    }
}

static COLD void lumine_result(void){
    int which=boss;
    if(!hp&&(!paula_in_party()||!paula_hp)&&(!jeff_in_party()||!jeff_hp)&&(!poo_in_party()||!poo_hp)){
        party_full_heal();
        if(story>=UNDERWORLD_TREK){location=LAND_LOST_UNDERWORLD;land(2600,2808);}
        else{location=LAND_TENDA_VILLAGE;land(152,416);}
        return;
    }
    land(x,y);
    if(which==22){
        lumine_flags|=LF_SPECTER;
        if(story<LUMINE_HALL_CLEAR)story=LUMINE_HALL_CLEAR;
        autosave=1;
    }else if(which==23){
        lumine_flags|=LF_CARBON;
        if(story<FIRE_CLEAR)story=FIRE_CLEAR;
        autosave=1;
    }
}

static COLD int lumine_goal(void){
    if(story<LUMINE_TALK)return 0;
    if(story==LUMINE_TALK){
        location=LAND_TENDA_VILLAGE;
        if(group==26&&variant==0){dir=0;land(3504,224);}
        else if(group==30&&variant==2&&y>=2000){
            if(!(lumine_flags&LF_ROCK)){dir=4;land(1176,2696);}
            else{dir=6;land(1088,2696);}
        }else{dir=0;land(152,416);}
    }else if(story==LUMINE_HALL_CLEAR){
        location=LAND_TENDA_VILLAGE;
        if(group==26&&variant==2){dir=6;land(7304,4792);}
        else{dir=0;land(3160,152);}
    }else if(story==UNDERWORLD_TREK){
        location=LAND_LOST_UNDERWORLD;
        if(group==26&&variant==3){dir=0;land(3344,6392);}
        else if(!(lumine_flags&LF_TENDA_UW)){dir=0;land(2296,2600);}
        else{dir=0;land(1872,3112);}
    }else if(story==FIRE_CLEAR){
        location=LAND_LOST_UNDERWORLD;
        if(group==26&&variant==3&&y>=9600){dir=6;land(6320,9880);}
        else{dir=0;land(3344,6368);}
    }else{
        story=MAGICANT_REALM;location=LAND_ONETT;dir=0;land(6016,4536);
    }
    return 1;
}

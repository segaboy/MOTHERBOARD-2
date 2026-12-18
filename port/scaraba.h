/* Summers -> Kraken -> Scaraba & Pyramid (Guardian General & Hawk Eye) ->
 * Deep Darkness (Monkey Inn & Master Barf) -> Tenda Village (Shyness Cure) ->
 * Dalaam Pink Cloud #6 (Thunder and Storm, Sound Stone Melody #6).
 * Persistent progress occupies 0x5f002a (scaraba_flags), preserving every
 * v0.5-v0.14 save byte and 256-byte .bhs. */
#pragma once
#include "scaraba_data.h"

enum {
    SCF_KRAKEN=1, SCF_GENERAL=2, SCF_HAWKEYE=4, SCF_BARF=8,
    SCF_TENDA=16, SCF_THUNDER=32, SCF_MELODY6=64, SCF_INN=128
};
enum {
    SC_EV_SAIL_ASK=250, SC_EV_GENERAL_FIGHT, SC_EV_HAWKEYE_SUB,
    SC_EV_INN_ASK, SC_EV_BARF_FIGHT, SC_EV_TENDA_ASK, SC_EV_THUNDER_FIGHT
};

static int scaraba_met;

static void scaraba_reset(void){scaraba_flags=0;scaraba_met=0;}
static COLD void scaraba_start(void){
    dalaam_start();
    story=SCARABA_SAIL;location=LAND_SUMMERS;
    x=6944;y=2872;dir=2;
    victories=32;cash=14000;
    paula_xp=65000;paula_hp=paula_maxhp();paula_pp=paula_maxpp();
    dalaam_flags=0xff;
    poo_xp=65000;poo_hp=poo_maxhp();poo_pp=poo_maxpp();
    scaraba_flags=0;scaraba_met=0;
}
static void scaraba_load(void){scaraba_flags=B(0x5f002a);}
static void scaraba_save(void){
    if(scaraba_flags)B(0x5f002a)=scaraba_flags;
}
static int scaraba_asks(int event){
    return event==SC_EV_SAIL_ASK||event==SC_EV_INN_ASK||event==SC_EV_TENDA_ASK;
}
static COLD void scaraba_say(unsigned id,int next){
    pending=next;say(scaraba_str(id));
}

/* Draw a pose from scaraba.bin at world (wx, wy). Cache tag 0x3400..0x34ff. */
static __attribute__((noinline)) void scaraba_pose(unsigned id,int wx,int wy){
    int px=wx-camx,py=wy-camy;
    if(px < -48||px>304||py < -48||py>288)return;
    while(id&&count<64){
        const CastPose *s=SCARABA_POSES+id;
        int tile=128+count*16;
        sprite_field_palette(s->pal);
        u16 key=0x3400u|id;
        if(CACHE[count]!=key){
            const u32 *source=(const u32 *)(SCARABA_BASE+s->offset);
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
static void scaraba_actor(unsigned who,int wx,int wy,int facing,int phase){
    unsigned idx=who*8u+((unsigned)(facing&6)|(unsigned)(phase&1));
    scaraba_pose(scaraba_actor_poses[idx],wx,wy);
}

static int scaraba_visible(int n){
    if(story<SCARABA_SAIL)return 1;
    if((n==1143||n==1154)&&story>=PYRAMID_BOSS)return 0;
    if(n==1180&&(scaraba_flags&SCF_GENERAL))return 0;
    if(n==1118&&(scaraba_flags&SCF_THUNDER))return 0;
    return 1;
}

static int scaraba_patrol(int reach){
    if(story<SCARABA_SAIL)return 0;
    int phase=(frames>>1)&63;
    int drift=(phase<32?phase:63-phase)-16;
    if(group==0&&variant==0&&!(scaraba_met&1)){
        int a=5688+drift,b=2560;
        if(!reach)scaraba_actor(0,a,b,phase>=32?6:2,frames>>3);
        else if(mag(x-a)+mag(y-b)<reach){scaraba_met|=1;fight(44);return 1;}
    }
    if(group==6&&variant==3&&!(scaraba_met&2)){
        int a=5560+drift,b=7224;
        if(!reach)scaraba_actor(1,a,b,phase>=32?6:2,frames>>3);
        else if(mag(x-a)+mag(y-b)<reach){scaraba_met|=2;fight(46);return 1;}
    }
    return 0;
}

static void scaraba_cast(void){
    if(story<SCARABA_SAIL)return;
    if(group==6&&variant==3&&!(scaraba_flags&SCF_BARF))
        scaraba_pose(SC_POSE_BARF,5368,7168);
    scaraba_patrol(0);
}

static COLD void sanctuary_pink(void){
    if(scaraba_flags&SCF_MELODY6)return;
    scaraba_flags|=SCF_MELODY6;
    if(story<SCARABA_CLEAR)story=SCARABA_CLEAR;
    party_full_heal();motion=0;autosave=1;
    say(scaraba_str(SC_PINK_SANCTUARY));
    play_melody_id(5);
}

static int scaraba_door(const AtlasDoor *d){
    if(story<SCARABA_SAIL)return 0;
    if(d->tx==3632&&d->ty==6192&&!(scaraba_flags&SCF_THUNDER)){
        scaraba_say(SC_THUNDER_PRE,SC_EV_THUNDER_FIGHT);return 1;
    }
    return 0;
}

static COLD int scaraba_check(int dx,int dy){
    if(story<SCARABA_SAIL)return 0;
    int tx=x+dx,ty=y+dy;
    if(group==6&&variant==3&&!(scaraba_flags&SCF_BARF)&&
       mag(tx-5368)+mag(ty-7168)<44){
        pending=SC_EV_BARF_FIGHT;
        say("Master Barf blocks the swamp! Brace for his foul assault!");
        return 1;
    }
    if(group==9&&variant==3&&!(scaraba_flags&SCF_MELODY6)&&
       x<=3592&&mag(y-6192)<48){
        sanctuary_pink();return 1;
    }
    return scaraba_patrol(28);
}

static COLD int scaraba_talk(int n){
    if(story<SCARABA_SAIL)return 0;
    if(n==1063){
        if(!(scaraba_flags&SCF_KRAKEN)){
            scaraba_say(SC_SAILOR_ASK,SC_EV_SAIL_ASK);return 1;
        }
        location=LAND_SCARABA;dir=4;land(1216,4208);
        say(scaraba_str(SC_SCARABA_LOCAL));return 1;
    }
    if(n==1180&&!(scaraba_flags&SCF_GENERAL)){
        pending=SC_EV_GENERAL_FIGHT;
        say("The Guardian General awakens to defend the Pyramid!");
        return 1;
    }
    if(n==1193){
        if(!(scaraba_flags&SCF_GENERAL)){
            say("Defeat the Guardian General first to unseal the casket!");
            return 1;
        }
        if(!(scaraba_flags&SCF_HAWKEYE)){
            scaraba_say(SC_PYRAMID_CASKET,SC_EV_HAWKEYE_SUB);return 1;
        }
        say("The Hawk Eye shines brightly in your pocket.");return 1;
    }
    if(n==1228){
        scaraba_say(SC_MONKEY_INN,SC_EV_INN_ASK);return 1;
    }
    if(n==1267){
        scaraba_flags|=SCF_INN;party_full_heal();autosave=1;
        say(scaraba_str(SC_TENDA_SPRING));return 1;
    }
    if(n==1252){
        if(!(scaraba_flags&SCF_TENDA)){
            scaraba_say(SC_TENDA_SHY,SC_EV_TENDA_ASK);return 1;
        }
        say("Thank you! We Tendas are no longer shy! Seek Pink Cloud!");
        return 1;
    }
    if(n==1118&&!(scaraba_flags&SCF_THUNDER)){
        scaraba_say(SC_THUNDER_PRE,SC_EV_THUNDER_FIGHT);return 1;
    }
    return 0;
}

static void scaraba_events(void){
    if(story<SCARABA_SAIL)return;
    if(group==9&&variant==3&&!(scaraba_flags&SCF_MELODY6)&&x<=3584){
        sanctuary_pink();return;
    }
    scaraba_patrol(14);
}

static COLD void scaraba_event(int event){
    switch(event){
    case SC_EV_SAIL_ASK:
        if(!answer){boss=18;fight(43);}
        else say("Come back when you are ready to brave the Kraken!");
        break;
    case SC_EV_GENERAL_FIGHT:boss=19;fight(45);break;
    case SC_EV_HAWKEYE_SUB:
        scaraba_flags|=SCF_HAWKEYE;
        if(story<DARKNESS_BARF)story=DARKNESS_BARF;
        location=LAND_DEEP_DARKNESS;dir=6;land(5632,7168);
        say("You found the Hawk Eye! The submarine carries you to Deep Darkness!");
        break;
    case SC_EV_INN_ASK:
        if(!answer){
            scaraba_flags|=SCF_INN;party_full_heal();autosave=1;
            say("You rested at the Monkey Inn! Everyone is fully refreshed!");
        }
        break;
    case SC_EV_BARF_FIGHT:boss=20;fight(47);break;
    case SC_EV_TENDA_ASK:
        if(!answer){
            scaraba_flags|=SCF_TENDA;
            if(story<PINK_CLOUD)story=PINK_CLOUD;
            party_full_heal();autosave=1;
            say("You shared Overcoming Shyness! The Tenda tribe cheers! Head for Pink Cloud!");
        }else say("Come back when you bring the Overcoming Shyness book.");
        break;
    case SC_EV_THUNDER_FIGHT:boss=21;fight(48);break;
    }
}

static COLD void scaraba_result(void){
    int which=boss;
    if(!hp&&(!paula_in_party()||!paula_hp)&&(!jeff_in_party()||!jeff_hp)&&(!poo_in_party()||!poo_hp)){
        party_full_heal();
        if(story>=PINK_CLOUD){location=LAND_DALAAM;land(4560,3592);}
        else if(story>=DARKNESS_BARF){location=LAND_DEEP_DARKNESS;land(5632,7168);}
        else if(story>=PYRAMID_BOSS){location=LAND_SCARABA;land(1216,4208);}
        else{location=LAND_SUMMERS;land(6944,2872);}
        return;
    }
    if(which==18){
        scaraba_flags|=SCF_KRAKEN;
        if(story<PYRAMID_BOSS)story=PYRAMID_BOSS;
        location=LAND_SCARABA;dir=4;land(1216,4208);
        say(scaraba_str(SC_SCARABA_LOCAL));
        return;
    }
    land(x,y);
    if(which==19){
        scaraba_flags|=SCF_GENERAL;autosave=1;
        say("Guardian General fell! Inspect the Pyramid casket for the Hawk Eye!");
    }else if(which==20){
        scaraba_flags|=SCF_BARF;
        if(story<TENDA_SHYNESS)story=TENDA_SHYNESS;
        autosave=1;
        say("Master Barf vanished! The trail west to Tenda Village is open!");
    }else if(which==21){
        scaraba_flags|=SCF_THUNDER;
        if(story<PINK_CLEAR)story=PINK_CLEAR;
        autosave=1;
    }
}

static COLD int scaraba_goal(void){
    if(story<SCARABA_SAIL)return 0;
    if(story==SCARABA_SAIL){
        location=LAND_SUMMERS;dir=2;land(6944,2872);
    }else if(story==PYRAMID_BOSS){
        location=LAND_SCARABA;
        if(group==0&&variant==0){
            if(!(scaraba_flags&SCF_GENERAL)){dir=2;land(4272,8944);}
            else{dir=0;land(896,3720);}
        }else{dir=0;land(1784,4904);}
    }else if(story==DARKNESS_BARF){
        location=LAND_DEEP_DARKNESS;dir=6;land(5400,7168);
    }else if(story==TENDA_SHYNESS){
        location=LAND_TENDA_VILLAGE;
        if(group==30&&variant==2){dir=0;land(464,360);}
        else{dir=0;land(4496,7064);}
    }else if(story==PINK_CLOUD){
        location=LAND_DALAAM;
        if(group==29&&variant==1){dir=0;land(2080,5536);}
        else{dir=0;land(4328,4192);}
    }else if(story==PINK_CLEAR){
        location=LAND_DALAAM;
        if(group==9&&variant==3){dir=6;land(3608,6192);}
        else{dir=6;land(2080,5512);}
    }else{
        story=LUMINE_TALK;location=LAND_TENDA_VILLAGE;dir=0;land(152,416);
    }
    return 1;
}

/* Lilliput Steps Sanctuary #2, Chaos Theater, Runaway Five and Threed.
 * Persistent progress occupies one previously unused save byte at 0x5f00ee,
 * preserving v0.5-v0.10 saves and the opening names at 0x5f00f0. */
#pragma once
#include "threed_data.h"

enum {
    TF_MONDO=1, TF_MELODY2=2, TF_LUCKY=4, TF_PAID=8,
    TF_THREED=16, TF_TENT=32, TF_HONEY=64, TF_HOTEL=128
};
enum {
    TH_MONDO_FIGHT=150, TH_POOCHY_ASK, TH_POOCHY_PAID2,
    TH_BUS_ASK, TH_BUS_GO, TH_HOTEL_ASK, TH_HOTEL_WAKE,
    TH_TENT_FIGHT, TH_BUS_BACK_ASK, TH_BUS_BACK_GO
};
enum { BUS_RIDE=40 };

static int threed_met, active_melody;

static void threed_reset(void){
    threed_flags=0;threed_met=0;active_melody=0;
}
static void threed_load(void){
    threed_flags=B(0x5f00ee);
}
static void threed_save(void){
    B(0x5f00ee)=threed_flags;
}
static COLD void threed_start(void){
    story=LILLIPUT_CAVE;location=LAND_TWOSON;
    x=4184;y=7712;dir=2;
    xp=6200;cash=10450;victories=20;
    has_map=bat=1;goods=8;hp=maxhp();pp=10;
    twoson_seen=7;twoson_nights=2;twoson_apple=2;twoson_phone=1;
    paula_flags=PF_EVERDRED|PF_ERASER|PF_STATUE|PF_BADGE|
                PF_POKEY|PF_KEY|PF_JOINED|PF_WAD;
    paula_extra=PE_HQ_GUARD|PE_DAD_HOME|PE_PHONE_RING;
    paula_xp=2400;paula_hp=paula_maxhp();paula_pp=paula_maxpp();
    threed_flags=0;threed_met=0;
}
static int threed_asks(int event){
    return event==TH_POOCHY_ASK||event==TH_BUS_ASK||
           event==TH_HOTEL_ASK||event==TH_BUS_BACK_ASK;
}
static void threed_say(unsigned id,int next){
    pending=next;say(threed_str(id));
}

/* Load one of the eight decoded US Sound Stone melodies (0..7) into the
 * HuC6280 and Z80 score pages. */
static void threed_load_melody(int which){
    if(which<0||which>7)which=0;
    active_melody=which;
    /* A replay can interrupt a pickup on the same music command.
     * Invalidate both active scores so each worker starts on row zero. */
    PCERAM(8)=0;ZRAM(0x1fe6)=0;
    const u8 *src=(const u8 *)(THREED_BASE+THREED_MELODY_OFF+(u32)which*936u);
    for(int i=0;i<156;i++)PCERAM(0x0600+i)=src[i];
    src+=156;
    for(int i=0;i<156;i++)PCERAM(0x0700+i)=src[i];
    src+=156;
    for(int i=0;i<156;i++)ZRAM(0x0e00+i)=src[i];
    src+=156;
    for(int i=0;i<156;i++)ZRAM(0x0f00+i)=src[i];
    src+=156;
    for(int i=0;i<156;i++)ZRAM(0x1d00+i)=src[i];
    src+=156;
    for(int i=0;i<156;i++)ZRAM(0x1e00+i)=src[i];
}

/* Draw a linked multi-piece pose from threed.bin. Cache tag 0x3000..0x30ff. */
static __attribute__((noinline)) void threed_pose(unsigned id,int wx,int wy){
    int px=wx-camx,py=wy-camy;
    if(px < -48||px>304||py < -48||py>288)return;
    while(id&&count<64){
        const CastPose *s=THREED_POSES+id;
        int tile=128+count*16;
        sprite_field_palette(s->pal);
        u16 key=0x3000u|id;
        if(CACHE[count]!=key){
            const u32 *source=(const u32 *)(THREED_BASE+s->offset);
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
static void threed_actor(unsigned who,int wx,int wy,int facing,int phase){
    unsigned idx=who*8u+((unsigned)(facing&6)|(unsigned)(phase&1));
    threed_pose(threed_actor_poses[idx],wx,wy);
}
static void threed_bus(int wx,int wy,int facing){
    threed_pose(threed_bus_poses[(facing>>1)&3],wx,wy);
}

static int threed_visible(int n){
    if(story<TWOSON)return 1;
    if(n==451&&(threed_flags&TF_MONDO))return 0;
    if((threed_flags&TF_PAID)&&(n==328||n==374||(n>=248&&n<=252)))return 0;
    return 1;
}

static int threed_patrol(int reach){
    if(story<PAULA_HOME)return 0;
    int phase=(frames>>1)&63;
    int drift=(phase<32?phase:63-phase)-16;
    if(group==28&&variant==4){
        for(int i=0;i<2;i++){
            if(threed_met&(1<<i))continue;
            int a=i?3760:3456,b=i?1280:1504;
            if(i)b+=drift;else a+=drift;
            if(!reach)threed_actor(1+i,a,b,i?(phase>=32?0:4):(phase>=32?6:2),frames>>3);
            else if(mag(x-a)+mag(y-b)<reach){
                threed_met|=1<<i;fight(19+i);return 1;
            }
        }
    }
    if(group==3&&variant==0&&(threed_flags&TF_THREED)){
        for(int i=0;i<2;i++){
            if(threed_met&(4<<i))continue;
            int a=i?5792:5344,b=9024;
            if(i)a+=drift;else b+=drift;
            if(!reach)threed_actor(3+i,a,b,i?(phase>=32?6:2):(phase>=32?0:4),frames>>3);
            else if(mag(x-a)+mag(y-b)<reach){
                threed_met|=4<<i;fight(22+i);return 1;
            }
        }
    }
    return 0;
}

static void threed_cast(void){
    if(story<TWOSON)return;
    if(performance==BUS_RIDE){
        threed_bus(x,y+((frames>>2)&1),2);
        return;
    }
    if(group==2&&variant==0&&(threed_flags&TF_PAID)){
        threed_bus(BUS_EXT_X,BUS_EXT_Y,2);
        threed_actor(0,LUCKY_BUS_X,LUCKY_BUS_Y,4,0);
    }
    if(group==3&&variant==0&&(threed_flags&TF_THREED)){
        threed_bus(5464,8992,2);
        threed_actor(0,5504,9000,4,0);
        if(!(threed_flags&TF_TENT)){
            threed_pose(TH_POSE_EYE_L,TENT_EYE_LX,TENT_EYE_LY);
            threed_pose(TH_POSE_EYE_R,TENT_EYE_RX,TENT_EYE_RY);
            threed_pose((frames&8)?TH_POSE_MOUTH1:TH_POSE_MOUTH0,TENT_MOUTH_X,TENT_MOUTH_Y);
        }else{
            threed_pose(TH_POSE_CAN,TENT_CAN_X,TENT_CAN_Y);
        }
    }
    threed_patrol(0);
}

static void play_melody_id(int which);

static void sanctuary_lilliput(void){
    if(!(threed_flags&TF_MONDO)||(threed_flags&TF_MELODY2))return;
    threed_flags|=TF_MELODY2;
    if(story<CHAOS_DEBT)story=CHAOS_DEBT;
    hp=maxhp();pp=10;paula_heal();
    motion=0;autosave=1;
    say(threed_str(TT_SANCTUARY2));
    play_melody_id(1);
}

static int threed_door(const AtlasDoor *d){
    if(story<PAULA_HOME)return 0;
    if(d->tx==3128&&d->ty==1672&&story<LILLIPUT_CAVE){
        story=LILLIPUT_CAVE;autosave=1;
    }
    if(d->tx==3096&&d->ty==8104&&!(threed_flags&TF_MONDO)){
        threed_say(TT_MONDO,TH_MONDO_FIGHT);return 1;
    }
    return 0;
}

static COLD int threed_check(int dx,int dy){
    if(story<PAULA_HOME)return 0;
    int tx=x+dx,ty=y+dy;
    if(group==6&&variant==4&&!(threed_flags&TF_MELODY2)&&
       mag(x-3096)<48&&mag(y-8192)<48){
        sanctuary_lilliput();return 1;
    }
    if(group==2&&variant==0&&(threed_flags&TF_PAID)){
        if(mag(tx-LUCKY_BUS_X)+mag(ty-LUCKY_BUS_Y)<40||
           mag(tx-BUS_EXT_X)+mag(ty-BUS_EXT_Y)<48){
            threed_say(TT_BUS_ASK,TH_BUS_ASK);return 1;
        }
    }
    if(group==3&&variant==0&&(threed_flags&TF_THREED)){
        if(mag(tx-5504)+mag(ty-9000)<36||mag(tx-5464)+mag(ty-8992)<44){
            threed_say(TT_BUS_ASK,TH_BUS_BACK_ASK);return 1;
        }
        if(!(threed_flags&TF_TENT)&&mag(tx-TENT_MOUTH_X)+mag(ty-TENT_MOUTH_Y)<44){
            threed_say(TT_TENT_ROAR,TH_TENT_FIGHT);return 1;
        }
        if((threed_flags&TF_TENT)&&mag(tx-TENT_CAN_X)+mag(ty-TENT_CAN_Y)<36){
            if(!(threed_flags&TF_HONEY)){
                threed_flags|=TF_HONEY;autosave=1;
                say(threed_str(TT_FLY_HONEY));return 1;
            }
            say("The trash can is empty now.");return 1;
        }
    }
    return threed_patrol(28);
}

static COLD int threed_talk(int n){
    if(story<TWOSON)return 0;
    if(n==451&&story>=PAULA_HOME&&!(threed_flags&TF_MONDO)){
        threed_say(TT_MONDO,TH_MONDO_FIGHT);return 1;
    }
    if(n==248){
        threed_flags|=TF_LUCKY;autosave=1;
        say(threed_str((threed_flags&TF_PAID)?TT_LUCKY_FREED:TT_LUCKY_DEBT));return 1;
    }
    if(n==249){
        say(threed_str(TT_GORGEOUS));return 1;
    }
    if(n==253){
        if(threed_flags&TF_PAID){say(threed_str(TT_POOCHY_DONE));return 1;}
        if((paula_flags&PF_WAD)&&!(threed_flags&TF_MELODY2)){
            say("Visit Lilliput Steps before leaving Twoson.");return 1;
        }
        if(paula_flags&PF_WAD){threed_say(TT_POOCHY_UNPAID,TH_POOCHY_ASK);return 1;}
        say(threed_str(TT_POOCHY_UNPAID));return 1;
    }
    if(n==483){
        threed_say(TT_HOTEL_ASK,TH_HOTEL_ASK);return 1;
    }
    return 0;
}

static void threed_events(void){
    if(story<PAULA_HOME)return;
    if(story==PAULA_HOME&&group==28&&variant==4){
        story=LILLIPUT_CAVE;autosave=1;
    }
    if(group==28&&variant==4&&!(threed_flags&TF_MONDO)&&
       mag(x-MONDO_X)<24&&mag(y-MONDO_Y)<24){
        threed_say(TT_MONDO,TH_MONDO_FIGHT);return;
    }
    if(group==6&&variant==4&&!(threed_flags&TF_MELODY2)&&
       mag(x-3096)<36&&mag(y-8192)<36){
        sanctuary_lilliput();return;
    }
    if(group==3&&variant==0&&(threed_flags&TF_THREED)&&!(threed_flags&TF_TENT)&&
       mag(x-TENT_MOUTH_X)<28&&y>=9636&&y<=9672){
        threed_say(TT_TENT_ROAR,TH_TENT_FIGHT);return;
    }
    threed_patrol(14);
}

static COLD void threed_event(int event){
    switch(event){
    case TH_MONDO_FIGHT:boss=8;fight(21);break;
    case TH_POOCHY_ASK:
        if(!answer)threed_say(TT_POOCHY_PAID1,TH_POOCHY_PAID2);
        break;
    case TH_POOCHY_PAID2:
        if(cash>=10000)cash-=10000;
        threed_flags|=TF_PAID;
        if(story<BUS_READY)story=BUS_READY;
        autosave=1;say(threed_str(TT_POOCHY_PAID2));break;
    case TH_BUS_ASK:
        if(!answer)threed_say(TT_BUS_YES,TH_BUS_GO);
        else say(threed_str(TT_BUS_NO));
        break;
    case TH_BUS_GO:
        scene_change();raster_end();bike_park();
        x=6240;y=10196;dir=2;location=LAND_THREED;
        mode=WALK;restore=1;++serial;clear();trail_reset();
        act(BUS_RIDE);break;
    case TH_BUS_BACK_ASK:
        if(!answer)threed_say(TT_BUS_YES,TH_BUS_BACK_GO);
        else say(threed_str(TT_BUS_NO));
        break;
    case TH_BUS_BACK_GO:
        location=LAND_TWOSON;dir=4;land(2224,6600);break;
    case TH_HOTEL_ASK:
        if(answer){say(threed_str(TT_HOTEL_NO));break;}
        if(cash<60){say(threed_str(TT_HOTEL_SHORT));break;}
        cash-=60;threed_flags|=TF_HOTEL;autosave=1;
        threed_say(TT_HOTEL_SLEEP,TH_HOTEL_WAKE);break;
    case TH_HOTEL_WAKE:
        hp=maxhp();pp=10;paula_heal();autosave=1;
        say(threed_str(TT_HOTEL_WAKE));break;
    case TH_TENT_FIGHT:boss=9;fight(24);break;
    }
}

static void threed_step(void){
    int t=++action_tick;
    if(performance==BUS_RIDE){
        x=6240+t*4;y=10196;
        if(t>=72){
            act(0);
            threed_flags|=TF_THREED;
            if(story<THREED_TOWN)story=THREED_TOWN;
            location=LAND_THREED;dir=4;
            land(5536,9008);
        }
    }
}

static COLD void threed_result(void){
    int which=boss;
    if(!hp&&(!paula_in_party()||!paula_hp)){
        hp=maxhp();pp=10;paula_heal();
        if(story>=THREED_TOWN)land(5536,9008);
        else if(story>=CHAOS_DEBT)land(1408,6560);
        else land(3752,8144);
        return;
    }
    land(x,y);
    if(which==8){
        threed_flags|=TF_MONDO;
        if(story<MONDO_CLEAR)story=MONDO_CLEAR;
        autosave=1;
    }else if(which==9){
        threed_flags|=TF_TENT;
        if(story<THREED_TENT_CLEAR)story=THREED_TENT_CLEAR;
        autosave=1;
    }
}

static COLD int threed_goal(void){
    if(story<LILLIPUT_CAVE)return 0;
    if(story==LILLIPUT_CAVE){
        location=LAND_TWOSON;
        if(group==28&&variant==4){dir=0;land(3984,1144);}
        else{dir=2;land(4184,7712);}
    }else if(story==MONDO_CLEAR){
        location=LAND_TWOSON;
        if(group==6&&variant==4){dir=4;land(3096,8168);}
        else{dir=0;land(3984,1144);}
    }else if(story==CHAOS_DEBT){
        location=LAND_TWOSON;
        if(group==21&&x>=7900){dir=0;land(7584,7648);}
        else if(group==21||group==22){dir=0;land(8080,7528);}
        else{dir=0;land(2224,6552);}
    }else if(story==BUS_READY){
        location=LAND_TWOSON;dir=0;land(2224,6600);
    }else if(story==THREED_TOWN){
        location=LAND_THREED;
        if(group==3){dir=0;land(5408,9680);}
        else{dir=4;land(5536,9008);}
    }else{
        location=LAND_THREED;
        if(!(threed_flags&TF_HONEY)){dir=0;land(5408,9624);}
        else{story=JEFF_CRASH;dir=0;land(5960,8600);}
    }
    return 1;
}

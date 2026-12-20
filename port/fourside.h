/* Dusty Dunes Desert, Gold Mine, Fourside, Topolla Theater, Department Store
 * blackout, Neon Moonside and Monotoli Building 48F.
 * Persistent progress occupies 0x5f0024 (fourside_flags), preserving every
 * v0.5-v0.12 save byte and strict 256-byte .bhs compatibility. */
#pragma once
#include "fourside_data.h"

enum {
    FF_DIGGER=1, FF_DIAMOND=2, FF_TOPOLLA=4, FF_PAULA_LOST=8,
    FF_SPOOK=16, FF_MOONSIDE=32, FF_CLUMSY=64, FF_RESCUED=128
};
enum {
    FA_DIGGER_FIGHT=210, FA_FAKE_ASK, FA_PAULA_GONE, FA_SPOOK_FIGHT,
    FA_MOONSIDE_WARP, FA_MANI_FIGHT, FA_CLUMSY_FIGHT, FA_PAULA_REJOIN
};

static int fourside_met;

static void fourside_reset(void){
    fourside_flags=0;fourside_met=0;
}
static COLD void fourside_start(void){
    story=DESERT_MINE;location=LAND_DUSTY_DUNES_DESERT;
    x=1280;y=10008;dir=2;
    xp=28000;cash=1600;victories=26;
    has_map=bat=1;goods=8;hp=maxhp();pp=10;
    twoson_seen=7;twoson_nights=2;twoson_apple=2;twoson_phone=1;
    paula_flags=PF_EVERDRED|PF_ERASER|PF_STATUE|PF_BADGE|
                PF_POKEY|PF_KEY|PF_JOINED|PF_WAD;
    paula_extra=PE_HQ_GUARD|PE_DAD_HOME|PE_PHONE_RING;
    paula_xp=24500;paula_hp=paula_maxhp();paula_pp=paula_maxpp();
    threed_flags=TF_MONDO|TF_MELODY2|TF_LUCKY|TF_PAID|TF_THREED|TF_TENT|TF_HONEY;
    saturn_flags=SF_JEFF|SF_PASSWORD|SF_FALLS|SF_BELCH|SF_SPROUT|SF_MELODY3;
    jeff_xp=19500;jeff_hp=jeff_maxhp();jeff_rockets=jeff_max_rockets();
    fourside_flags=0;fourside_met=0;
}
static void fourside_load(void){
    fourside_flags=B(0x5f0024);
}
static void fourside_save(void){
    if(fourside_flags)B(0x5f0024)=fourside_flags;
}
static int fourside_asks(int event){
    return event==FA_FAKE_ASK;
}
static COLD void fourside_say(unsigned id,int next){
    pending=next;say(fourside_str(id));
}

/* Draw a pose from fourside.bin at world (wx, wy). Cache tag 0x1000..0x10ff. */
static __attribute__((noinline)) void fourside_pose(unsigned id,int wx,int wy){
    int px=wx-camx,py=wy-camy;
    if(px < -48||px>304||py < -48||py>288)return;
    while(id&&count<64){
        const CastPose *s=FOURSIDE_POSES+id;
        int tile=128+count*16;
        sprite_field_palette(s->pal);
        u16 key=0x1000u|id;
        if(CACHE[count]!=key){
            const u32 *source=(const u32 *)(FOURSIDE_BASE+s->offset);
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
static void fourside_actor(unsigned who,int wx,int wy,int facing,int phase){
    unsigned idx=who*8u+((unsigned)(facing&6)|(unsigned)(phase&1));
    fourside_pose(fourside_actor_poses[idx],wx,wy);
}

static int fourside_visible(int n){
    if(story<DESERT_MINE)return 1;
    if(n==833&&(fourside_flags&FF_DIGGER))return 0;
    if((n==1406||n==1395)&&(fourside_flags&FF_MOONSIDE))return 0;
    if(n==883&&(fourside_flags&FF_CLUMSY))return 0;
    if(n==873&&(!(fourside_flags&FF_PAULA_LOST)||(fourside_flags&FF_RESCUED)))return 0;
    return 1;
}

static int fourside_patrol(int reach){
    if(story<DESERT_MINE)return 0;
    int phase=(frames>>1)&63;
    int drift=(phase<32?phase:63-phase)-16;
    if(group==8&&variant==0&&!(fourside_met&1)){
        int a=1400+drift,b=10008;
        if(!reach)fourside_actor(0,a,b,phase>=32?6:2,frames>>3);
        else if(mag(x-a)+mag(y-b)<reach){fourside_met|=1;fight(31);return 1;}
    }
    if(group==20&&variant==1&&(fourside_flags&FF_PAULA_LOST)&&!(fourside_flags&FF_SPOOK)&&!(fourside_met&2)){
        int a=4480+drift,b=6240;
        if(!reach)fourside_actor(1,a,b,phase>=32?6:2,frames>>3);
        else if(mag(x-a)+mag(y-b)<reach){fourside_met|=2;fight(33);return 1;}
    }
    if(group==4&&variant==1&&!(fourside_flags&FF_MOONSIDE)&&!(fourside_met&4)){
        int a=7520+drift,b=4480;
        if(!reach)fourside_actor(2,a,b,phase>=32?6:2,frames>>3);
        else if(mag(x-a)+mag(y-b)<reach){fourside_met|=4;fight(35);return 1;}
    }
    return 0;
}

static void fourside_cast(void){
    if(story<DESERT_MINE)return;
    if(group==8&&variant==0)
        fourside_pose(FS_POSE_GEORGE,GEORGE_X,GEORGE_Y);
    if(group==17&&variant==4&&!(fourside_flags&FF_SPOOK))
        fourside_pose(FS_POSE_SPOOK,SPOOK_X,SPOOK_Y);
    if(group==10&&variant==0&&(fourside_flags&FF_CLUMSY))
        fourside_pose(FS_POSE_LUCKY,5928,5992);
    if(group==14&&variant==4)
        fourside_pose(FS_POSE_MONOTOLI,MONOTOLI_X,MONOTOLI_Y);
    fourside_patrol(0);
}

static int fourside_door(const AtlasDoor *d){
    if(story<DESERT_MINE)return 0;
    /* Entering Fourside Dept. Store top floor triggers the blackout & Paula's abduction. */
    if(d->x==4368&&d->y==6240&&story>=DEPT_BLACKOUT&&!(fourside_flags&FF_PAULA_LOST)){
        fourside_flags|=FF_PAULA_LOST;autosave=1;
        dir=6;land(6104,5096);
        say("The lights went out! Someone grabbed Paula in the dark!");
        return 1;
    }
    /* Monotoli's 48F double doors are blocked by Clumsy Robot until defeated. */
    if(d->x==5896&&d->y==5992&&!(fourside_flags&FF_CLUMSY)){
        fourside_say(FT_CLUMSY_PRE,FA_CLUMSY_FIGHT);return 1;
    }
    return 0;
}

static COLD int fourside_check(int dx,int dy){
    if(story<DESERT_MINE)return 0;
    int tx=x+dx,ty=y+dy;
    if(group==8&&variant==0&&mag(tx-GEORGE_X)+mag(ty-GEORGE_Y)<40){
        if(fourside_flags&FF_DIGGER){
            if(!(fourside_flags&FF_DIAMOND)){
                fourside_flags|=FF_DIAMOND;
                if(story<FOURSIDE_TOPOLLA)story=FOURSIDE_TOPOLLA;
                autosave=1;
            }
            say(fourside_str(FT_GEORGE_DIAMOND));
        }else say("Gerardo is stuck in the Gold Mine behind five big moles!");
        return 1;
    }
    if(group==17&&variant==4&&!(fourside_flags&FF_SPOOK)&&mag(tx-SPOOK_X)+mag(ty-SPOOK_Y)<56){
        if(!(fourside_flags&FF_PAULA_LOST)){
            fourside_flags|=FF_PAULA_LOST;autosave=1;
        }
        fourside_say(FT_SPOOK_PRE,FA_SPOOK_FIGHT);return 1;
    }
    if(group==10&&variant==0&&(fourside_flags&FF_CLUMSY)&&mag(tx-5928)+mag(ty-5992)<36){
        say(fourside_str(FT_RUNAWAY_HELP));return 1;
    }
    if(group==14&&variant==4&&(fourside_flags&FF_PAULA_LOST)&&!(fourside_flags&FF_RESCUED)&&
       mag(tx-PAULA48_X)+mag(ty-PAULA48_Y)<24){
        fourside_say(FT_PAULA_48F,FA_PAULA_REJOIN);return 1;
    }
    if(group==14&&variant==4&&mag(tx-MONOTOLI_X)+mag(ty-MONOTOLI_Y)<20){
        say(fourside_str((fourside_flags&FF_RESCUED)?FT_MONOTOLI_SUMMERS:FT_MONOTOLI_48F));
        return 1;
    }
    return fourside_patrol(28);
}

static COLD int fourside_talk(int n){
    if(story<DESERT_MINE)return 0;
    /* These two lifts have operators but no through door in the atlas. */
    if(n==931&&story==DEPT_BLACKOUT){dir=6;land(4696,6240);return 1;}
    if(n==856&&story==MONOTOLI_TOWER){dir=6;land(6080,5992);return 1;}
    if(n==830){say(fourside_str(FT_GERARDO_MINE));return 1;}
    if(n==833&&!(fourside_flags&FF_DIGGER)){
        fourside_say(FT_DIGGER_PRE,FA_DIGGER_FIGHT);return 1;
    }
    if(n==839){
        if(fourside_flags&FF_TOPOLLA){say(fourside_str(FT_FAKE_PAID));return 1;}
        if(fourside_flags&FF_DIAMOND){
            fourside_say(FT_FAKE_ASK,FA_FAKE_ASK);return 1;
        }
        say(fourside_str(FT_FAKE_ASK));return 1;
    }
    if(n==843){say(fourside_str(FT_LUCKY_TOPOLLA));return 1;}
    if(n==903){
        if(story>=MOONSIDE_ENTER&&!(fourside_flags&FF_MOONSIDE)){
            fourside_say(FT_CAFE_COUNTER,FA_MOONSIDE_WARP);return 1;
        }
        say(fourside_str(FT_CAFE_COUNTER));return 1;
    }
    if(n==1379){say(fourside_str(FT_MOONSIDE_WELCOME));return 1;}
    if(n==1390){
        party_full_heal();autosave=1;
        say(fourside_str(FT_MOONSIDE_HEAL));return 1;
    }
    if((n==1406||n==1395)&&!(fourside_flags&FF_MOONSIDE)){
        fourside_say(FT_MOONSIDE_FAKE,FA_MANI_FIGHT);return 1;
    }
    if(n==905){say(fourside_str(FT_MANI_BROKEN));return 1;}
    if(n==883&&!(fourside_flags&FF_CLUMSY)){
        fourside_say(FT_CLUMSY_PRE,FA_CLUMSY_FIGHT);return 1;
    }
    if(n==873&&(fourside_flags&FF_PAULA_LOST)&&!(fourside_flags&FF_RESCUED)){
        fourside_say(FT_PAULA_48F,FA_PAULA_REJOIN);return 1;
    }
    return 0;
}

static void fourside_events(void){
    if(story<DESERT_MINE)return;
    if(group==17&&variant==4&&!(fourside_flags&FF_SPOOK)&&
       mag(x-SPOOK_X)<40&&mag(y-SPOOK_Y)<40){
        if(!(fourside_flags&FF_PAULA_LOST)){fourside_flags|=FF_PAULA_LOST;autosave=1;}
        fourside_say(FT_SPOOK_PRE,FA_SPOOK_FIGHT);return;
    }
    if(group==4&&variant==1&&!(fourside_flags&FF_MOONSIDE)&&
       mag(x-MANI_X)<24&&mag(y-MANI_Y)<28){
        fourside_say(FT_MOONSIDE_FAKE,FA_MANI_FIGHT);return;
    }
    fourside_patrol(14);
}

static COLD void fourside_event(int event){
    switch(event){
    case FA_DIGGER_FIGHT:boss=12;fight(32);break;
    case FA_FAKE_ASK:
        if(!answer){
            fourside_flags|=FF_TOPOLLA;
            if(story<DEPT_BLACKOUT)story=DEPT_BLACKOUT;
            autosave=1;say(fourside_str(FT_FAKE_PAID));
        }else say("Come back when you have a million bucks!");
        break;
    case FA_SPOOK_FIGHT:boss=13;fight(34);break;
    case FA_MOONSIDE_WARP:
        dir=4;land(7288,3792);
        say(fourside_str(FT_MOONSIDE_WELCOME));
        break;
    case FA_MANI_FIGHT:boss=14;fight(36);break;
    case FA_CLUMSY_FIGHT:boss=15;fight(37);break;
    case FA_PAULA_REJOIN:
        fourside_flags|=FF_RESCUED;
        if(story<FOURSIDE_CLEAR)story=FOURSIDE_CLEAR;
        party_full_heal();trail_reset();autosave=1;
        say(fourside_str(FT_MONOTOLI_SUMMERS));
        break;
    }
}

static COLD void fourside_result(void){
    int which=boss;
    if(!hp&&(!paula_in_party()||!paula_hp)&&(!jeff_in_party()||!jeff_hp)){
        party_full_heal();
        if(story>=FOURSIDE_TOPOLLA){location=LAND_FOURSIDE;land(3040,4040);}
        else{location=LAND_DUSTY_DUNES_DESERT;land(1280,10008);}
        return;
    }
    if(which==14){
        fourside_flags|=FF_MOONSIDE;
        if(story<MONOTOLI_TOWER)story=MONOTOLI_TOWER;
        party_full_heal();
        location=LAND_FOURSIDE;dir=2;land(4768,5024);
        say(fourside_str(FT_MANI_BROKEN));
        return;
    }
    land(x,y);
    if(which==12){
        fourside_flags|=FF_DIGGER;
        if(story<DESERT_DIAMOND)story=DESERT_DIAMOND;
        autosave=1;say("The Guardian Digger fell! Meet George Montague on the desert road.");
    }else if(which==13){
        fourside_flags|=FF_SPOOK;
        if(story<MOONSIDE_ENTER)story=MOONSIDE_ENTER;
        autosave=1;say(fourside_str(FT_SPOOK_POST));
    }else if(which==15){
        fourside_flags|=FF_CLUMSY;
        if(story<MONOTOLI_RESCUE)story=MONOTOLI_RESCUE;
        autosave=1;say("The Runaway Five pulled Clumsy Robot's plug! Enter Monotoli's office!");
    }
}

static COLD int fourside_goal(void){
    if(story<DESERT_MINE)return 0;
    if(story==DESERT_MINE){
        location=LAND_DUSTY_DUNES_DESERT;
        if(group==30&&variant==0){dir=0;land(6552,6616);}
        else{dir=0;land(3664,9648);}
    }else if(story==DESERT_DIAMOND){
        location=LAND_DUSTY_DUNES_DESERT;dir=0;land(5000,10024);
    }else if(story==FOURSIDE_TOPOLLA){
        location=LAND_FOURSIDE;
        if(group==23&&variant==2){dir=0;land(4464,4960);}
        else{dir=0;land(3008,4608);}
    }else if(story==DEPT_BLACKOUT){
        location=LAND_FOURSIDE;
        if(group==17&&variant==4){dir=6;land(6024,5096);}
        else if(group==20&&variant==1){dir=6;land(4384,6240);}
        else{dir=0;land(3608,4296);}
    }else if(story==MOONSIDE_ENTER){
        location=LAND_FOURSIDE;
        if(group==4&&variant==1){dir=0;land(7624,4736);}
        else if(group==19&&variant==3){dir=0;land(5456,6616);}
        else{dir=0;land(2592,3872);}
    }else if(story==MONOTOLI_TOWER){
        location=LAND_FOURSIDE;
        if(group==16&&variant==0){dir=6;land(6024,5992);}
        else if(group==10&&variant==0){dir=6;land(6024,5992);}
        else{dir=0;land(3456,4128);}
    }else if(story==MONOTOLI_RESCUE){
        location=LAND_FOURSIDE;
        if(group==14&&variant==4){dir=0;land(5560,6032);}
        else{dir=6;land(5912,5992);}
    }else{
        story=WINTERS_LAB;location=LAND_WINTERS;dir=4;land(496,2312);
    }
    return 1;
}

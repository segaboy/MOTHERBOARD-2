/* Magicant (Flying Man & Ness's Nightmare), The Cliff That Time Forgot
 * (Dr. Andonuts & Phase Distorter Mark II), the Giygas Finale (Paula's
 * 4-Prayer Climax!) and Onett Homecoming + Ending Credits.
 * Persistent progress occupies 0x5f002c (finale_flags), preserving every
 * v0.5-v0.16 save byte and 256-byte .bhs. */
#pragma once
#include "finale_data.h"

enum {
    FN_FLYING=1, FN_NIGHTMARE=2, FN_WARP=4, FN_GIYGAS=8, FN_ENDING=16
};
enum {
    FN_EV_NIGHTMARE_FIGHT=270, FN_EV_DISTORTER_ASK, FN_EV_ENDING_ROLL
};

static COLD void finale_reset(void){finale_flags=0;}
static COLD void finale_start(void){
    lumine_start();
    story=MAGICANT_REALM;location=LAND_ONETT;
    x=6016;y=4536;dir=0;
    victories=38;cash=35000;
    lumine_flags=0x3f;
    finale_flags=0;
}
static COLD void finale_load(void){finale_flags=B(0x5f002c);}
static COLD void finale_save(void){
    if(finale_flags)B(0x5f002c)=finale_flags;
}
static COLD int finale_asks(int event){
    return event==FN_EV_DISTORTER_ASK;
}
static COLD void finale_say(unsigned id,int next){
    pending=next;say(finale_str(id));
}

/* Draw a pose from finale.bin at world (wx, wy). Cache tag 0x3c00..0x3cff. */
static void finale_pose(unsigned id,int wx,int wy){
    chapter_pose(FINALE_POSES,FINALE_BASE,0x3c00,id,wx-camx,wy-camy);
}

static COLD void finale_cast(void){
    if(story<MAGICANT_REALM)return;
    if(group==5&&variant==0&&!(finale_flags&FN_NIGHTMARE))
        finale_pose(FN_POSE_NIGHTMARE,5544,4240);
    if(group==9&&variant==2){
        finale_pose(FN_POSE_ANDONUTS,5760,176);
        finale_pose(FN_POSE_APPLE,5952,248);
        finale_pose(FN_POSE_DISTORTER,6064,272);
    }
}

static COLD int finale_check(int dx,int dy){
    if(story<MAGICANT_REALM)return 0;
    int tx=x+dx,ty=y+dy;
    if(group==9&&variant==2){
        if(mag(tx-5760)+mag(ty-176)<44){
            finale_flags|=FN_WARP;
            if(story<GIYGAS_LAIR)story=GIYGAS_LAIR;
            autosave=1;
            say(finale_str(FT_ANDONUTS_PAST));return 1;
        }
        if(mag(tx-5952)+mag(ty-248)<40){
            say(finale_str(FT_APPLE_PAST));return 1;
        }
        if(mag(tx-6064)+mag(ty-272)<48){
            if(!(finale_flags&FN_WARP)){
                say("Speak with Dr. Andonuts before boarding the Phase Distorter!");
                return 1;
            }
            if(finale_flags&FN_GIYGAS){
                say("The Phase Distorter hums softly. Giygas is gone forever.");
                return 1;
            }
            pending=FN_EV_DISTORTER_ASK;
            say("Board the Phase Distorter Mark II and face Giygas in the past?");
            return 1;
        }
    }
    return 0;
}

static COLD char *str_put(char *dst,char *end,const char *s);
static COLD int finale_talk(int n){
    if(story<MAGICANT_REALM)return 0;
    if(n==1322){say(finale_str(FT_MAGICANT_HI));return 1;}
    if(n==1335){
        party_full_heal();autosave=1;
        say("Hey me! I found my cap\nthat you lost! Courage\nfills your heart!\nHP & PP fully restored!");
        return 1;
    }
    if(n>=1313&&n<=1317){
        finale_flags|=FN_FLYING;autosave=1;
        say(finale_str(FT_FLYING_MAN));return 1;
    }
    if(n==1340&&!(finale_flags&FN_NIGHTMARE)){
        finale_say(FT_SEA_OF_EDEN,FN_EV_NIGHTMARE_FIGHT);return 1;
    }
    if(n==14&&story>=ENDING_HOME){
        finale_flags|=FN_ENDING;
        story=EARTHBOUND_END;
        party_full_heal();autosave=1;
        pending=FN_EV_ENDING_ROLL;
        static char home_msg[128];
        char *p=home_msg,*end=home_msg+sizeof(home_msg)-1;*p=0;
        p=str_put(p,end,"Welcome home, ");p=str_put(p,end,setup_name(0));
        p=str_put(p,end,"! You, ");p=str_put(p,end,setup_name(1));
        p=str_put(p,end,", ");p=str_put(p,end,setup_name(2));
        p=str_put(p,end," and ");p=str_put(p,end,setup_name(3));
        str_put(p,end," saved the whole world!");
        say(home_msg);
        return 1;
    }
    return 0;
}

static COLD void finale_credits(void){
    /* The US staff roll command at $C756ED starts song $5F. */
    staff_roll=1;
    static char cred[256];
    char *p=cred,*end=cred+sizeof(cred)-1;*p=0;
    p=str_put(p,end,"GIYGAS IS DEFEATED!\nPeace returns to Onett, Twoson, Threed, Fourside, Summers, Dalaam & Scaraba!\n\nCHOSEN FOUR:\n");
    p=str_put(p,end,setup_name(0));p=str_put(p,end,", ");
    p=str_put(p,end,setup_name(1));p=str_put(p,end,", ");
    p=str_put(p,end,setup_name(2));p=str_put(p,end," & ");
    p=str_put(p,end,setup_name(3));
    str_put(p,end,".\nAll 8 Sound Stone Melodies Complete.\n\nMOTHERBOARD 2  v1.2.0\nSega Genesis x TurboGrafx-16\n\n      THE END ... ?");
    say(cred);
}

static COLD void finale_event(int event){
    switch(event){
    case FN_EV_NIGHTMARE_FIGHT:boss=24;fight(53);break;
    case FN_EV_DISTORTER_ASK:
        if(!answer){boss=25;fight(54);}
        else say("Take a breath and check the Phase Distorter when ready.");
        break;
    case FN_EV_ENDING_ROLL:finale_credits();break;
    }
}

static COLD void finale_result(void){
    int which=boss;
    if(!hp&&(!paula_in_party()||!paula_hp)&&(!jeff_in_party()||!jeff_hp)&&(!poo_in_party()||!poo_hp)){
        party_full_heal();
        if(story>=PAST_PREP){location=LAND_LOST_UNDERWORLD;land(6032,272);}
        else{location=LAND_ONETT;land(6016,4536);}
        return;
    }
    if(which==24){
        finale_flags|=FN_NIGHTMARE;
        story=PAST_PREP;
        party_full_heal();
        location=LAND_LOST_UNDERWORLD;dir=0;land(1976,2648);
        say("The Eight Sanctuaries awaken within Ness! Max HP +40! All four heroes reunite!");
        return;
    }
    if(which==25){
        finale_flags|=FN_GIYGAS;
        story=ENDING_HOME;
        party_full_heal();
        location=LAND_DOWNSTAIRS;dir=0;land(7584,360);
        say("The dark power fades into light! You return home to Onett. Talk to Mom!");
        return;
    }
    land(x,y);
}

static COLD int finale_goal(void){
    if(story<MAGICANT_REALM)return 0;
    if(story==MAGICANT_REALM){
        location=LAND_ONETT;
        if(finale_flags&FN_FLYING){dir=0;land(5544,4280);}
        else if(group==5&&variant==2){dir=0;land(8040,8152);}
        else{dir=0;land(5256,4208);}
    }else if(story==PAST_PREP){
        location=LAND_LOST_UNDERWORLD;
        if(group==9&&variant==2){dir=6;land(5800,176);}
        else{dir=0;land(1976,2648);}
    }else if(story==GIYGAS_LAIR){
        location=LAND_LOST_UNDERWORLD;dir=2;land(6032,272);
    }else{
        location=LAND_DOWNSTAIRS;dir=0;land(7584,360);
    }
    return 1;
}

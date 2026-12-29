/* Onett Arcade, Sharks (Pogo Punk), Frank Fly, Frankystein Mark II, and
 * Mayor B.H. Pirkle (Key to the Shack) leading into Giant Step.
 * Persistent state occupies 0x5f002d (sharks_flags), keeping every existing
 * story ID (0..83) and v0.5-v1.1 save 100% compatible. */
#pragma once

enum {
    SH_GUARD=1, SH_FRANK=2, SH_ROBOT=4, SH_KEY=8, SH_UNLOCK=16, SH_ACTIVE=32
};
enum {
    SH_EV_SHARK_FIGHT=280, SH_EV_FRANK_FIGHT, SH_EV_ROBOT_FIGHT,
    SH_EV_FRANK_REST, SH_EV_MAYOR_ASK
};

static COLD void sharks_reset(void){sharks_flags=0;}
/* The dedicated Giant Step launcher starts after the arcade quest. */
static COLD void sharks_activate(void){
    if(story==TOWN_MAP&&INFO(48)!=3)sharks_flags|=SH_ACTIVE;
}
static COLD void sharks_start(void){
    story=TOWN_MAP;location=LAND_ONETT;
    x=1568;y=1824;dir=0;
    has_map=1;bat=1;xp=240;cash=120;victories=5;goods=5;
    hp=maxhp();pp=10;
    sharks_flags=SH_ACTIVE;
}
static COLD void sharks_load(void){sharks_flags=B(0x5f002d);sharks_activate();}
static COLD void sharks_save(void){
    if(sharks_flags)B(0x5f002d)=sharks_flags;
}
static COLD int sharks_asks(int event){
    return event==SH_EV_FRANK_REST||event==SH_EV_MAYOR_ASK;
}
static COLD const char *sharks_goal_text(void){
    if(story!=TOWN_MAP||!(sharks_flags&SH_ACTIVE)||(sharks_flags&SH_UNLOCK))return 0;
    if(!(sharks_flags&SH_GUARD))return "Beat Sharks at the Arcade";
    if(!(sharks_flags&SH_FRANK))return "Face Frank behind Arcade";
    if(!(sharks_flags&SH_ROBOT))return "Face Frankystein Mark II";
    if(!(sharks_flags&SH_KEY))return "Get Shack Key from Mayor";
    return "Unlock Giant Step Shack";
}
static COLD int sharks_door(const AtlasDoor *d){
    if(story!=TOWN_MAP||!(sharks_flags&SH_ACTIVE))return 0;
    if(d->tx==giant_gates[0].tx&&d->ty==giant_gates[0].ty){
        if(!(sharks_flags&SH_KEY)){
            say("The shack is locked! Defeat Frank and ask Mayor Pirkle at City Hall.");
            return 1;
        }
        if(!(sharks_flags&SH_UNLOCK)){
            sharks_flags|=SH_UNLOCK;autosave=1;
            say("Ness unlocked the door with the Key to the Shack!");
            return 1;
        }
    }
    return 0;
}
static COLD int sharks_talk(int n){
    if(story<TOWN_MAP||story>=GIANT_SONG)return 0;
    if(n==142||n==143||n==1||n==2||n==3){
        if(!(sharks_flags&SH_GUARD)){
            finale_say(FT_SHARK_YARD,SH_EV_SHARK_FIGHT);return 1;
        }
        say((sharks_flags&SH_ROBOT)
            ?"Whoa... you beat Frank AND Frankystein Mark II! We're going straight!"
            :"Frank's waiting behind the arcade if you think you're tough!");
        return 1;
    }
    if(n==146){
        if((sharks_flags&SH_ACTIVE)&&!(sharks_flags&SH_GUARD)){
            say("Take on the Sharks inside the arcade first.");return 1;
        }
        if(!(sharks_flags&SH_FRANK)){
            finale_say(FT_FRANK_PRE,SH_EV_FRANK_FIGHT);return 1;
        }
        if(!(sharks_flags&SH_ROBOT)){
            finale_say(FT_FRANK_ROBOT,SH_EV_ROBOT_FIGHT);return 1;
        }
        finale_say(FT_FRANK_REST,SH_EV_FRANK_REST);return 1;
    }
    if(n==202){
        if((sharks_flags&SH_FRANK)&&!(sharks_flags&SH_ROBOT)){
            finale_say(FT_FRANK_ROBOT,SH_EV_ROBOT_FIGHT);return 1;
        }
        say((sharks_flags&SH_ROBOT)
            ?"Frankystein Mark II is smoking quietly after your victory."
            :"Frankystein Mark II stands ready beside Frank. Talk to Frank first!");
        return 1;
    }
    if(n==86){
        if(!(sharks_flags&SH_ROBOT)){
            say(finale_str(FT_MAYOR_BUSY));return 1;
        }
        if(!(sharks_flags&SH_KEY)){
            finale_say(FT_MAYOR_OFFER,SH_EV_MAYOR_ASK);return 1;
        }
        say("Take the Key to the Shack north past the library! Good luck, Ness!");
        return 1;
    }
    if(n==128&&(sharks_flags&SH_ACTIVE)&&!(sharks_flags&SH_KEY)){
        say(finale_str(FT_SHACK_LOCK));return 1;
    }
    return 0;
}
static COLD void sharks_event(int event){
    switch(event){
    case SH_EV_SHARK_FIGHT:boss=26;fight(9);break;
    case SH_EV_FRANK_FIGHT:boss=27;fight(7);break;
    case SH_EV_ROBOT_FIGHT:boss=28;fight(8);break;
    case SH_EV_FRANK_REST:
        if(!answer){party_full_heal();autosave=1;say("Ness rested and recovered full HP and PP!");}
        else say("Take care out there, Ness!");
        break;
    case SH_EV_MAYOR_ASK:
        if(!answer){
            sharks_flags|=SH_KEY;autosave=1;
            say(finale_str(FT_MAYOR_KEY));
        }else say(finale_str(FT_MAYOR_NO));
        break;
    }
}
static COLD void sharks_result(void){
    int which=boss;
    if(!hp){
        party_full_heal();
        location=LAND_ONETT;dir=0;land(1568,1824);
        return;
    }
    land(x,y);
    if(which==26){
        sharks_flags|=SH_GUARD;autosave=1;
        say("The Shark steps aside! Frank is waiting behind the arcade.");
    }else if(which==27){
        sharks_flags|=SH_FRANK;autosave=1;
        finale_say(FT_FRANK_ROBOT,SH_EV_ROBOT_FIGHT);
    }else if(which==28){
        sharks_flags|=SH_ROBOT;autosave=1;
        say(finale_str(FT_FRANK_POST));
    }
}
static COLD int sharks_goal(void){
    if(story!=TOWN_MAP||!(sharks_flags&SH_ACTIVE)||(sharks_flags&SH_UNLOCK))return 0;
    location=LAND_ONETT;
    if(!(sharks_flags&SH_GUARD)){dir=0;land(1568,1816);}
    else if(!(sharks_flags&SH_ROBOT)){dir=0;land(1616,1640);}
    else if(!(sharks_flags&SH_KEY)){
        if(group==15&&y<320){dir=0;land(7872,224);}
        else if(group==15&&y>=768){dir=6;land(7712,872);}
        else if(group==15&&y>=512){dir=6;land(7704,616);}
        else{dir=0;land(1656,1344);}
    }else{dir=0;land(1456,592);}
    return 1;
}

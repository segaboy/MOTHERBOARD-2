/* Burglin Park, Peaceful Rest Valley, Happy-Happy Village and Paula's rescue.
 * Persistent progress occupies six previously unused save bytes at 0x5f00e8..ed,
 * preserving v0.5-v0.9 saves and the opening names at 0x5f00f0. */
#pragma once
#include "paula_data.h"

enum {
    PF_EVERDRED=1, PF_ERASER=2, PF_STATUE=4, PF_BADGE=8,
    PF_POKEY=16, PF_KEY=32, PF_JOINED=64, PF_WAD=128
};
enum { PE_HQ_GUARD=1, PE_DAD_HOME=2, PE_PHONE_RING=4 };
enum {
    PL_EVERDRED_FIGHT=120, PL_ERASER_GET, PL_STATUE_GONE, PL_BADGE_GET,
    PL_POKEY_FIGHT, PL_HQ_FIGHT, PL_CARP_ASK, PL_CARP_FIGHT,
    PL_KEY_GET, PL_PAULA_KEY_ASK, PL_PAULA_USE, PL_PAULA_FREE,
    PL_PAULA_JOIN, PL_WAD_GET
};

static int paula_hp,paula_pp,paula_xp,paula_extra,paula_met;
static int actor_turn,battle_turn_no;

static int paula_in_party(void){return (paula_flags&PF_JOINED)!=0&&(fourside_flags&136)!=8&&story!=MAGICANT_REALM;}
static int paula_level(void){
    int v=1;
    while(v<20&&(unsigned)paula_xp>=xp_table[v])++v;
    return v;
}
static int paula_maxhp(void){return 20+paula_level()*5;}
static int paula_maxpp(void){return 10+paula_level()*3;}
static void paula_heal(void){if(paula_in_party()){paula_hp=paula_maxhp();paula_pp=paula_maxpp();}}

static void paula_reset(void){
    paula_flags=0;paula_hp=0;paula_pp=0;paula_xp=0;paula_extra=0;paula_met=0;
    actor_turn=0;battle_turn_no=0;
}
static COLD void paula_start(void){
    story=PARK_CALL;location=LAND_TWOSON;
    x=1360;y=6928;dir=0;
    xp=2400;cash=350;victories=12;
    has_map=bat=1;goods=6;hp=maxhp();
    twoson_seen=7;twoson_nights=2;twoson_apple=2;twoson_phone=1;
}
static void paula_load(void){
    paula_flags=B(0x5f00e8);
    paula_hp=B(0x5f00e9);
    paula_pp=B(0x5f00ea);
    paula_xp=((unsigned)B(0x5f00eb)<<8)|B(0x5f00ec);
    paula_extra=B(0x5f00ed);
    if(paula_in_party()){
        if(paula_hp>paula_maxhp())paula_hp=paula_maxhp();
        if(paula_pp>paula_maxpp())paula_pp=paula_maxpp();
    }
}
static void paula_save(void){
    B(0x5f00e8)=paula_flags;
    B(0x5f00e9)=paula_hp;
    B(0x5f00ea)=paula_pp;
    B(0x5f00eb)=paula_xp>>8;
    B(0x5f00ec)=paula_xp;
    B(0x5f00ed)=paula_extra;
}
static int paula_asks(int event){
    return event==PL_CARP_ASK||event==PL_PAULA_KEY_ASK;
}
static void paula_say(unsigned id,int next){
    pending=next;say(paula_str(id));
}

/* Draw a pose from paula.bin at world (wx, wy). Cache tag 0x5000..0x507f. */
static __attribute__((noinline)) void paula_pose(unsigned id,int wx,int wy){
    int px=wx-camx,py=wy-camy;
    if(count>=64||px < -24||px>280||py < -24||py>264)return;
    const CastPose *s=PAULA_POSES+id;
    int tile=128+count*16;
    sprite_field_palette(s->pal);
    if(CACHE[count]!=(0x5000|id)){
        const u32 *source=(const u32 *)(PAULA_BASE+s->offset);
        CACHE[count]=0x5000|id;
        vram(tile*32);putdata(source,s->w*s->h*8);
        sprite_shade(tile,source+s->w*s->h*8,s->w*s->h);
    }
    u16 *p=sat[count++];
    p[0]=SPR_Y(py+s->y+128,s->pal);p[1]=((s->w-1)<<10)|((s->h-1)<<8)|count;
    p[2]=((s->pal&3)<<13)|tile;p[3]=px+s->x+128;
}
static void paula_actor(unsigned who,int wx,int wy,int facing,int phase){
    paula_pose(16u+who*8u+((facing&6u)|(phase&1u)),wx,wy);
}
static void paula_follower(void){
    if(!paula_in_party()||performance)return;
    int k=(head+80-17)%80;
    if(trailx[k]==x&&traily[k]==y)return;
    paula_pose(((traildir[k]&7u)<<1)|((motion>>3)&1u),trailx[k],traily[k]);
}

static int paula_visible(int n){
    if(story<TWOSON)return 1;
    if(n==450&&(paula_flags&PF_STATUE))return 0;
    /* Losing Paula at the Dept. Store does not put her back in the cabin. */
    if((n==436||n==437)&&(paula_flags&PF_JOINED))return 0;
    if((paula_flags&PF_KEY)&&(n==376||(n>=379&&n<=393)))return 0;
    return 1;
}

static int paula_patrol(int reach){
    if(story<VALLEY_PATH||group!=6||variant!=0)return 0;
    int phase=(frames>>1)&63;
    int drift=(phase<32?phase:63-phase)-16;
    for(int i=0;i<2;i++){
        if(paula_met&(1<<i))continue;
        int a=i?5240:4480,b=i?1432:1800;
        if(i)a+=drift;else b+=drift;
        if(!reach)paula_actor(5+i,a,b,i?(phase>=32?6:2):(phase>=32?0:4),frames>>3);
        else if(mag(x-a)+mag(y-b)<reach){
            paula_met|=1<<i;fight(15+i);return 1;
        }
    }
    return 0;
}

static void paula_cast(void){
    if(story<TWOSON)return;
    if(group==12&&variant==4)
        paula_actor(0,EVERDRED_X,EVERDRED_Y,6,0);
    if(group==2&&variant==0&&story==PENCIL_KIT&&!(paula_flags&PF_ERASER)){
        paula_actor(1,PARK_APPLE_X,PARK_APPLE_Y,4,0);
        paula_actor(2,PARK_MOUSE_X,PARK_MOUSE_Y,2,0);
    }
    if(group==6&&variant==0&&(paula_flags&PF_BADGE)&&!(paula_flags&PF_POKEY)){
        paula_actor(3,POKEY_CABIN_X,POKEY_CABIN_Y,0,0);
        paula_actor(4,5792,1328,0,0);
        paula_actor(4,5840,1336,0,0);
    }
    if(group==2&&variant==1&&(paula_flags&PF_KEY))
        paula_actor(7,CARP_AWAKE_X,CARP_AWAKE_Y,4,0);
    paula_patrol(0);
}

static COLD int paula_check(int dx,int dy){
    if(story<TWOSON)return 0;
    int tx=x+dx,ty=y+dy;
    if(group==12&&variant==4&&mag(tx-EVERDRED_X)+mag(ty-EVERDRED_Y)<36){
        if(!(paula_flags&PF_EVERDRED))paula_say(PT_EVERDRED_PRE,PL_EVERDRED_FIGHT);
        else if(!paula_in_party())say(paula_str(PT_EVERDRED_WAIT));
        else if(!(paula_extra&PE_DAD_HOME))say(paula_str(PT_EVERDRED_PARENTS));
        else if(!(paula_flags&PF_WAD))paula_say(PT_EVERDRED_WAD,PL_WAD_GET);
        else say(paula_str(PT_EVERDRED_WAD_DONE));
        return 1;
    }
    if(group==2&&variant==0&&story==PENCIL_KIT&&!(paula_flags&PF_ERASER)){
        if(mag(tx-PARK_APPLE_X)+mag(ty-PARK_APPLE_Y)<36){
            paula_say(PT_APPLE_PARK,PL_ERASER_GET);return 1;
        }
        if(mag(tx-PARK_MOUSE_X)+mag(ty-PARK_MOUSE_Y)<32){
            say(paula_str(PT_MOUSE_PARK));return 1;
        }
    }
    if(group==6&&variant==0&&(paula_flags&PF_BADGE)&&!(paula_flags&PF_POKEY)&&
       mag(tx-POKEY_CABIN_X)+mag(ty-POKEY_CABIN_Y)<44){
        paula_say(PT_POKEY_CABIN,PL_POKEY_FIGHT);return 1;
    }
    if(group==2&&variant==1&&(paula_flags&PF_KEY)&&
       mag(tx-CARP_AWAKE_X)+mag(ty-CARP_AWAKE_Y)<36){
        say(paula_str(PT_CARPAINTER_AWAKE));return 1;
    }
    return paula_patrol(28);
}

static COLD int paula_talk(int n){
    if(story<TWOSON)return 0;
    if(n==450&&!(paula_flags&PF_STATUE)){
        if(paula_flags&PF_ERASER)paula_say(PT_STATUE_ERASE,PL_STATUE_GONE);
        else say(paula_str(PT_STATUE_BLOCK));
        return 1;
    }
    if((n==436||n==437)&&!(paula_flags&PF_JOINED)){
        if(paula_flags&PF_KEY)paula_say(PT_PAULA_KEY_ASK,PL_PAULA_KEY_ASK);
        else if(paula_flags&PF_BADGE)say(paula_str(PT_PAULA_WAIT));
        else paula_say(PT_PAULA_FIRST,PL_BADGE_GET);
        return 1;
    }
    if(n==376&&!(paula_flags&PF_KEY)){
        paula_say(PT_CARPAINTER_ASK,PL_CARP_ASK);return 1;
    }
    if((n==385||n==388)&&!(paula_flags&PF_KEY)&&!(paula_extra&PE_HQ_GUARD)){
        paula_say(PT_HQ_GUARD,PL_HQ_FIGHT);return 1;
    }
    if(n==217){
        if(paula_in_party()){
            hp=maxhp();pp=10;paula_hp=paula_maxhp();paula_pp=paula_maxpp();
            paula_extra|=PE_DAD_HOME;
            if(story<PAULA_HOME)story=PAULA_HOME;
            autosave=1;
            say(paula_str(PT_DAD_RELIEVED));
        }else say(paula_str(PT_DAD_WORRIED));
        return 1;
    }
    return 0;
}

static void paula_events(void){
    if(story<TWOSON)return;
    if(story==TWOSON&&twoson_phone&&motion&&group==2&&variant==0){
        story=PARK_CALL;autosave=1;
    }
    /* Everdred can be beaten before the investment. Older saves could
       reach PENCIL_KIT without ever picking up the Receiver. */
    if((story==PARK_CALL&&(paula_flags&PF_EVERDRED))||
       (story==PENCIL_KIT&&!twoson_phone)){
        story=twoson_phone?PENCIL_KIT:TWOSON;autosave=1;
    }
    /* Receiver phone call from Apple Kid upon stepping back into Burglin Park. */
    if(story==PENCIL_KIT&&!(paula_flags&PF_ERASER)&&!(paula_extra&PE_PHONE_RING)&&
       group==2&&variant==0&&x>=1240&&x<=1520&&y>=6880&&y<=7000){
        paula_extra|=PE_PHONE_RING;autosave=1;
        say(paula_str(PT_APPLE_CALL));return;
    }
    /* Pokey and cultists ambush Ness outside the cabin after receiving the badge. */
    if(group==6&&variant==0&&(paula_flags&PF_BADGE)&&!(paula_flags&PF_POKEY)&&
       mag(x-POKEY_CABIN_X)<48&&y>=1256&&y<=1336){
        paula_say(PT_POKEY_CABIN,PL_POKEY_FIGHT);return;
    }
    paula_patrol(14);
}

static COLD void paula_event(int event){
    switch(event){
    case PL_EVERDRED_FIGHT:boss=4;fight(14);break;
    case PL_ERASER_GET:
        paula_flags|=PF_ERASER;
        if(story<VALLEY_PATH)story=VALLEY_PATH;
        autosave=1;say(paula_str(PT_ERASER_GOT));break;
    case PL_STATUE_GONE:
        paula_flags|=PF_STATUE;
        if(story<HAPPY_VILLAGE)story=HAPPY_VILLAGE;
        autosave=1;break;
    case PL_BADGE_GET:
        paula_flags|=PF_BADGE;
        if(story<CABIN_BADGE)story=CABIN_BADGE;
        autosave=1;say(paula_str(PT_BADGE_GOT));break;
    case PL_POKEY_FIGHT:boss=6;fight(17);break;
    case PL_HQ_FIGHT:boss=7;fight(17);break;
    case PL_CARP_ASK:
        paula_say(answer?PT_CARPAINTER_NO:PT_CARPAINTER_YES,PL_CARP_FIGHT);break;
    case PL_CARP_FIGHT:boss=5;fight(18);break;
    case PL_KEY_GET:
        paula_flags|=PF_KEY;
        if(story<CABIN_KEY)story=CABIN_KEY;
        autosave=1;say(paula_str(PT_KEY_GOT));break;
    case PL_PAULA_KEY_ASK:
        paula_say(PT_PAULA_USE_KEY,PL_PAULA_FREE);break;
    case PL_PAULA_FREE:
        paula_say(PT_PAULA_FREE,PL_PAULA_JOIN);break;
    case PL_PAULA_JOIN:
        bike_park();
        paula_flags|=PF_JOINED;
        if(paula_xp<900)paula_xp=900;
        paula_hp=paula_maxhp();paula_pp=paula_maxpp();
        story=PAULA_SAVED;trail_reset();autosave=1;
        say(paula_str(PT_PAULA_JOIN));break;
    case PL_WAD_GET:
        paula_flags|=PF_WAD;cash+=10000;autosave=1;
        say(paula_str(PT_WAD_GOT));break;
    }
}

static COLD void paula_result(void){
    int which=boss;
    if(!hp&&(!paula_in_party()||!paula_hp)){
        hp=maxhp();pp=10;
        if(paula_in_party()){paula_hp=paula_maxhp();paula_pp=paula_maxpp();}
        if(story>=HAPPY_VILLAGE)land(3752,8144);
        else land(1408,6560);
        return;
    }
    land(x,y);
    if(which==4){
        paula_flags|=PF_EVERDRED;
        if(story<PENCIL_KIT&&twoson_phone)story=PENCIL_KIT;
        autosave=1;say(paula_str(PT_EVERDRED_POST));
    }else if(which==5){
        paula_say(PT_CARPAINTER_WIN,PL_KEY_GET);
    }else if(which==6){
        paula_flags|=PF_POKEY;autosave=1;
    }else if(which==7){
        paula_extra|=PE_HQ_GUARD;autosave=1;
    }
}

static COLD int paula_goal(void){
    if(story<PARK_CALL)return 0;
    location=LAND_TWOSON;
    if(story==PARK_CALL){dir=6;land(7816,8136);}
    else if(story==PENCIL_KIT){dir=0;land(1312,7096);}
    else if(story==VALLEY_PATH){
        if(group==6){dir=0;land(4640,1416);}
        else{dir=0;land(4280,2248);}
    }else if(story==HAPPY_VILLAGE){
        if((group==6&&x>5600)||(group==26&&y>3000&&y<3600)){dir=0;land(5816,1248);}
        else if(group==2&&variant==1){dir=0;land(4024,7632);}
        else if(group==25){dir=0;land(7000,9816);}
        else{dir=4;land(3536,7584);}
    }else if(story==CABIN_BADGE){
        if(group==19){dir=0;land(7552,1936);}
        else{dir=0;land(3832,7920);}
    }else if(story==CABIN_KEY){
        if(group==25){dir=0;land(7000,9816);}
        else{dir=0;land(5816,1248);}
    }else if(story==PAULA_SAVED){
        if((group==16&&variant==1)||(group==17&&variant==6)){dir=6;land(6808,7768);}
        else{dir=0;land(2120,7080);}
    }else{
        if(!(paula_flags&PF_WAD)){dir=6;land(7816,8136);}
        else if(mag(x-3752)<24&&mag(y-8144)<24){story=LILLIPUT_CAVE;dir=2;land(4184,7712);}
        else{dir=4;land(3752,8144);}
    }
    return 1;
}

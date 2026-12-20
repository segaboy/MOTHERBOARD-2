/* Jeff, Sky Runner, Saturn Valley, Master Belch's Base and Milky Well #3.
 * Persistent progress occupies 0x5f00ef (saturn_flags) and four unused low
 * bytes of the present table at 0x5f0020..23 (all presents have NPC >= 1407,
 * occupying 0x5f00cf..e5), preserving v0.5-v0.11 saves and 256-byte .bhs files. */
#pragma once
#include "saturn_data.h"

enum {
    SF_JEFF=1, SF_PASSWORD=2, SF_FALLS=4, SF_BELCH=8,
    SF_SPROUT=16, SF_MELODY3=32, SF_DRSATURN=64, SF_SPRINGS=128
};
enum {
    SA_JEFF_JOIN=180, SA_DRSATURN_ASK, SA_WATERFALL_ASK,
    SA_BELCH_FIGHT, SA_SPROUT_FIGHT
};

static int jeff_hp,jeff_rockets,jeff_xp,saturn_met,belch_honey;

static int jeff_in_party(void){return (saturn_flags&SF_JEFF)!=0&&story!=MAGICANT_REALM;}
static int jeff_level(void){
    int v=1;
    while(v<20&&(unsigned)jeff_xp>=xp_table[v])++v;
    return v;
}
static int jeff_maxhp(void){return 22+jeff_level()*5;}
static int jeff_max_rockets(void){return 4+jeff_level()/4;}
static void jeff_heal(void){
    if(jeff_in_party()){jeff_hp=jeff_maxhp();jeff_rockets=jeff_max_rockets();}
}
static void party_full_heal(void){
    hp=maxhp();pp=10;paula_heal();jeff_heal();poo_heal();
}

static void saturn_reset(void){
    saturn_flags=0;jeff_hp=0;jeff_rockets=0;jeff_xp=0;
    saturn_met=0;belch_honey=0;
}
static COLD void saturn_start(void){
    story=JEFF_CRASH;location=LAND_THREED;
    x=5960;y=8600;dir=0;
    xp=14500;cash=950;victories=24;
    has_map=bat=1;goods=8;hp=maxhp();pp=10;
    twoson_seen=7;twoson_nights=2;twoson_apple=2;twoson_phone=1;
    paula_flags=PF_EVERDRED|PF_ERASER|PF_STATUE|PF_BADGE|
                PF_POKEY|PF_KEY|PF_JOINED|PF_WAD;
    paula_extra=PE_HQ_GUARD|PE_DAD_HOME|PE_PHONE_RING;
    paula_xp=11000;paula_hp=paula_maxhp();paula_pp=paula_maxpp();
    threed_flags=TF_MONDO|TF_MELODY2|TF_LUCKY|TF_PAID|TF_THREED|TF_TENT|TF_HONEY;
    saturn_flags=0;jeff_hp=0;jeff_rockets=0;jeff_xp=0;saturn_met=0;belch_honey=0;
}
static void saturn_load(void){
    saturn_flags=B(0x5f00ef);
    jeff_hp=B(0x5f0020);
    jeff_rockets=B(0x5f0021);
    jeff_xp=((unsigned)B(0x5f0022)<<8)|B(0x5f0023);
    if(jeff_in_party()){
        if(jeff_hp>jeff_maxhp())jeff_hp=jeff_maxhp();
        if(jeff_rockets>jeff_max_rockets())jeff_rockets=jeff_max_rockets();
    }
}
static void saturn_save(void){
    B(0x5f00ef)=saturn_flags;
    if(jeff_in_party()||saturn_flags){
        B(0x5f0020)=jeff_hp;
        B(0x5f0021)=jeff_rockets;
        B(0x5f0022)=jeff_xp>>8;
        B(0x5f0023)=jeff_xp;
    }
}
static int saturn_asks(int event){
    return event==SA_DRSATURN_ASK||event==SA_WATERFALL_ASK;
}
static void saturn_say(unsigned id,int next){
    pending=next;say(saturn_str(id));
}

/* Draw a linked multi-piece pose from saturn.bin. Cache tag 0x2000..0x20ff. */
static __attribute__((noinline)) void saturn_pose(unsigned id,int wx,int wy){
    int px=wx-camx,py=wy-camy;
    if(px < -48||px>304||py < -48||py>288)return;
    while(id&&count<64){
        const CastPose *s=SATURN_POSES+id;
        int tile=128+count*16;
        sprite_field_palette(s->pal);
        u16 key=0x2000u|id;
        if(CACHE[count]!=key){
            const u32 *source=(const u32 *)(SATURN_BASE+s->offset);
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
static void saturn_actor(unsigned who,int wx,int wy,int facing,int phase){
    unsigned idx=who*8u+((unsigned)(facing&6)|(unsigned)(phase&1));
    saturn_pose(saturn_actor_poses[idx],wx,wy);
}
static void saturn_follower(void){
    if(!jeff_in_party()||performance)return;
    int k=(head+80-(paula_in_party()?34:17))%80;
    if(trailx[k]==x&&traily[k]==y)return;
    saturn_pose(saturn_jeff_poses[((traildir[k]&7u)<<1)|((motion>>3)&1u)],trailx[k],traily[k]);
}

static int saturn_visible(int n){
    if(story<TWOSON)return 1;
    if(n==697&&(saturn_flags&SF_BELCH))return 0;
    if(n==705&&(saturn_flags&SF_SPROUT))return 0;
    return 1;
}

static int saturn_patrol(int reach){
    if(story<JEFF_CRASH)return 0;
    int phase=(frames>>1)&63;
    int drift=(phase<32?phase:63-phase)-16;
    if(group==3&&variant==0&&!(saturn_met&1)){
        int a=5880+drift,b=8528;
        if(!reach)saturn_actor(0,a,b,phase>=32?6:2,frames>>3);
        else if(mag(x-a)+mag(y-b)<reach){saturn_met|=1;fight(25);return 1;}
    }
    if(group==28&&variant==2){
        for(int i=0;i<2;i++){
            if(saturn_met&(2<<i))continue;
            int a=i?3176:4544,b=i?5448:4752;
            if(i)a+=drift;else b+=drift;
            if(!reach)saturn_actor(1+i,a,b,i?(phase>=32?6:2):(phase>=32?0:4),frames>>3);
            else if(mag(x-a)+mag(y-b)<reach){saturn_met|=2<<i;fight(26+i);return 1;}
        }
    }
    if(group==28&&variant==3&&!(saturn_met&8)){
        int a=7248+drift,b=5072;
        if(!reach)saturn_actor(3,a,b,phase>=32?6:2,frames>>3);
        else if(mag(x-a)+mag(y-b)<reach){saturn_met|=8;fight(29);return 1;}
    }
    return 0;
}

static void saturn_cast(void){
    if(story<THREED_TENT_CLEAR)return;
    if(group==3&&variant==0&&(threed_flags&TF_HONEY)){
        saturn_pose(SA_POSE_SKYRUNNER,SKY_RUNNER_X,SKY_RUNNER_Y);
        if(!jeff_in_party())
            saturn_pose(saturn_jeff_poses[8],5960,8584);
    }
    saturn_patrol(0);
}

static void sanctuary_milky(void){
    if(saturn_flags&SF_MELODY3)return;
    saturn_flags|=SF_MELODY3;
    if(story<MILKY_SONG)story=MILKY_SONG;
    party_full_heal();motion=0;autosave=1;
    say(saturn_str(ST_MILKY_SANCTUARY));
    play_melody_id(2);
}

static int saturn_door(const AtlasDoor *d){
    if(story==THREED_TENT_CLEAR&&(threed_flags&TF_HONEY)){
        story=JEFF_CRASH;autosave=1;
    }
    if(story<JEFF_CRASH)return 0;
    if(d->tx==7448&&d->ty==7112&&!(saturn_flags&SF_BELCH)){
        saturn_say(ST_BELCH_PRE,SA_BELCH_FIGHT);return 1;
    }
    if(d->tx==632&&d->ty==5288&&!(saturn_flags&SF_SPROUT)){
        saturn_say(ST_SPROUT_PRE,SA_SPROUT_FIGHT);return 1;
    }
    if(d->x==6368&&d->y==256){
        saturn_say(ST_WATERFALL_ASK,SA_WATERFALL_ASK);return 1;
    }
    return 0;
}

static COLD int saturn_check(int dx,int dy){
    if(story<THREED_TENT_CLEAR)return 0;
    int tx=x+dx,ty=y+dy;
    if(group==3&&variant==0&&(threed_flags&TF_HONEY)){
        if(!jeff_in_party()&&mag(tx-5960)+mag(ty-8584)<36){
            saturn_say(ST_JEFF_CALL,SA_JEFF_JOIN);return 1;
        }
        if(mag(tx-SKY_RUNNER_X)+mag(ty-SKY_RUNNER_Y)<44){
            say(saturn_str(ST_SKY_FIX));return 1;
        }
    }
    if(group==6&&variant==1&&mag(tx-6376)+mag(ty-264)<40){
        saturn_say(ST_WATERFALL_ASK,SA_WATERFALL_ASK);return 1;
    }
    if(group==6&&variant==5&&!(saturn_flags&SF_MELODY3)&&
       mag(x-MILKY_WELL_X)<64&&mag(y-MILKY_WELL_Y)<48){
        sanctuary_milky();return 1;
    }
    return saturn_patrol(28);
}

static COLD int saturn_talk(int n){
    if(story<THREED_TENT_CLEAR)return 0;
    if(n==712){saturn_say(ST_DRSATURN_ASK,SA_DRSATURN_ASK);return 1;}
    if(n==739){
        saturn_flags|=SF_PASSWORD;
        if(story<WATERFALL_KEY)story=WATERFALL_KEY;
        autosave=1;say(saturn_str(ST_SATURN_PASSWORD));return 1;
    }
    if(n==742){
        saturn_flags|=SF_SPRINGS;party_full_heal();autosave=1;
        say(saturn_str(ST_HOT_SPRINGS));return 1;
    }
    if(n==688){say(saturn_str(ST_BELCH_HINT));return 1;}
    if(n==697&&!(saturn_flags&SF_BELCH)){
        saturn_say(ST_BELCH_PRE,SA_BELCH_FIGHT);return 1;
    }
    if(n==705&&!(saturn_flags&SF_SPROUT)){
        saturn_say(ST_SPROUT_PRE,SA_SPROUT_FIGHT);return 1;
    }
    if(n==743){say(saturn_str(ST_MILKY_SIGN));return 1;}
    return 0;
}

static void saturn_events(void){
    if(story==THREED_TENT_CLEAR&&(threed_flags&TF_HONEY)&&group==3&&variant==0&&
       mag(x-5960)<96&&mag(y-8584)<96){
        story=JEFF_CRASH;autosave=1;
    }
    if(story<JEFF_CRASH)return;
    if(group==28&&variant==2&&!(saturn_flags&SF_BELCH)&&
       mag(x-BELCH_X)<24&&mag(y-BELCH_Y)<24){
        saturn_say(ST_BELCH_PRE,SA_BELCH_FIGHT);return;
    }
    if(group==28&&variant==3&&!(saturn_flags&SF_SPROUT)&&
       mag(x-SPROUT_X)<24&&mag(y-SPROUT_Y)<24){
        saturn_say(ST_SPROUT_PRE,SA_SPROUT_FIGHT);return;
    }
    if(group==6&&variant==5&&!(saturn_flags&SF_MELODY3)&&
       mag(x-MILKY_WELL_X)<56&&mag(y-MILKY_WELL_Y)<40){
        sanctuary_milky();return;
    }
    saturn_patrol(14);
}

static COLD void saturn_event(int event){
    switch(event){
    case SA_JEFF_JOIN:
        saturn_flags|=SF_JEFF;
        if(jeff_xp<6200)jeff_xp=6200;
        jeff_hp=jeff_maxhp();jeff_rockets=jeff_max_rockets();
        if(story<SATURN_VISIT)story=SATURN_VISIT;
        trail_reset();autosave=1;
        say("Jeff joined you! He brought his pop gun and Bottle Rockets.");
        break;
    case SA_DRSATURN_ASK:
        if(!answer){
            saturn_flags|=SF_DRSATURN;party_full_heal();autosave=1;
            say(saturn_str(ST_DRSATURN_YES));
        }else say(saturn_str(ST_DRSATURN_NO));
        break;
    case SA_WATERFALL_ASK:
        if(answer)break;
        if(!(saturn_flags&SF_PASSWORD)){
            say("Ask the Mr. Saturns in Saturn Valley for the password.");
            break;
        }
        saturn_flags|=SF_FALLS;
        if(story<BELCH_BASE)story=BELCH_BASE;
        dir=4;land(3104,5448);
        break;
    case SA_BELCH_FIGHT:boss=10;fight(28);break;
    case SA_SPROUT_FIGHT:boss=11;fight(30);break;
    }
}

static COLD void saturn_result(void){
    int which=boss;
    if(!hp&&(!paula_in_party()||!paula_hp)&&(!jeff_in_party()||!jeff_hp)){
        party_full_heal();
        location=LAND_SATURN_VALLEY;land(272,7776);
        return;
    }
    land(x,y);
    if(which==10){
        saturn_flags|=SF_BELCH;
        if(story<BELCH_CLEAR)story=BELCH_CLEAR;
        autosave=1;say(saturn_str(ST_BELCH_POST));
    }else if(which==11){
        saturn_flags|=SF_SPROUT;
        if(story<MILKY_CLEAR)story=MILKY_CLEAR;
        autosave=1;
    }
}

static COLD int saturn_goal(void){
    if(story<JEFF_CRASH)return 0;
    if(story==JEFF_CRASH){
        location=LAND_THREED;dir=0;land(5960,8600);
    }else if(story==SATURN_VISIT){
        location=LAND_SATURN_VALLEY;
        if(group==29&&variant==2){dir=0;land(3216,5240);}
        else if(group==6&&variant==2){dir=0;land(168,7568);}
        else{dir=0;land(272,7776);}
    }else if(story==WATERFALL_KEY){
        location=LAND_SATURN_VALLEY;dir=0;land(6376,264);
    }else if(story==BELCH_BASE){
        location=LAND_SATURN_VALLEY;
        if(group==28&&variant==2){dir=0;land(4464,4768);}
        else{dir=4;land(3104,5448);}
    }else if(story==BELCH_CLEAR){
        location=LAND_SATURN_VALLEY;
        if(group==28&&variant==3){dir=0;land(7344,2328);}
        else{dir=0;land(552,7320);}
    }else if(story==MILKY_CLEAR){
        location=LAND_SATURN_VALLEY;
        if(group==6&&variant==5){dir=2;land(680,5312);}
        else{dir=0;land(7344,2328);}
    }else{
        story=DESERT_MINE;location=LAND_DUSTY_DUNES_DESERT;dir=2;land(1280,10008);
    }
    return 1;
}

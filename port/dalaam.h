/* Winters, Rainy Circle #4, Summers Magic Cake, Dalaam & Prince Poo (4th hero),
 * Fourside Sewers and Magnet Hill #5.
 * Persistent progress occupies 0x5f0025..29 (dalaam_flags, poo_hp, poo_pp,
 * poo_xp_hi, poo_xp_lo), preserving every v0.5-v0.13 save byte and 256-byte .bhs. */
#pragma once
#include "dalaam_data.h"

enum {
    DF_SHROOOM=1, DF_MELODY4=2, DF_SUMMERS=4, DF_POO=8,
    DF_RAT=16, DF_MELODY5=32, DF_REVITALIZER=64, DF_MU=128
};
enum {
    DA_SHROOOM_FIGHT=240, DA_SKY_SUMMERS, DA_CAKE_ASK, DA_MU_ASK,
    DA_POO_JOIN, DA_RAT_FIGHT
};

static int poo_hp,poo_pp,poo_xp,dalaam_met;

static int poo_in_party(void){return (dalaam_flags&DF_POO)!=0&&story!=MAGICANT_REALM;}
static int poo_level(void){
    int v=1;
    while(v<20&&(unsigned)poo_xp>=xp_table[v])++v;
    return v;
}
static int poo_maxhp(void){return 28+poo_level()*5;}
static int poo_maxpp(void){return 16+poo_level()*3;}
static void poo_heal(void){
    if(poo_in_party()){poo_hp=poo_maxhp();poo_pp=poo_maxpp();}
}

static void dalaam_reset(void){
    dalaam_flags=0;poo_hp=0;poo_pp=0;poo_xp=0;dalaam_met=0;
}
static COLD void dalaam_start(void){
    story=WINTERS_LAB;location=LAND_WINTERS;
    x=496;y=2312;dir=4;
    xp=65000;cash=6500;victories=30;
    has_map=bat=1;goods=8;hp=maxhp();pp=10;
    twoson_seen=7;twoson_nights=2;twoson_apple=2;twoson_phone=1;
    paula_flags=PF_EVERDRED|PF_ERASER|PF_STATUE|PF_BADGE|
                PF_POKEY|PF_KEY|PF_JOINED|PF_WAD;
    paula_extra=PE_HQ_GUARD|PE_DAD_HOME|PE_PHONE_RING;
    paula_xp=42000;paula_hp=paula_maxhp();paula_pp=paula_maxpp();
    threed_flags=TF_MONDO|TF_MELODY2|TF_LUCKY|TF_PAID|TF_THREED|TF_TENT|TF_HONEY;
    saturn_flags=SF_JEFF|SF_PASSWORD|SF_FALLS|SF_BELCH|SF_SPROUT|SF_MELODY3;
    jeff_xp=65000;jeff_hp=jeff_maxhp();jeff_rockets=jeff_max_rockets();
    fourside_flags=0xff;
    dalaam_flags=0;poo_hp=0;poo_pp=0;poo_xp=0;dalaam_met=0;
}
static void dalaam_load(void){
    dalaam_flags=B(0x5f0025);
    poo_hp=B(0x5f0026);
    poo_pp=B(0x5f0027);
    poo_xp=((unsigned)B(0x5f0028)<<8)|B(0x5f0029);
    if(poo_in_party()){
        if(poo_hp>poo_maxhp())poo_hp=poo_maxhp();
        if(poo_pp>poo_maxpp())poo_pp=poo_maxpp();
    }
}
static void dalaam_save(void){
    if(dalaam_flags||poo_in_party()){
        B(0x5f0025)=dalaam_flags;
        B(0x5f0026)=poo_hp;
        B(0x5f0027)=poo_pp;
        B(0x5f0028)=poo_xp>>8;
        B(0x5f0029)=poo_xp;
    }
}
static int dalaam_asks(int event){
    return event==DA_SKY_SUMMERS||event==DA_CAKE_ASK||event==DA_MU_ASK;
}
static COLD void dalaam_say(unsigned id,int next){
    pending=next;say(dalaam_str(id));
}

/* Draw a pose from dalaam.bin at world (wx, wy). Cache tag 0x3000..0x30ff. */
static __attribute__((noinline)) void dalaam_pose(unsigned id,int wx,int wy){
    int px=wx-camx,py=wy-camy;
    if(px < -48||px>304||py < -48||py>288)return;
    while(id&&count<64){
        const CastPose *s=DALAAM_POSES+id;
        int tile=128+count*16;
        sprite_field_palette(s->pal);
        u16 key=0x3000u|id;
        if(CACHE[count]!=key){
            const u32 *source=(const u32 *)(DALAAM_BASE+s->offset);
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
static void dalaam_actor(unsigned who,int wx,int wy,int facing,int phase){
    unsigned idx=who*8u+((unsigned)(facing&6)|(unsigned)(phase&1));
    dalaam_pose(dalaam_actor_poses[idx],wx,wy);
}
static void dalaam_follower(void){
    if(!poo_in_party()||performance)return;
    int offset=17*(1+(paula_in_party()?1:0)+(jeff_in_party()?1:0));
    int k=(head+80-offset)%80;
    if(trailx[k]==x&&traily[k]==y)return;
    dalaam_pose(dalaam_poo_poses[((traildir[k]&7u)<<1)|((motion>>3)&1u)],trailx[k],traily[k]);
}

static int dalaam_visible(int n){
    if(story<WINTERS_LAB)return 1;
    if(n==676&&(dalaam_flags&DF_SHROOOM))return 0;
    if(n==995&&(dalaam_flags&DF_RAT))return 0;
    return 1;
}

static int dalaam_patrol(int reach){
    if(story<WINTERS_LAB)return 0;
    int phase=(frames>>1)&63;
    int drift=(phase<32?phase:63-phase)-16;
    if(group==28&&variant==1&&!(dalaam_met&1)){
        int a=4992+drift,b=224;
        if(!reach)dalaam_actor(0,a,b,phase>=32?6:2,frames>>3);
        else if(mag(x-a)+mag(y-b)<reach){dalaam_met|=1;fight(38);return 1;}
    }
    if(group==13&&variant==0&&!(dalaam_met&2)){
        int a=496+drift,b=2384;
        if(!reach)dalaam_actor(1,a,b,phase>=32?6:2,frames>>3);
        else if(mag(x-a)+mag(y-b)<reach){dalaam_met|=2;fight(40);return 1;}
    }
    if(group==30&&variant==1&&!(dalaam_met&4)){
        int a=3480+drift,b=3136;
        if(!reach)dalaam_actor(2,a,b,phase>=32?6:2,frames>>3);
        else if(mag(x-a)+mag(y-b)<reach){dalaam_met|=4;fight(41);return 1;}
    }
    return 0;
}

static void dalaam_cast(void){
    if(story<WINTERS_LAB)return;
    if(group==7&&variant==0)
        dalaam_pose(DL_POSE_CAKE,4480,2792);
    if(group==9&&variant==1&&!poo_in_party())
        dalaam_pose(dalaam_poo_poses[8],POO_THRONE_X,POO_THRONE_Y);
    dalaam_patrol(0);
}

static COLD void sanctuary_rainy(void){
    if(dalaam_flags&DF_MELODY4)return;
    dalaam_flags|=DF_MELODY4;
    if(story<SUMMERS_CAKE)story=SUMMERS_CAKE;
    party_full_heal();motion=0;autosave=1;
    say(dalaam_str(DT_RAINY_SANCTUARY));
    play_melody_id(3);
}
static COLD void sanctuary_magnet(void){
    if(dalaam_flags&DF_MELODY5)return;
    dalaam_flags|=DF_MELODY5;
    if(story<DALAAM_CLEAR)story=DALAAM_CLEAR;
    party_full_heal();motion=0;autosave=1;
    say(dalaam_str(DT_MAGNET_SANCTUARY));
    play_melody_id(4);
}

static int dalaam_door(const AtlasDoor *d){
    if(story<WINTERS_LAB)return 0;
    if(d->tx==208&&d->ty==3848&&!(dalaam_flags&DF_SHROOOM)){
        dalaam_say(DT_SHROOOM_PRE,DA_SHROOOM_FIGHT);return 1;
    }
    if(d->tx==3952&&d->ty==4096&&!(dalaam_flags&DF_RAT)){
        dalaam_say(DT_RAT_PRE,DA_RAT_FIGHT);return 1;
    }
    return 0;
}

static COLD int dalaam_check(int dx,int dy){
    if(story<WINTERS_LAB)return 0;
    int tx=x+dx,ty=y+dy;
    if(group==7&&variant==0&&mag(tx-4480)+mag(ty-2792)<40){
        if(!(dalaam_flags&DF_SUMMERS)){
            dalaam_say(DT_MAGIC_CAKE,DA_CAKE_ASK);return 1;
        }
        say(dalaam_str(DT_SUMMERS_HI));return 1;
    }
    if(group==9&&variant==1&&!poo_in_party()&&
       mag(tx-POO_THRONE_X)+mag(ty-POO_THRONE_Y)<40){
        if(!(dalaam_flags&DF_MU)){
            say(dalaam_str(DT_DALAAM_MASTER));return 1;
        }
        dalaam_say(DT_POO_JOIN,DA_POO_JOIN);return 1;
    }
    if(group==13&&variant==1&&!(dalaam_flags&DF_MELODY4)&&
       x>=248&&mag(y-3848)<48){
        sanctuary_rainy();return 1;
    }
    if(group==4&&variant==0&&(dalaam_flags&DF_RAT)&&!(dalaam_flags&DF_MELODY5)&&
       mag(tx-MAGNET_X)+mag(ty-MAGNET_Y)<48){
        sanctuary_magnet();return 1;
    }
    return dalaam_patrol(28);
}

static COLD int dalaam_talk(int n){
    if(story<WINTERS_LAB)return 0;
    if(n==627&&story==WINTERS_LAB){dir=0;land(320,4896);return 1;}
    if(n==622){
        dalaam_flags|=DF_REVITALIZER;party_full_heal();autosave=1;
        say(dalaam_str(DT_REVITALIZER));return 1;
    }
    if(n==615){
        if((dalaam_flags&DF_MELODY4)&&!(dalaam_flags&DF_SUMMERS)){
            pending=DA_SKY_SUMMERS;
            say("The Sky Runner is ready! Fly across the sea to Summers?");
            return 1;
        }
        say(dalaam_str(DT_ANDONUTS_LAB));return 1;
    }
    if(n==676&&!(dalaam_flags&DF_SHROOOM)){
        dalaam_say(DT_SHROOOM_PRE,DA_SHROOOM_FIGHT);return 1;
    }
    if(n==1112||n==1103){
        if(!(dalaam_flags&DF_MU)){
            dalaam_say(DT_MU_SIGN,DA_MU_ASK);return 1;
        }
        say(dalaam_str(DT_MU_DONE));return 1;
    }
    if(n==1089){
        if((dalaam_flags&DF_MU)&&!poo_in_party()){
            dalaam_say(DT_POO_JOIN,DA_POO_JOIN);return 1;
        }
        say(dalaam_str(DT_DALAAM_MASTER));return 1;
    }
    if(n==995&&!(dalaam_flags&DF_RAT)){
        dalaam_say(DT_RAT_PRE,DA_RAT_FIGHT);return 1;
    }
    if(n==987&&(dalaam_flags&DF_RAT)&&!(dalaam_flags&DF_MELODY5)){
        sanctuary_magnet();return 1;
    }
    if(n==1063){say(dalaam_str(DT_SAILOR_SCARABA));return 1;}
    return 0;
}

static void dalaam_events(void){
    if(story<WINTERS_LAB)return;
    if(group==13&&variant==1&&!(dalaam_flags&DF_MELODY4)&&x>=264){
        sanctuary_rainy();return;
    }
    if(group==4&&variant==0&&(dalaam_flags&DF_RAT)&&!(dalaam_flags&DF_MELODY5)&&
       mag(x-MAGNET_X)<32&&mag(y-MAGNET_Y)<32){
        sanctuary_magnet();return;
    }
    dalaam_patrol(14);
}

static COLD void dalaam_event(int event){
    switch(event){
    case DA_SHROOOM_FIGHT:boss=16;fight(39);break;
    case DA_SKY_SUMMERS:
        if(!answer){
            location=LAND_SUMMERS;dir=4;land(4432,2824);
            say(dalaam_str(DT_SUMMERS_HI));
        }
        break;
    case DA_CAKE_ASK:
        if(!answer){
            dalaam_flags|=DF_SUMMERS;
            if(story<DALAAM_MU)story=DALAAM_MU;
            location=LAND_DALAAM;dir=4;land(4560,3592);
            say("A dream of Dalaam sweeps over you... Seek the Mu summit!");
        }
        break;
    case DA_MU_ASK:
        if(!answer){
            dalaam_flags|=DF_MU;autosave=1;
            say(dalaam_str(DT_MU_DONE));
        }else say("Clear your mind and return when ready for Mu.");
        break;
    case DA_POO_JOIN:
        dalaam_flags|=DF_POO;
        if(poo_xp<36000)poo_xp=36000;
        poo_hp=poo_maxhp();poo_pp=poo_maxpp();
        if(story<SEWER_RAT)story=SEWER_RAT;
        trail_reset();autosave=1;
        say("Poo joined you! All four chosen heroes now fight together!");
        break;
    case DA_RAT_FIGHT:boss=17;fight(42);break;
    }
}

static COLD void dalaam_result(void){
    int which=boss;
    if(!hp&&(!paula_in_party()||!paula_hp)&&(!jeff_in_party()||!jeff_hp)&&(!poo_in_party()||!poo_hp)){
        party_full_heal();
        if(story>=SEWER_RAT){location=LAND_FOURSIDE;land(3944,4120);}
        else if(story>=DALAAM_MU){location=LAND_DALAAM;land(4560,3592);}
        else if(story>=SUMMERS_CAKE){location=LAND_SUMMERS;land(4432,2824);}
        else{location=LAND_WINTERS;land(320,4896);}
        return;
    }
    land(x,y);
    if(which==16){
        dalaam_flags|=DF_SHROOOM;
        if(story<RAINY_CLEAR)story=RAINY_CLEAR;
        autosave=1;
    }else if(which==17){
        dalaam_flags|=DF_RAT;
        if(story<MAGNET_CLEAR)story=MAGNET_CLEAR;
        autosave=1;
    }
}

static COLD int dalaam_goal(void){
    if(story<WINTERS_LAB)return 0;
    if(story==WINTERS_LAB){
        location=LAND_WINTERS;
        if(group==28&&variant==1){dir=0;land(5128,192);}
        else if(!(dalaam_flags&DF_REVITALIZER)){
            if(group==23&&variant==1){dir=0;land(8000,2856);}
            else{dir=0;land(320,4896);}
        }else{dir=0;land(424,4272);}
    }else if(story==RAINY_CLEAR){
        location=LAND_WINTERS;
        if(group==13&&variant==1){dir=2;land(256,3848);}
        else{dir=0;land(5136,184);}
    }else if(story==SUMMERS_CAKE){
        if(group==7&&variant==0){location=LAND_SUMMERS;dir=0;land(4480,2816);}
        else if(group==23&&variant==1){location=LAND_WINTERS;dir=0;land(7984,2920);}
        else{location=LAND_WINTERS;dir=0;land(320,4896);}
    }else if(story==DALAAM_MU){
        location=LAND_DALAAM;
        if(group==9&&variant==1){dir=0;land(6848,8328);}
        else if(dalaam_flags&DF_MU){dir=0;land(4552,3544);}
        else{dir=0;land(4968,4152);}
    }else if(story==SEWER_RAT){
        location=LAND_FOURSIDE;
        if(group==30&&variant==1){dir=4;land(3552,3176);}
        else{dir=0;land(3944,4120);}
    }else if(story==MAGNET_CLEAR){
        location=LAND_FOURSIDE;
        if(group==4&&variant==0&&x>=3800){dir=6;land(3888,4136);}
        else{dir=0;land(3544,3120);}
    }else{
        story=SCARABA_SAIL;location=LAND_SUMMERS;dir=2;land(6944,2872);
    }
    return 1;
}

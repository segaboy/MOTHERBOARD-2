/* Phase Distorter on the Genesis / PC Engine board.
 * World resources and native rules adapted from TheRunaway5's MIT release.
 * All frame-to-frame state, player controls, camera, menus and fights run
 * on the 68000. Both sound workers synchronize on each simulation tag. */
#include "video.h"
__asm__(".section .vectors,\"a\"\n .long 0x110000,start\n .space 248\n .text\n");
enum {INTRO, WALK, TALK, MENU, FIGHT, RESULT};
enum {UP=1,DOWN=2,LEFT=4,RIGHT=8,MENU_KEY=64,OK=128,DUEL=256,BACK=512};
static const char *const places[]={
    "Onett", "Arcade yard", "Ness's room", "Bedside", "Upstairs", "Ness's house",
    "Tracy's room","Arcade","Library","Burger Shop","Drugstore","Bakery","Police station",
    "Twoson","Threed","Saturn Valley","Fourside","Winters","Summers","Scaraba","Dalaam",
    "Deep Darkness","Tenda Village","Lost Underworld","Dusty Dunes"};
static const char *const place_tips[]={
    "Shop, Hotel, ATM, Hint", "Frank & Shark turf", "Meteor night bedroom",
    "Home upstairs hall", "Tracy & home landing", "Mom heal, Tracy, Phone",
    "Escargo Express room", "Sharks HQ & Franky", "Borrow Onett Town Map",
    "Burgers & fries shop", "Bats, caps, ATM, snacks", "Bread, cookies, Skip",
    "Captain Strong & cops", "Paula, Bike, Dept, Hint", "Tent, Zombies, Honey",
    "Mr. Saturn, Milky Well", "Dept, Topolla, Moonside", "Jeff, Snow Wood, Lab",
    "Beach, Stoic Club, Boat", "Bazaar, Pyramid, Kraken", "Poo, Palace, Pink Cloud",
    "Swamp, Hawk Eye, Barf", "Shyness Book & Cave", "Dinos, Fire Spring, Lab",
    "Desert Mine & 5 Moles"};
static int x,y,dir,motion,mode,cool,restore,location,menu,sub,action,foe,enemy_hp,hp,pp,goods,xp,cash,victories,style;
static int autosave,cinematic,song_left;
#include "raster.h"
static unsigned prev,rng;
static const char *speech;
static u8 opened[198];
static unsigned random8(void){
    rng^=rng<<7;rng^=rng>>9;rng^=rng<<8;return rng&255;
}
static COLD int xp_level(unsigned v){int lv=1;while(lv<20&&v>=xp_table[lv])++lv;return lv;}
static int level(void){return xp_level((unsigned)xp);}
static COLD int maxhp(void){return 24+level()*6+((finale_flags&2)?40:0);}
#include "pcm.h"
#include "soundtrack.h"
#include "setup.h"
static int meteor_in_room(void);
static void meteor_end_room(void);
static void scene_change(void);
#include "onett.h"
#include "bike.h"
#include "meter.h"
/* SAVE[23] was unused in chapter and opening saves. Store a tagged
 * result only between awarding a win and applying its field event. */
enum { RESULT_TAG=0xb000 };
static int pending_result(void);
static COLD void save(void){
    /* The battery window is independent of the imported game and PC saves. */
    SAVE[0]=0x5044;SAVE[1]=x;SAVE[2]=y;SAVE[3]=dir;SAVE[4]=hp;SAVE[5]=pp;
    SAVE[6]=goods;SAVE[7]=xp;SAVE[8]=cash;SAVE[9]=victories;SAVE[10]=location;SAVE[11]=style;
    SAVE[12]=story;SAVE[13]=king;SAVE[14]=bat;
    SAVE[15]=has_map;
    B(0x5f00e6)=bike_rented|(bike_riding<<1);
    twoson_save();
    paula_save();
    threed_save();
    saturn_save();
    fourside_save();
    dalaam_save();
    scaraba_save();
    lumine_save();
    finale_save();
    sharks_save();
    shops_save();
    SAVE[23]=pending_result();
    for(int i=175;i<198;i++){
        u8 v=opened[i];
        __asm__ volatile("" : "+d"(v));
        B(0x5f0020+i)=v;
    }
    autosave=0;
}
static COLD void reset(void){
    dir=4;hp=30;pp=10;goods=3;xp=victories=0;cash=20;location=0;
    x=1648;y=1392;style=0;paula_reset();threed_reset();saturn_reset();fourside_reset();dalaam_reset();scaraba_reset();lumine_reset();finale_reset();sharks_reset();shops_reset();
    if(INFO(48)==1){story=MOM;location=LAND_BEDROOM;x=8120;y=1104;style=1;wake=75;}
    if(INFO(48)==3){
        story=TOWN_MAP;x=1448;y=592;dir=0;has_map=1;
        xp=240;cash=120;victories=5;bat=1;hp=maxhp();goods=5;
    }
    if(INFO(48)==6||INFO(48)==7){
        int city=INFO(48)==7;
        story=city?TWOSON:GIANT_SONG;
        location=city?LAND_TWOSON:LAND_ONETT;
        x=city?1248:1456;y=city?6456:522;dir=0;
        xp=city?1761:925;cash=city?501:270;victories=city?11:6;
        has_map=bat=1;goods=5;hp=maxhp();
    }
    if(INFO(48)==8)paula_start();
    if(INFO(48)==9)threed_start();
    if(INFO(48)==30)saturn_start();
    if(INFO(48)==31)fourside_start();
    if(INFO(48)==32)dalaam_start();
    if(INFO(48)==33)scaraba_start();
    if(INFO(48)==34)lumine_start();
    if(INFO(48)==35)finale_start();
    if(INFO(48)==36)sharks_start();
    if(INFO(48)==2){
        story=RETURN_SONS;x=2552;y=524;dir=0;
        xp=BATTLES[3].exp;cash=50+BATTLES[3].money;victories=1;hp=maxhp();
    }
    for(int i=0;i<198;i++)opened[i]=0;
}
static COLD void load(void){
    reset();
    if(SAVE[0]!=0x5044||!atlas_inside(SAVE[1],SAVE[2])||SAVE[10]>=ATLAS_LANDING_COUNT)return;
    x=SAVE[1];y=SAVE[2];dir=SAVE[3]&7;hp=SAVE[4];pp=SAVE[5];goods=SAVE[6];
    xp=SAVE[7];cash=SAVE[8];victories=SAVE[9];location=SAVE[10];style=SAVE[11]&1;
    wake=0;story=SAVE[12]<=EARTHBOUND_END?SAVE[12]:0;king=SAVE[13]&1;bat=SAVE[14]&1;
    paula_load();threed_load();saturn_load();fourside_load();dalaam_load();scaraba_load();lumine_load();finale_load();sharks_load();shops_load();bike_restore(B(0x5f00e6));twoson_load();
    unsigned checkpoint=SAVE[23]-RESULT_TAG;
    if(checkpoint>=4&&checkpoint<=28)boss=checkpoint;
    has_map=story>=TOWN_MAP||(story>=MORNING&&SAVE[15]==1);
    for(int i=175;i<198;i++){
        u8 v=B(0x5f0020+i);
        __asm__ volatile("" : "+d"(v));
        opened[i]=v;
    }
}
static COLD void land(int a,int b){
    scene_change();raster_end();bike_park();
    x=a;y=b;cool=10;motion=0;mode=WALK;restore=1;++serial;clear();autosave=1;trail_reset();
}
static COLD void warp(int index){
    location=index;
    int a=ATLAS_LANDINGS[index].x,b=ATLAS_LANDINGS[index].y;
    if(index==LAND_ONETT){a=1648;b=1392;}
    if(index==LAND_WAKE||index==LAND_BURGER_SHOP)b+=8;
    dir=4;land(a,b);
}
static void sanctuary(void);
#include "giant.h"
static COLD int enter(int a,int b){
    if(cool)return 0;
    const AtlasDoor *d=atlas_door(a,b);
    if(!d){
        /* Paired entrance cells sometimes leave the center of a door
         * untouched. Complete the approach on the return landing. */
        int u=a&~7,v=b&~7;
        if(((v==544||v==568)&&u==1456)||(v==1704&&u==2024)||(v==3200&&u==1224)||(v==5928&&u==1120)||
           (v==6512&&(u==1376||u==1512))||(v==7344&&u==1920)||
           (v==6904&&u==1360)||(v==7056&&u==2128)||(v==7104&&u==3640)||
           (v==1568&&u==5968)||(v==7608&&u==4032)||(v==7896&&u==3840)||(v==1224&&u==5824)||
           (v==6528&&u==2232)||(v==8968&&u==5536)||(v==7352&&u==7568)||
           (v==7704&&u==448)||(v==7544&&u==176)||(v==7296&&u==560))
            d=atlas_door(u-8,v);
        if(v==216&&u==7640)d=atlas_door(u,208);
        if(v==8176&&u==7856)d=atlas_door(u,8168);
        if(v==9824&&u==7088)d=atlas_door(u,9832);
        if(!d)return 0;
    }
    if(story>=TWOSON&&d->x==7888&&d->y==7912&&twoson_depart())return 1;
    if(story&&road_door(d))return 1;
    if(story>=MILKY_SONG&&campaign_exit(d))return 1;
    if(story>=TOWN_MAP&&giant_enter(d))return 1;
    if(story>=PAULA_HOME&&threed_door(d))return 1;
    if(story>=THREED_TENT_CLEAR&&saturn_door(d))return 1;
    if(story>=DESERT_MINE&&fourside_door(d))return 1;
    if(story>=WINTERS_LAB&&dalaam_door(d))return 1;
    if(story>=SCARABA_SAIL&&scaraba_door(d))return 1;
    if(story>=LUMINE_TALK&&lumine_door(d))return 1;
    if(!night_time()&&d->y==608&&d->x>=2728&&d->x<=2808)return 0;
    if(d->x==7376&&d->y==872){
        if(story==STONE){daylight_exit();return 1;}
        if(story==FAREWELL){say("Buzz Buzz needs you!");return 1;}
    }
    if(story&&d->x==7800&&d->y==336){
        if(story==KNOCK){story_line(22);return 1;}
        if(story==CHANGE||story==CALL||story==MOM){
            say(story==CALL?"The phone is ringing!":"Talk to Mom first.");return 1;
        }
    }
    land(d->tx,d->ty);
    for(unsigned i=0;i<ATLAS_LANDING_COUNT;i++){
        if(mag(ATLAS_LANDINGS[i].x-x)<128&&mag(ATLAS_LANDINGS[i].y-y)<80){location=i;break;}
    }
    return 1;
}
typedef struct { u8 grp,var,bit,foe,act,vert; u16 bx,by; } Patrol;
static COLD void fight(int i);
static COLD void gl(u8 loc,u8 d,u16 gx,u16 gy){location=loc;dir=d;land(gx,gy);}
static COLD void record_sanctuary(int *flags,int bit,int next_st,const char *msg,int melody);
static COLD int run_patrol(int reach,int *met,u8 allow,const Patrol *list,unsigned n,
                           const CastPose *poses_tbl,u32 base,u16 bank,const u16 *act_poses){
    int phase=(frames>>1)&63,drift=(phase<32?phase:63-phase)-16;
    for(unsigned i=0;i<n;i++){
        const Patrol *p=&list[i];
        if(group!=p->grp||variant!=p->var||!(allow&p->bit)||(*met&p->bit))continue;
        int a=p->bx+(p->vert?0:drift),b=p->by+(p->vert?drift:0);
        if(!reach){
            int face=p->vert?(phase>=32?0:4):(phase>=32?6:2);
            unsigned idx=(unsigned)p->act*8u+((unsigned)(face&6)|((frames>>3)&1u));
            unsigned pid=act_poses?act_poses[idx]:(16u+idx);
            chapter_pose(poses_tbl,base,bank,pid,a-camx,b-camy);
        }else if(mag(x-a)+mag(y-b)<reach){
            *met|=p->bit;fight(p->foe);return 1;
        }
    }
    return 0;
}
#include "chapter.h"
#include "road_text.h"
#include "road.h"
#include "twoson.h"
#include "paula.h"
#include "threed.h"
#include "saturn.h"
#include "fourside.h"
#include "dalaam.h"
#include "scaraba.h"
#include "lumine.h"
#include "finale.h"
#include "sharks.h"
#include "campaign.h"
static void draw_menu(void);
#include "shops.h"
static int giygas_prayers;
static void stone_screen(int which);
static COLD void play_melody_id(int which){
    threed_load_melody(which);song_left=156;music(4);
}
static COLD void play_melody(void){
    play_melody_id(0);
}
static COLD void record_sanctuary(int *flags,int bit,int next_st,const char *msg,int melody){
    if(*flags&bit)return;
    *flags|=bit;
    if(story<next_st)story=next_st;
    party_full_heal();motion=0;autosave=1;
    say(msg);play_melody_id(melody);
}
static COLD void sanctuary(void){
    if(story!=GIANT_CLEAR)return;
    story=GIANT_SONG;autosave=1;motion=0;hp=maxhp();pp=10;
    say("For a moment, Ness saw a small dog running.\nNess recorded the melody of Giant Step.");
    play_melody();
}
static char page_lines[5][27];
static u8 page_len[5],page_top,page_row,page_col,page_typing,page_more;
static COLD void page_finish(void){
    while(page_row<5){
        if(page_col<page_len[page_row]){
            cell(3+page_col,page_top+1+page_row);
            while(page_col<page_len[page_row])VD=UI|(127&page_lines[page_row][page_col++]);
        }
        page_col=0;++page_row;
    }
    page_typing=0;
    text(27,page_top+6,page_more?">":"*");
    if(!page_more&&asks_question()){
        question=1;answer=pending==REPEAT_STORY;show_question();
    }
}
static COLD void page_step(void){
    if(!page_typing)return;
    int budget=2;
    while(budget>0&&page_row<5){
        if(page_col<page_len[page_row]){
            cell(3+page_col,page_top+1+page_row);
            VD=UI|(127&page_lines[page_row][page_col++]);
            --budget;
        }else{
            page_col=0;++page_row;
        }
    }
    if(page_row>=5){
        page_typing=0;
        text(27,page_top+6,page_more?">":"*");
        if(!page_more&&asks_question()){
            question=1;answer=pending==REPEAT_STORY;show_question();
        }
    }
}
static COLD void advance_speech(void){
    if(!speech||!*speech){
        page_typing=0;
        if(!question&&asks_question()){
            question=1;answer=pending==REPEAT_STORY;show_question();return;
        }
        question=0;
        /* A scripted transfer should fade the last complete dialogue frame. */
        mode=WALK;next_event();
        if(mode==WALK&&!restore)clear();
        return;
    }
    int top=(story>=RETURN_SONS&&group==10)?19:1;
    box(1,top,30,8);
    if(text_speed==2){
        for(int j=0;j<5;j++){
            page_len[j]=0;
            if(!*speech)continue;
            while(*speech==' ')speech++;
            const char *p=speech,*gap=0;
            while(*p&&*p!='\n'&&p-speech<26){if(*p==' ')gap=p;++p;}
            if(*p&&*p!=' '&&*p!='\n'&&gap)p=gap;
            int n=0;
            while(speech<p&&n<26)page_lines[j][n++]=*speech++;
            page_len[j]=n;
            if(*speech=='\n')++speech;
        }
        page_top=top;page_row=0;page_col=0;page_typing=1;page_more=(*speech!=0);
        mode=TALK;
        page_step();
        return;
    }
    for(int j=0;j<5&&*speech;j++){
        while(*speech==' ')speech++;
        const char *p=speech,*gap=0;
        while(*p&&*p!='\n'&&p-speech<26){if(*p==' ')gap=p;++p;}
        if(*p&&*p!=' '&&*p!='\n'&&gap)p=gap;
        cell(3,top+1+j);
        while(speech<p)VD=UI|(127&*speech++);
        if(*speech=='\n')++speech;
    }
    text(27,top+6,*speech?">":"*");mode=TALK;
    if(!*speech&&asks_question()){
        question=1;answer=pending==REPEAT_STORY;show_question();
    }
}
static COLD void say(const char *s){speech=su_names_active?setup_dialogue(s):s;clear();advance_speech();++serial;}
static int is_open(const CastNPC *npc){
    return npc->kind==2 && (opened[npc->npc>>3] & (1<<(npc->npc&7)));
}
static COLD void field_talk(const CastNPC *nearest,int dx,int dy){
    if(story>=GIANT_SONG&&road_check(dx,dy))return;
    if(story>=TWOSON&&paula_check(dx,dy))return;
    if(story>=TWOSON&&threed_check(dx,dy))return;
    if(story>=THREED_TENT_CLEAR&&saturn_check(dx,dy))return;
    if(story>=DESERT_MINE&&fourside_check(dx,dy))return;
    if(story>=MAGICANT_REALM&&finale_check(dx,dy))return;
    if(story>=LUMINE_TALK&&lumine_check(dx,dy))return;
    if(story>=SCARABA_SAIL&&scaraba_check(dx,dy))return;
    if(story>=WINTERS_LAB&&dalaam_check(dx,dy))return;
    if(story>=TOWN_MAP&&giant_talk())return;
    for(int k=1;k<=4;k++)if(enter(x+dx*k/4,y+dy*k/4))return;
    if(!nearest){say("No problem here.");return;}
    const CastNPC *n=nearest;
    if(story>=TWOSON&&paula_talk(n->npc))return;
    if(story>=TWOSON&&threed_talk(n->npc))return;
    if(story>=THREED_TENT_CLEAR&&saturn_talk(n->npc))return;
    if(story>=DESERT_MINE&&fourside_talk(n->npc))return;
    if(story>=MAGICANT_REALM&&finale_talk(n->npc))return;
    if(story>=LUMINE_TALK&&lumine_talk(n->npc))return;
    if(story==DALAAM_CLEAR&&n->npc==1063){story=SCARABA_SAIL;autosave=1;}
    if(story>=SCARABA_SAIL&&scaraba_talk(n->npc))return;
    if(story>=WINTERS_LAB&&dalaam_talk(n->npc))return;
    if(story>=TWOSON&&twoson_talk(n->npc))return;
    if(story>=TOWN_MAP&&sharks_talk(n->npc))return;
    if(n->kind==2){open_present(n);return;}
    if(n->npc==BIKE_CLERK){bike_talk();return;}
    if(story&&road_talk(n->npc))return;
    if(service_talk(n->npc))return;
    if(story){story_line(n->npc);return;}
    if(n->npc==14){mom_fav_heal();return;}
    if(n->npc==18){king_talk_say();return;}
    const char *line=dialogue(n->npc);
    say(line?line:"No problem here.");
}
static void render_cast(int talk){
    if(twoson_dream){no_sprites();return;}
    if(INFO(49)&&meteor_in_room()){
        if(talk)say("No problem here.");
        return;
    }
    const CastNPC *nearest=0;
    int best=36,dx,dy;
    point(dir,14,&dx,&dy);
    INFO(10)=dx;INFO(11)=dy;
    /* A tall pose can enter the bottom of the screen while its anchor
     * is still in the next 256-pixel cell. Keep the usual cache margin
     * and check the first piece only for anchors beyond that margin. */
    int rise=CAST_NPC_RISE>NIGHT_NPC_RISE?CAST_NPC_RISE:NIGHT_NPC_RISE;
    int xa=(x-160)>>8,xb=(x+160)>>8,ya=(y-144)>>8,yb=(y+111+rise)>>8;
    count=0;
    if(wake){
        actor(NIGHT_BREATHE(frames>>4),8136-camx,1088-camy);
        if(frames&16)actor_at(NIGHT_ZZZ,8152-camx,1080-camy,512);
    }else{
        if(performance==PHOTO_SHOT)extra_actor(NIGHT_PEACE,128,112);
        else if(performance==BUS_RIDE){}
        else if(bike_riding)bike_actor();
        else if(story<TOWN_MAP||!giant_rope())actor(CAST_HERO(style,dir,motion>>3),128,112);
        party();
        if(story>=GIANT_SONG)road_cast();
        else if(story>=VISITOR)chapter_cast();
        if(story>=TWOSON){paula_cast();threed_cast();saturn_cast();fourside_cast();dalaam_cast();scaraba_cast();lumine_cast();finale_cast();}
        if(story>=TOWN_MAP)giant_cast();
        if(story&&mob>=0)
            actor(NIGHT_ENEMY(mob,(x<mobx?6:2),frames>>3),128+mobx-x,112+moby-y);
    }
    for(int row=ya;row<=yb;row++)for(int col=xa;col<=xb;col++){
        if((unsigned)row>=40||(unsigned)col>=32)continue;
        unsigned idx=row*32+col;
        const CastNPC *end=people+cells[idx+1];
        for(const CastNPC *n=people+cells[idx];n<end;++n){
            int rx=n->x-x,ry=n->y-y;
            if(n->npc==222)twoson_mouse(&rx,&ry);
            if(n->area!=group||mag(rx)>160||ry < -144)continue;
            if(ry>144&&ry+poses[n->pose].y>=112)continue;
            if(is_open(n)||!visible(n->npc))continue;
            actor(n->pose,128+rx,112+ry);
            int dist=mag(rx-dx)+mag(ry-dy);
            if(dist<best){best=dist;nearest=n;}
        }
    }
    flush_field();
    if(!talk)return;
    field_talk(nearest,dx,dy);
}
static unsigned stride;
static void step(unsigned keys){
    int dx=!!(keys&RIGHT)-!!(keys&LEFT),dy=!!(keys&DOWN)-!!(keys&UP);
    if(!dx&&!dy){motion=0;return;}
    dir=dy<0?(dx<0?7:dx>0?1:0):dy>0?(dx<0?5:dx>0?3:4):dx<0?6:2;
    /* Phase Distorter walking style 0. Two native ticks per field frame. */
    unsigned inc=(dx&&dy)?127436u:180224u;
    unsigned terrain=field_collision(x,y)&12;
    if(terrain==8)inc>>=1;
    if(terrain==12)inc=((inc>>3)*0x547au)>>13;
    stride+=bike_riding?bike_speed(inc):((keys&BACK)||skip_timer)?inc*2:inc;
    int speed=stride>>16;stride&=65535u;
    int moved=0;
    for(int k=0;k<speed;k++){
        int nx=x+dx,ny=y+dy;
        if(enter(nx,ny)||enter(nx+dx*7,ny+(dy>0?7:0)))return;
        int px=x,py=y;
        if(dx&&!(field_collision(nx,y)&0xc0)){x=nx;moved=1;}
        if(dy&&!(field_collision(x,ny)&0xc0)){y=ny;moved=1;}
        if(story&&(px!=x||py!=y))trail_step();
    }
    if(moved){
        if(skip_timer)--skip_timer;
        motion+=speed;
        SAVE[1]=x;SAVE[2]=y;SAVE[3]=dir;
    }
}
static const char *const choices[]={"Teleport","Battle","Eat snack","Change clothes","Return to Onett","Close"};
static COLD void draw_menu(void){
    clear();
    if(sub==3){
        box(1,1,30,12);text(3,3,"Sound Stone");
        char pbuf[16];binit(pbuf,sizeof(pbuf));
        bput("Gifts ");bnum(present_count());bput("/177");
        text(17,3,pbuf);
        int m=(lumine_flags&LF_MELODY8)?8:(lumine_flags&LF_MELODY7)?7:
              (scaraba_flags&SCF_MELODY6)?6:(dalaam_flags&DF_MELODY5)?5:
              (dalaam_flags&DF_MELODY4)?4:(saturn_flags&SF_MELODY3)?3:
              (threed_flags&TF_MELODY2)?2:(story>=GIANT_SONG)?1:0;
        char stars[24];
        for(int i=0;i<8;i++){
            stars[i*3]=(i<m)?'*':'o';
            if(i<7){stars[i*3+1]=' ';stars[i*3+2]=' ';}
        }
        stars[22]=0;
        text(3,5,stars);number(26,5,m);text(27,5,"/8");
        if(m>=4){
            static const char *const cues[5]={
                "L1   R2   D3   U4","L1  R2  D3  U4/5","L1  R2  D3  U6/5/4",
                "L1  R2  D3  U7/6/5/4","ALL 8 COMPLETE!  U8/7"
            };
            text(3,7,"01 Giant    02 Lilliput");
            text(3,8,"03 Milky    04 Rainy");
            if(m>=6)text(3,9,"05 Magnet   06 Pink");
            else if(m==5)text(3,9,"05 Magnet Hill");
            if(m==8)text(3,10,"07 Lumine   08 Fire");
            else if(m==7)text(3,10,"07 Lumine Hall");
            text(3,11,cues[m-4]);
        }else if(m>=1){
            text(3,7,"01   Giant Step");
            if(m>=2)text(3,8,"02   Lilliput Steps");
            if(m==3){text(3,9,"03   Milky Well");text(3,11,"L 01    R 02    D 03");}
            else if(m==2)text(3,10,"Left  01     Right  02");
            else text(3,9,"Left   Play melody");
        }else{
            text(3,7,"No melodies recorded yet.");
            text(3,9,"First stop   Giant Step");
        }
        box(1,14,30,8);
        if(twoson_phone)text(3,15,"Receiver phone");
        if(paula_flags&PF_ERASER)text(18,15,"P. Eraser");
        if(story>=PICTURE)text(3,16,"F   Photograph  01");
        if(paula_flags&PF_BADGE)text(3,17,"Franklin badge");
        if((paula_flags&PF_KEY)&&!paula_in_party())text(18,17,"Cabin key");
        else if((paula_flags&PF_WAD)&&!(threed_flags&TF_PAID))text(18,17,"Wad of bills");
        else if((fourside_flags&FF_DIAMOND)&&!(fourside_flags&FF_TOPOLLA))text(18,17,"Diamond");
        else if(scaraba_flags&SCF_HAWKEYE)text(18,17,"Hawk eye");
        else if(threed_flags&TF_HONEY)text(18,17,"Fly Honey");
        if(has_map)text(3,18,"R   Town Map");
        if(opened[1418>>3]&(1<<(1418&7)))text(3,19,"Broken machine");
        else if(teddy_hp)text(3,19,teddy_hp>80?"Super plush":"Teddy bear");
        if(sharks_flags&SH_KEY)text(18,19,"Key to shack");
        if(bike_rented)text(17,18,"Bicycle");
        else if(bank_cash){
            char ab[15];binit(ab,sizeof(ab));bput("ATM Card $");
            if(bank_cash<10000u)bnum(bank_cash);
            else{bnum(bank_cash/1000u);bput("k");}
            text(16,18,ab);
        }
        text(3,20,"E Status       Space Back");return;
    }
    if(sub){
        int idx=sub==1?location:foe, length=sub==1?ATLAS_LANDING_COUNT:BATTLE_COUNT;
        int start=idx<4?0:idx-3;if(start+8>length)start=length>8?length-8:0;
        box(2,1,28,25);
        if(sub==2){
            const Battle *sb=&BATTLES[foe];
            txtnum(4,3,"Battle #",12,foe+1);text(15,3,"/55");
            txtnum(20,3,"$",21,sb->money);
            if(SHOP_FOE_SPY[foe])text(27,3,"*");
            txtnum(4,21,"EXP",8,sb->exp);
            int dummy=0;
            const char *sh=SHOP_FOE_SPY[foe]?battle_fmt_spy(foe,sb,&dummy):0;
            if(sh&&sh[0]=='S'&&sh[1]=='p'&&sh[2]=='y'&&sh[3]==':'&&sh[4]==' ')sh+=5;
            if(sb->item){
                char dbuf[15];binit(dbuf,sizeof(dbuf));bput(battle_item(sb));text(15,21,dbuf);
                char sbuf[26];binit(sbuf,sizeof(sbuf));
                if(sh){bput(shop_drop_odds[sb->drop_rate&7]);bput(" ");bput(sh);}
                else{bput("Drop ");bput(shop_drop_odds[sb->drop_rate&7]);bput(" LV ");bnum(sb->level);bput(" Spd ");bnum(sb->speed);}
                text(4,22,sbuf);
            }else{
                char lvbuf[16];binit(lvbuf,sizeof(lvbuf));bput("LV ");bnum(sb->level);bput(" Spd ");bnum(sb->speed);
                text(15,21,lvbuf);
                if(sh){char sbuf[26];binit(sbuf,sizeof(sbuf));bput(sh);text(4,22,sbuf);}
                else text(4,22,"No item drop");
            }
            txtnum(4,23,"HP",7,sb->hp);
            txtnum(13,23,"Off",17,sb->offense);
            txtnum(21,23,"Def",25,sb->defense);
            text(4,24,"L/R Page  R Boss  F Go");
        }else{
            text(4,3,"Teleport");text(15,3,idx<13?"Onett Area":"World Town");
            text(4,21,place_tips[idx]);
            static const struct { u8 loc; const char *name; } tp_sanc[8]={
                {0,"01 Giant Step"},{13,"02 Lilliput"},{15,"03 Milky Well"},
                {17,"04 Rainy Circle"},{16,"05 Magnet Hill"},{20,"06 Pink Cloud"},
                {22,"07 Lumine Hall"},{23,"08 Fire Spring"}};
            unsigned smask=(story>=GIANT_SONG)|(!!(threed_flags&TF_MELODY2)<<1)|
                (!!(saturn_flags&SF_MELODY3)<<2)|(!!(dalaam_flags&DF_MELODY4)<<3)|
                (!!(dalaam_flags&DF_MELODY5)<<4)|(!!(scaraba_flags&SCF_MELODY6)<<5)|
                (!!(lumine_flags&LF_MELODY7)<<6)|(!!(lumine_flags&LF_MELODY8)<<7);
            char tl[26];binit(tl,sizeof(tl));
            int found=-1;
            for(int s=0;s<8;s++)if(tp_sanc[s].loc==idx){found=s;break;}
            if(found>=0){
                bput(tp_sanc[found].name);bput((smask&(1u<<found))?" [OK]":" [  ]");
            }else{
                bput("Stone ");bnum(melody_count());bput("/8  Gifts ");bnum(present_count());bput("/177");
            }
            text(4,22,tl);
            txtnum(4,23,"#",5,idx+1);text(8,23,"/25  R Town  F Go");
            text(4,24,"L/R Page    Space Back");
        }
        for(int j=0;j<8&&j+start<length;j++){
            if(idx==start+j)text(4,5+2*j,">");
            text(6,5+2*j,sub==1?places[start+j]:battle_name(&BATTLES[start+j]));
        }
        return;
    }
    box(1,1,21,15);box(22,1,10,10);
    for(int j=0;j<6;j++){text(3,3+2*j,j==menu?">":" ");text(5,3+2*j,choices[j]);}
    text(5,13,story>=STONE?"Keepsakes":"Status   ");
    if(!goods&&(pp>=4||(poo_in_party()&&poo_pp>=5)))text(5,7,"PSI Lifeup    ");
    if(bike_rented)text(5,9,bike_riding?"Park bicycle  ":"Ride bicycle  ");
    int loc=(unsigned)location<ATLAS_LANDING_COUNT?location:0;
    box(1,16,30,4);
    if(story){
        const char *gt=story==TWOSON?twoson_goal_text():sharks_goal_text();
        text(5,3,"Go to objective");text(5,11,"Go home        ");
        text(3,17,gt?gt:goals[story]);
    }else{
        text(3,18,place_tips[loc]);
    }
    int lr=story?18:17;
    text(3,lr,places[loc]);txtnum(21,lr,"Stone ",27,melody_count());text(28,lr,"/8");
    text(24,2,setup_name(0));txtnum(24,4,"LV",27,level());txtnum(24,6,"HP",27,hp);
    txtnum(24,8,"PP",27,pp);
    if(skip_timer)txtnum(24,9,"Skp",28,(skip_timer+29)/30);
    else if(bike_riding)text(24,9,"Bike!");
    else if(teddy_hp)txtnum(24,9,"Ted",28,teddy_hp);
    box(1,20,30,7);txtnum(3,21,"Snacks",10,goods);txtnum(16,21,"Cash $",22,cash);
    if(poo_in_party()){
        txtnum(3,22,hero_tag(1,2),5,paula_hp);
        txtnum(10,22,hero_tag(2,2),12,jeff_hp);
        txtnum(17,22,hero_tag(3,2),19,poo_hp);
        txtnum(24,22,"L",25,poo_level());
    }else if(jeff_in_party()&&paula_in_party()){
        text(3,22,hero_tag(1,3));txtnum(7,22,"L",8,paula_level());txtnum(11,22,"H",12,paula_hp);
        text(16,22,hero_tag(2,3));txtnum(20,22,"L",21,jeff_level());txtnum(24,22,"H",25,jeff_hp);
    }else if(jeff_in_party()){
        text(3,22,setup_name(2));txtnum(9,22,"L",10,jeff_level());
        txtnum(13,22,"HP",16,jeff_hp);txtnum(20,22,"Rk",23,jeff_rockets);
    }else if(paula_in_party()){
        text(3,22,setup_name(1));txtnum(9,22,"L",10,paula_level());
        txtnum(13,22,"HP",16,paula_hp);txtnum(20,22,"PP",23,paula_pp);
    }else{
        txtnum(3,22,"Off +",8,hero_off(0));
        txtnum(16,22,"Def +",21,hero_def(0));
    }
    txtnum(3,23,"EXP",10,xp);txtnum(16,23,"Wins",22,victories);
    text(3,24,original_inks?"R 15-bit  L/R":"R 18-bit  L/R");
    text(17,24,shop_flavor_names[(unsigned)ui_flavor<5?ui_flavor:0]);
    text(3,25,"F Select     Space Cancel");
}
/* Plane A in a fight contains only the two command windows. Clear all
   32 visible columns of their rows, including any overhanging text.
   Leave enough of the winning turn to draw the next distortion frame. */
static COLD void erase_battle_ui(void){
    for(int y=1;y<28;y++){
        if(y==8)y=19;
        cell(0,y);
        __asm__ volatile(".rept 32\n move.w %0,(%1)\n .endr"
                         :: "d"((u16)0),"a"(&VD) : "memory","cc");
    }
}
static COLD void battle_action_hint(int honey){
    char hb[22];binit(hb,sizeof(hb));
    int who=(actor_turn==3&&poo_in_party())?3:(actor_turn==2&&jeff_in_party())?2:(actor_turn==1&&paula_in_party())?1:0;
    int need=0,have=0;
    if(action==3&&who&&!goods&&who!=2){need=4;have=who==3?poo_pp:paula_pp;}
    else if(who==3&&(action==1||action==2)){need=action==1?8:5;have=poo_pp;}
    else if(who==1&&action==1){need=4;have=paula_pp;}
    else if(!who&&(action==1||(action==2&&!honey&&!goods))){need=4;have=pp;}
    if(need&&have<need){
        bput("Need ");bnum(need);bput(" PP (");bnum(have);bput(")");
    }else if(action==0){
        int ow=hero_off(who);
        if(who==0&&story>=WINTERS_LAB&&ow<40)ow=40;
        if(who==2&&story>=DESERT_MINE&&ow<48)ow=48;
        bput(who==2?"Shoot Off+":"Bash Off+");bnum(ow);
    }else if(action==3&&who){
        if(goods){bput("Snack (");bnum(goods);bput(" left)");}
        else bput(who==2?"Free -> Halve hit":"4 PP -> Halve hit");
    }else if(who==3){
        bput(action==1?"8 PP -> Starstorm":"5 PP -> Party +32");
    }else if(who==2){
        if(action==1){bput("Rocket (");bnum(jeff_rockets);bput(" left)");}
        else bput("Inspect foe & tip");
    }else if(who==1){
        if(action==1)bput("4 PP -> PSI Freeze");
        else if(foe==54){bput("Pray (");bnum(giygas_prayers);bput("/4) Giygas!");}
        else bput("Miracle heal/beam");
    }else if(action==1){
        bput("4 PP -> PSI ");bput(setup_name(6));
    }else if(action==2){
        if(honey)bput("Entrance Belch!");
        else if(goods){bput("Snack (");bnum(goods);bput(" left)");}
        else bput("4 PP -> Heal +36");
    }else{
        bput(boss?"Boss: No escape!":"Flee to field");
    }
    text(3,6,hb);
}
static COLD void battle_ui(const char *msg,int dealt,int took){
    box(1,1,30,7);
    int hc=enemy_hp>=1000?23:24;
    text(2,2,battle_name(&BATTLES[foe]));txtnum(hc,2,"HP",hc+3,enemy_hp);
    text(3,4,msg);
    int honey=(foe==28&&(threed_flags&TF_HONEY)&&!belch_honey);
    if(dealt>=0){txtnum(3,6,"Hit",7,dealt);txtnum(14,6,"Taken",20,took);}
    else battle_action_hint(honey);
    if(paula_shield&&teddy_hp)text(25,6,"[S+T]");
    else if(paula_shield)text(25,6,"[SHD]");
    else if(teddy_hp)text(25,6,"[TED]");
    else txtnum(26,6,"T",27,battle_turn_no+1);
    box(1,19,30,8);
    int cmd_row=22;
    if(poo_in_party()){
        cmd_row=23;
        for(int w=0;w<4;w++){
            int c=2+w*7;
            text(c,20,actor_turn==w?">":" ");text(c+1,20,hero_tag(w,2));meter_draw_at(w,c+3,20);
            txtnum(c+1,21,w==2?"R":"P",c+2,w==0?pp:w==1?paula_pp:w==2?jeff_rockets:poo_pp);
        }
    }else if(jeff_in_party()&&paula_in_party()){
        cmd_row=23;
        for(int w=0;w<3;w++){
            int c=2+w*9;
            text(c,20,actor_turn==w?">":" ");text(c+1,20,hero_tag(w,3));meter_draw_at(w,c+4,20);
            txtnum(c+1,21,w==2?"Rk":"PP",c+4,w==0?pp:w==1?paula_pp:jeff_rockets);
        }
    }else if(jeff_in_party()){
        text(2,20,actor_turn==0?">":" ");text(3,20,setup_name(0));meter_draw_at(0,8,20);
        txtnum(12,20,"P",13,pp);
        text(16,20,actor_turn==2?">":" ");text(17,20,setup_name(2));meter_draw_at(2,22,20);
        txtnum(26,20,"Rk",28,jeff_rockets);
    }else if(paula_in_party()){
        text(2,20,actor_turn==0?">":" ");text(3,20,setup_name(0));meter_draw_at(0,8,20);
        txtnum(12,20,"P",13,pp);
        text(16,20,actor_turn==1?">":" ");text(17,20,setup_name(1));meter_draw_at(1,23,20);
        txtnum(27,20,"P",28,paula_pp);
    }else{
        text(3,20,setup_name(0));text(11,20,"HP");meter_draw();txtnum(20,20,"PP",23,pp);
    }
    if(actor_turn==3&&poo_in_party()){
        text(4,cmd_row,"Bash");text(17,cmd_row,"Starstorm");
        text(4,cmd_row+2,"Lifeup");text(17,cmd_row+2,(goods||poo_pp<4)?"Snack":"Shield");
    }else if(actor_turn==2&&jeff_in_party()){
        text(4,cmd_row,"Shoot");text(17,cmd_row,"Rocket");
        text(4,cmd_row+2,"Spy");text(17,cmd_row+2,goods?"Snack":"Guard");
    }else if(actor_turn==1&&paula_in_party()){
        text(4,cmd_row,"Bash");text(17,cmd_row,"Freeze");
        text(4,cmd_row+2,"Pray");text(17,cmd_row+2,(goods||paula_pp<4)?"Snack":"Shield");
    }else{
        text(4,cmd_row,"Bash");text(17,cmd_row,"PSI");
        text(4,cmd_row+2,honey?"Fly Honey":(goods||pp<4)?"Snack":"Lifeup");text(17,cmd_row+2,"Run away");
    }
    text(3+(action&1)*13,cmd_row+(action>>1)*2,">");
}
static COLD void fight(int i){
    scene_change();
    if(INFO(49))meteor_end_room();
    if(song_left){song_left=0;music(0);}
    bike_park();meter_start_at(0,hp);
    if(paula_in_party())meter_start_at(1,paula_hp);
    if(jeff_in_party())meter_start_at(2,jeff_hp);
    if(poo_in_party())meter_start_at(3,poo_hp);
    actor_turn=hp?0:(paula_in_party()&&paula_hp)?1:(jeff_in_party()&&jeff_hp)?2:3;
    battle_turn_no=0;belch_honey=0;giygas_prayers=0;last_smash=0;paula_shield=0;
    mode=FIGHT;foe=i;action=0;enemy_hp=BATTLES[i].hp;
    camx=camy=0;++serial;clear();no_sprites();
    raster_begin();
    apply_ui_flavor();
    if(!viewer)battle_ui(boss==3?road_round():"You engage the enemy!",-1,0);
}
static COLD int hit(int power,int defense,int speed,int target,int can_smash){
    if(can_smash)last_smash=0;
    unsigned roll=random8()*2u;
    if(battle_dodge(speed,target,roll))return 0;
    unsigned a=random8(),b=random8();
    int d=(int)battle_bash(power,defense,a,b);
    if(can_smash&&d>0&&((a^b)&15)==7){last_smash=1;d<<=1;}
    return d;
}
static COLD int hero_up(int w){
    return hero_active(w)&&(*hero_hp_ptr(w)||meter_value_at(w));
}
static COLD int next_actor(int from){
    for(int w=from;w<4;w++)if(hero_up(w))return w;
    return -1;
}
static COLD int bash_hit(int power,const Battle *b,int spd,const char **msg,int *plain){
    int d=hit(power,b->defense,spd,b->speed,1);
    if(!d)*msg="The enemy dodged!";
    else if(last_smash){*msg="SMAAAASH!!";++serial;}
    else *plain=1;
    return d;
}
static void meter_update(void){
    meter_tick_at(0,!hide_ui);
    if(paula_in_party())meter_tick_at(1,!hide_ui);
    if(jeff_in_party())meter_tick_at(2,!hide_ui);
    if(poo_in_party())meter_tick_at(3,!hide_ui);
    /* Reserve these inspection bytes for the HP reels. The target may
       reach zero while the displayed counter can still be rescued. */
    INFO(24)=meter_value_at(0);INFO(25)=hp;
    if(paula_in_party()||jeff_in_party()||poo_in_party()){
        if(paula_in_party()){INFO(26)=meter_value_at(1);INFO(27)=paula_hp;}
        if(jeff_in_party()){INFO(31)=meter_value_at(2);INFO(32)=jeff_hp;}
        if(poo_in_party()){INFO(35)=meter_value_at(3);INFO(36)=poo_hp;}
        int nxt=next_actor(0);
        if(!hero_up(actor_turn)&&nxt>=0){
            actor_turn=nxt;action=0;if(!hide_ui)battle_ui(battle_fmt_act(nxt," steps up!"),-1,0);
        }
        if(nxt>=0)return;
    }else if(hero_up(0))return;
    result_song=7;
    mode=RESULT;erase_battle_ui();box(1,1,30,6);
    text(3,3,jeff_in_party()&&paula_in_party()?"The whole party fell.":
             jeff_in_party()?battle_fmt_pair_fell(2):
             paula_in_party()?battle_fmt_pair_fell(1):battle_fmt_act(0," lost consciousness."));
    text(3,5,boss==3?"Retry this round.":"Try again at home.");
}
static COLD void battle_win(const Battle *b){
    /* Landing the winning hit stops pending damage at the visible
       counter. A completed heal always carries into the field. */
    victories++;cash+=b->money;
    int lmask=0,first_w=-1;
    for(int w=0;w<4;w++){
        if(!hero_active(w))continue;
        int *hp_p=hero_hp_ptr(w),*xp_p=hero_xp_ptr(w);
        if(*hp_p<meter_value_at(w))*hp_p=meter_value_at(w);
        int before=hero_level(w);
        *xp_p+=b->exp;if(*xp_p>65000)*xp_p=65000;
        if(hero_level(w)>before){
            *hp_p=hero_maxhp(w);
            if(w==0)pp=10;
            else if(w==1)paula_pp=paula_maxpp();
            else if(w==2){if(jeff_rockets<jeff_max_rockets())jeff_rockets=jeff_max_rockets();}
            else poo_pp=poo_maxpp();
            lmask|=1<<w;
            if(first_w<0)first_w=w;
        }
        if(!*hp_p)*hp_p=1; /* Jeff may win alone during Paula's abduction. */
    }
    int drop=b->item&&((random8()&127)<(1u<<b->drop_rate));
    int eq_drop=0;
    if(drop){
        const ShopItem *it=shop_item(b->item);
        if(it->kind&&it->kind!=ITEM_FOOD){
            char tmp[40];
            eq_drop=(it->kind==ITEM_WEAPON||it->kind==ITEM_ARMOR)&&find_gear_target(it)>=0;
            apply_item(b->item,0,tmp,sizeof(tmp));
        }else if(goods<99)goods++;
    }
    if(boss==1)story=RETURN_SONS;
    if(boss==2)story=GIANT_CLEAR;
    if(boss==3)++story;
    result_song=MUSIC_WON[foe];
    mode=RESULT;autosave=1;erase_battle_ui();box(1,1,30,9);
    text(3,2,last_smash?"SMAAAASH!! YOU WON!":"YOU WON!");
    txtnum(26,2,"T",27,battle_turn_no+1);
    txtnum(3,4,"EXP",7,b->exp);txtnum(14,4,"Cash $",20,b->money);
    txtnum(3,5,"Wallet $",11,cash);txtnum(19,5,"Wins ",24,victories);
    if(drop){text(3,6,eq_drop?"Equip":"Found");text(9,6,battle_item(b));}
    if(lmask){
        text(3,8,battle_fmt_lvl(first_w,hero_level(first_w),hero_maxhp(first_w)));
        int extra=lmask&~(1<<first_w);
        if(extra)text(3,7,battle_fmt_extra_lvl(extra));
    }else{
        int lv0=level();
        if(lv0<20&&(unsigned)xp<xp_table[lv0]){
            char nx[28];binit(nx,sizeof(nx));
            bput("Next LV in ");bnum(xp_table[lv0]-(unsigned)xp);bput(" EXP");
            text(3,8,nx);
        }else text(3,8,"Max LV reached!");
    }
}
static COLD void battle_heal_one(int who,int amt){
    int *p=hero_hp_ptr(who);
    int m=hero_maxhp(who);
    if(*p<meter_value_at(who))*p=meter_value_at(who);
    *p+=amt;if(*p>m)*p=m;
    meter_target_at(who,*p);
}
static COLD void battle_heal_all(int amt){
    for(int w=0;w<4;w++)if(hero_active(w))battle_heal_one(w,amt);
}
static COLD void turn(void){
    const Battle *b=&BATTLES[foe];int dmg=0;
    last_smash=0;
    const char *msg=battle_fmt_act(0," attacks!");
    int plain_msg=0;
    if(poo_in_party()&&actor_turn==3){
        msg=battle_fmt_act(3," strikes!");
        if(action==3){
            if(goods){
                goods--;battle_heal_one(most_hurt_hero(),32);
                msg=battle_fmt_act(3," shared a snack.");
            }else if(poo_pp>=4){
                poo_pp-=4;paula_shield=1;
                msg=battle_fmt_act(3," cast PSI Shield!");
            }else{battle_ui("No snacks left!",-1,0);return;}
        }else if(action==2){
            if(poo_pp<5){battle_ui("Not enough PP!",-1,0);return;}
            poo_pp-=5;battle_heal_all(32);
            msg=battle_fmt_act(3," cast PSI Lifeup!");
        }else if(action==1){
            if(poo_pp<8){battle_ui("Not enough PP!",-1,0);return;}
            poo_pp-=8;dmg=115+poo_level()*5+(random8()&31);
            msg="PSI Starstorm!";
            if(foe==47){dmg+=60;msg="Starstorm blasts Barf!";}
            else if(foe==36){dmg+=35;msg="Starstorm shatters chaos!";}
        }else{
            dmg=bash_hit(32+poo_level()*3+hero_off(3),b,10+poo_level(),&msg,&plain_msg);
        }
    }else if(jeff_in_party()&&actor_turn==2){
        msg=battle_fmt_act(2," fires pop gun!");
        if(action==3){
            if(goods){
                goods--;battle_heal_one(most_hurt_hero(),24);
                msg=battle_fmt_act(2," shared a snack.");
            }else{
                paula_shield=1;msg=battle_fmt_act(2," used Def. Shower!");
            }
        }else if(action==2){
            int is_hint=0;
            msg=battle_fmt_spy(foe,b,&is_hint);
            if(!is_hint)dmg=18+jeff_level()*2;
        }else if(action==1){
            if(!jeff_rockets){battle_ui("No rockets left!",-1,0);return;}
            jeff_rockets--;dmg=70+jeff_level()*4+(random8()&15);
            msg=battle_fmt_act(2," fired Bottle Rocket!");
            if(foe==8||foe==37||foe==50){dmg+=40;msg="Rocket overloads the mech!";}
        }else{
            int jw=hero_off(2);if(story>=DESERT_MINE&&jw<48)jw=48;
            dmg=bash_hit(12+jeff_level()*2+jw,b,8+jeff_level(),&msg,&plain_msg);
        }
    }else if(paula_in_party()&&actor_turn==1){
        msg=battle_fmt_act(1," attacks!");
        if(action==3){
            if(goods){
                goods--;battle_heal_one(most_hurt_hero(),24);
                msg=battle_fmt_act(1," shared a snack.");
            }else if(paula_pp>=4){
                paula_pp-=4;paula_shield=1;msg=battle_fmt_act(1," cast PSI Shield!");
            }else{battle_ui("No snacks left!",-1,0);return;}
        }else if(action==2){
            if(foe==54){
                ++giygas_prayers;
                static const char *const pmsg[4]={
                    "Mom & Tracy prayed!",
                    "Runaway Five prayed!",
                    "Saturn Valley prayed!",
                    "YOUR PRAYER HIT GIYGAS!"
                };
                msg=pmsg[giygas_prayers<=4?giygas_prayers-1:3];
                dmg=giygas_prayers>=4?enemy_hp:2500;
                battle_heal_all(40);
            }else if(random8()&1){
                battle_heal_all(18);
                pp+=3;if(pp>10)pp=10;
                paula_pp+=4;if(paula_pp>paula_maxpp())paula_pp=paula_maxpp();
                if(poo_in_party()){poo_pp+=4;if(poo_pp>poo_maxpp())poo_pp=poo_maxpp();}
                msg=battle_fmt_act(1," prayed! Warm light!");
            }else{
                dmg=24+paula_level()*3+(random8()&7);
                msg=battle_fmt_act(1," prayed! Golden flash!");
            }
        }else if(action==1){
            if(paula_pp<4){battle_ui("Not enough PP!",-1,0);return;}
            paula_pp-=4;dmg=34+paula_level()*4+(random8()&7);msg="PSI Freeze!";
            if(foe==21){dmg+=26;msg="PSI Freeze! Mondo shivers!";}
            else if(foe==30){dmg+=28;msg="PSI Freeze! Weak spot hit!";}
            else if(foe==43){dmg+=32;msg="PSI Freeze! Kraken chills!";}
            else if(foe==48){dmg+=30;msg="PSI Freeze chills the storm!";}
            else if(foe==52){dmg+=36;msg="PSI Freeze! Carbon chills!";}
        }else{
            dmg=bash_hit(6+paula_level()*2+hero_off(1),b,6+paula_level(),&msg,&plain_msg);
        }
    }else{
        if(action==3){
            if(boss){battle_ui("There is no escape!",-1,0);return;}
            if(party_wiped()){
                battle_ui("Recover before escaping!",-1,0);return;
            }
            land(x,y);return;
        }
        if(action==2&&foe==28&&(threed_flags&TF_HONEY)&&!belch_honey){
            belch_honey=1;msg=battle_fmt_act(0," tossed Fly Honey!");
        }else if(action==2){
            if(goods){
                goods--;battle_heal_one(most_hurt_hero(),24);msg=battle_fmt_act(0," ate a snack.");
            }else if(pp>=4){
                pp-=4;battle_heal_one(most_hurt_hero(),36);msg=battle_fmt_act(0," cast PSI Lifeup!");
            }else{battle_ui("No snacks left!",-1,0);return;}
        }else if(action==1){
            if(pp<4){battle_ui("Not enough PP!",-1,0);return;}
            pp-=4;dmg=28+level()*4+(random8()&7);msg=battle_fmt_psi(0);
            if(foe==53&&(finale_flags&FN_FLYING)){dmg+=200;msg=battle_fmt_psi(1);}
        }else{
            if(foe==53&&(finale_flags&FN_FLYING)){
                dmg=240+(random8()&31);msg="Flying Man lends courage!";
            }else{
                int nw=hero_off(0);if(story>=WINTERS_LAB&&nw<40)nw=40;
                dmg=bash_hit(7+level()*2+nw,b,5+level(),&msg,&plain_msg);
            }
        }
        if(foe==6&&dmg){
            if(action==1){
                if(ants){ants=0;fight_sprites();msg="PSI sweeps the Antoids!";}
                dmg+=12;
            }else if(action==0){
                if(ants){--ants;fight_sprites();msg="An Antoid fell!";}
                dmg+=12;
            }
        }
        if(boss==1){dmg+=48;msg="Buzz Buzz assists!";}
    }
    if(foe==54&&(actor_turn!=1||action!=2)&&dmg){dmg=0;msg="You can't grasp its form!";}
    enemy_hp-=dmg;
    if(enemy_hp<=0){battle_win(b);return;}
    int nxt=next_actor(actor_turn+1);
    if(nxt>=0){actor_turn=nxt;action=0;battle_ui(msg,dmg,0);return;}
    if(actor_turn){int f=next_actor(0);if(f>=0)actor_turn=f;action=0;}
    ++battle_turn_no;
    /* Mr. Carpainter's lightning crashes every other turn. Paula's Franklin
       badge reflects the bolt straight back at him for heavy damage. */
    if(foe==18&&(battle_turn_no&1)){
        if(paula_flags&PF_BADGE){
            int bounce=72+(random8()&15);
            enemy_hp-=bounce;
            if(enemy_hp<=0){--battle_turn_no;battle_win(b);return;}
            battle_ui("Franklin badge reflected!",dmg+bounce,0);return;
        }
        int bolt=34+(random8()&15);
        hp-=bolt;if(hp<0)hp=0;meter_target_at(0,hp);
        battle_ui(hp?"Carpainter calls lightning!":"Mortal hit! Act quickly!",dmg,bolt);return;
    }
    /* Runaway Five burst in on Turn 3 to unplug Clumsy Robot! */
    if(foe==37&&battle_turn_no>=3){
        enemy_hp-=360;
        if(enemy_hp<=0){--battle_turn_no;battle_win(b);return;}
        battle_ui("Runaway Five unplugged it!",dmg+360,0);return;
    }
    /* Master Belch is completely entranced once fed the Jar of Fly Honey. */
    if(foe==28){
        if(belch_honey){
            battle_ui("Belch gobbles Fly Honey!",dmg,0);return;
        }
        enemy_hp+=40;if(enemy_hp>b->hp)enemy_hp=b->hp;
        msg="Belch burps toxic slime!";
    }
    int n_up=hero_up(0),p_up=hero_up(1),j_up=hero_up(2),o_up=hero_up(3);
    int who=0;
    if(o_up&&((!n_up&&!p_up&&!j_up)||(random8()&3)==3))who=3;
    else if(j_up&&((!n_up&&!p_up)||(random8()%3)==2))who=2;
    else if(p_up&&(!n_up||(random8()&1)))who=1;
    int lv=hero_level(who);
    int loss=hit(b->offense,3+lv+hero_def(who),b->speed,5+lv,0);
    if(boss==1)loss>>=2;
    if(foe==6)loss=(loss+4)/5+ants;
    if(foe>=19)loss=(loss+1)/2;
    if(foe==53&&(finale_flags&FN_FLYING))loss=(loss+2)/3;
    if(paula_shield){loss=(loss+1)>>1;paula_shield=0;INFO(65)=1;}
    if(teddy_hp&&loss&&foe!=54){
        if(teddy_hp>loss){
            teddy_hp-=loss;autosave=1;
            battle_ui("Teddy bear blocked the hit!",dmg,0);return;
        }
        teddy_hp=0;autosave=1;
        battle_ui("Teddy bear was torn apart!",dmg,0);return;
    }
    if(plain_msg)msg=loss?enemy_attack_msg(foe):"Dodged the enemy's strike!";
    int *hp_target=hero_hp_ptr(who);
    *hp_target-=loss;if(*hp_target<0)*hp_target=0;meter_target_at(who,*hp_target);
    battle_ui(*hp_target?msg:(who?battle_fmt_act(who," took a mortal hit!"):"Mortal hit! Act quickly!"),dmg,loss);
}
static COLD void control_menu(unsigned pressed){
    if(!pressed)return;
    ++serial;
    if(sub==10){shop_control(pressed);return;}
    if(sub==11){atm_control(pressed);return;}
    if(sub==12){status_control(pressed);return;}
    if(sub>=4){view_control(pressed);return;}
    if(sub==3){
        if((pressed&LEFT)&&story>=GIANT_SONG)stone_screen(0);
        else if((pressed&RIGHT)&&(threed_flags&TF_MELODY2))stone_screen(1);
        else if((pressed&DOWN)&&(saturn_flags&SF_MELODY3))stone_screen(2);
        else if(pressed&UP){
            /* Cycle backwards through recorded melodies 4..8, skipping
             * gaps in older saves. After a direct selection start at 8. */
            const u8 recorded[]={dalaam_flags&DF_MELODY4,dalaam_flags&DF_MELODY5,
                scaraba_flags&SCF_MELODY6,lumine_flags&LF_MELODY7,lumine_flags&LF_MELODY8};
            int pick=active_melody;
            for(int i=0;i<5;i++){
                pick=pick<=3?7:pick-1;
                /* Keep the three-bit range visible to m68k GCC so the
                 * score loader avoids a postincrement/index alias. */
                if(recorded[pick-3]){stone_screen(pick&7);break;}
            }
        }
        else if((pressed&OK)&&story>=PICTURE)review_photo();
        else if((pressed&DUEL)&&has_map)open_map();
        else if(pressed&MENU_KEY){sub=12;status_draw();}
        else if(pressed&BACK){sub=0;draw_menu();}
        return;
    }
    if(!sub&&(pressed&DUEL)){
        sprite_mode(!original_inks);draw_menu();return;
    }
    if(sub==1&&(pressed&DUEL)){
        location=location<13?13:((unsigned)(location+1)<ATLAS_LANDING_COUNT?location+1:0);
        draw_menu();return;
    }
    if(sub==2&&(pressed&DUEL)){
        for(int k=1;k<=BATTLE_COUNT;k++){
            int nxt=(foe+k)%BATTLE_COUNT;
            if(SHOP_FOE_SPY[nxt]){foe=nxt;break;}
        }
        draw_menu();return;
    }
    if(!sub&&(pressed&(LEFT|RIGHT))){
        cycle_flavor(pressed&RIGHT?1:4);
        draw_menu();return;
    }
    int step=(sub==1||sub==2)&&(pressed&(LEFT|RIGHT))?8:1;
    int delta=(!!(pressed&(DOWN|RIGHT))-!!(pressed&(UP|LEFT)))*step;
    int length=sub==1?ATLAS_LANDING_COUNT:sub==2?BATTLE_COUNT:6;
    int *idx=sub==1?&location:sub==2?&foe:&menu;
    *idx+=delta;
    if(*idx<0)*idx=step>1?0:length-1;
    if(*idx>=length)*idx=step>1?length-1:0;
    if(pressed&(BACK|MENU_KEY)){
        if(sub)sub=0;
        else{clear();mode=WALK;return;}
    }else if(pressed&OK){
        if(sub==1){warp(location);return;}
        if(sub==2){fight(foe);return;}
        if(story&&menu==0){goal();return;}
        if(menu<2)sub=menu+1;
        else if(menu==2){
            field_heal_action();
            return;
        }else if(menu==3&&bike_rented){bike_toggle();return;}
        else if(menu==3){style^=1;autosave=1;mode=WALK;clear();return;}
        else if(menu==4){warp(story?LAND_BEDROOM:0);return;}
        else if(story>=STONE)sub=3;
        else{sub=12;status_draw();return;}
    }
    draw_menu();
}
#include "viewer.h"
static COLD int pending_result(void){
    /* Carpainter awards the key at the end of his victory dialogue. */
    if(pending==PL_KEY_GET)return RESULT_TAG+5;
    return mode==RESULT&&boss>=4&&hp?RESULT_TAG+boss:0;
}
static COLD void battle_defeat_respawn(void);
static COLD void chapter_result(void){
    if(boss>=26){sharks_result();return;}
    if(party_wiped()){battle_defeat_respawn();return;}
    if(boss>=24)finale_result();
    else if(boss>=22)lumine_result();
    else if(boss>=18)scaraba_result();
    else if(boss>=16)dalaam_result();
    else if(boss>=12)fourside_result();
    else if(boss>=10)saturn_result();
    else if(boss>=8)threed_result();
    else paula_result();
}
static COLD void battle_defeat_respawn(void){
    party_full_heal();
    static const struct { u8 st,loc; u16 rx,ry; } resp[]={
        {PAST_PREP,LAND_LOST_UNDERWORLD,6032,272},
        {MAGICANT_REALM,LAND_ONETT,6016,4536},
        {UNDERWORLD_TREK,LAND_LOST_UNDERWORLD,2600,2808},
        {LUMINE_TALK,LAND_TENDA_VILLAGE,152,416},
        {PINK_CLOUD,LAND_DALAAM,4560,3592},
        {DARKNESS_BARF,LAND_DEEP_DARKNESS,5632,7168},
        {PYRAMID_BOSS,LAND_SCARABA,1216,4208},
        {SCARABA_SAIL,LAND_SUMMERS,6944,2872},
        {SEWER_RAT,LAND_FOURSIDE,3944,4120},
        {DALAAM_MU,LAND_DALAAM,4560,3592},
        {SUMMERS_CAKE,LAND_SUMMERS,4432,2824},
        {WINTERS_LAB,LAND_WINTERS,320,4896},
        {FOURSIDE_TOPOLLA,LAND_FOURSIDE,3040,4040},
        {DESERT_MINE,LAND_DUSTY_DUNES_DESERT,1280,10008},
        {SATURN_VISIT,LAND_SATURN_VALLEY,272,7776},
        {THREED_TOWN,255,5536,9008},
        {CHAOS_DEBT,255,1408,6560},
        {HAPPY_VILLAGE,255,3752,8144},
        {TWOSON,255,1408,6560},
    };
    for(unsigned i=0;i<sizeof(resp)/sizeof(resp[0]);i++){
        if(story>=resp[i].st){
            if(resp[i].loc!=255)location=resp[i].loc;
            land(resp[i].rx,resp[i].ry);
            return;
        }
    }
    warp(LAND_BEDROOM);
}
static COLD void draw_chapter_banner(void){
    if(story){
        const char *bn="Onett  /  Day";
        if(story==KNOCK)bn="Someone's knocking";
        else if(night_time())bn="Onett  /  Night";
        else{
            static const struct { u8 lo,hi; const char *name; } banners[]={
                {ENDING_HOME,255,"Onett / Finale"},
                {PAST_PREP,255,"Cave of the Past"},
                {MAGICANT_REALM,MAGICANT_REALM,"Magicant / Eden"},
                {UNDERWORLD_TREK,255,"Lost Underworld"},
                {LUMINE_TALK,255,"Lumine Hall"},
                {PINK_CLOUD,255,"Pink Cloud"},
                {TENDA_SHYNESS,255,"Tenda Village"},
                {DARKNESS_BARF,255,"Deep Darkness"},
                {PYRAMID_BOSS,255,"Scaraba / Pyramid"},
                {SCARABA_SAIL,SCARABA_SAIL,"Summers / Sea"},
                {DALAAM_MU,255,"Dalaam / Sewers"},
                {SUMMERS_CAKE,SUMMERS_CAKE,"Summers"},
                {WINTERS_LAB,255,"Winters"},
                {MOONSIDE_ENTER,MOONSIDE_ENTER,"Fourside / Moonside"},
                {FOURSIDE_TOPOLLA,255,"Fourside"},
                {DESERT_MINE,255,"Dusty Dunes Desert"},
                {SATURN_VISIT,255,"Saturn Valley"},
                {THREED_TOWN,255,"Threed"},
                {LILLIPUT_CAVE,MONDO_CLEAR,"Lilliput Steps"},
                {HAPPY_VILLAGE,CABIN_KEY,"Happy-Happy"},
                {VALLEY_PATH,VALLEY_PATH,"Peaceful Rest"},
                {TWOSON,255,"Twoson"},
            };
            for(unsigned i=0;i<sizeof(banners)/sizeof(banners[0]);i++){
                if(story>=banners[i].lo&&story<=banners[i].hi){bn=banners[i].name;break;}
            }
        }
        box(5,2,22,3);text(7,3,bn);
        const char *gt=story==TWOSON?twoson_goal_text():sharks_goal_text();
        box(1,23,30,4);text(3,24,gt?gt:goals[story]);text(3,25,has_map?"F Check    R Town Map":"F Check    R Jump ahead");
    }else{
        box(6,2,20,3);text(8,3,"Phase Distorter");
        box(1,23,30,4);text(3,24,"WASD Move    F Talk/Check");text(3,25,"E Menu       R Battle");
    }
}
static COLD void update(unsigned keys,unsigned edge){
    if(song_left&&!--song_left)music(0);
    if(viewer){viewer_tick(edge);raster_tick();return;}
    int check=(mode==WALK||mode==INTRO)&&(edge&OK);
    if(bike_riding&&check){bike_bell();check=0;}
    if(cool)cool--;
    if(wake){
        if(edge||!--wake){wake=0;clear();mode=WALK;cool=10;++serial;}
    }else if(mode==TALK){
        if(page_typing){
            if(edge&(BACK|OK|MENU_KEY)){++serial;page_finish();}
            else page_step();
        }else if(question){
            if(edge&(UP|DOWN|LEFT|RIGHT)){answer^=1;++serial;show_question();}
            if(edge&(OK|MENU_KEY)){++serial;advance_speech();}
        }else if(edge&(BACK|OK|MENU_KEY)){
            ++serial;
            if((edge&BACK)&&asks_question()){
                while(!question)advance_speech();
            }else{
                if(edge&BACK)speech=0;
                advance_speech();
            }
        }
    }else if(mode==MENU)control_menu(edge);
    else if(mode==RESULT){
        if(edge&(OK|BACK|MENU_KEY)){
            if(boss==3)road_result();
            else if(boss>=4)chapter_result();
            else if(party_wiped()){
                battle_defeat_respawn();
            }else {land(x,y);if(boss==1&&story==RETURN_SONS)say(night_event(6));}
            boss=0;
        }
    }else if(mode==FIGHT){
        meter_update();
        if(mode!=FIGHT){raster_tick();return;}
        if((edge&MENU_KEY)||hide_ui){
            if(edge){hide_ui^=1;
                if(hide_ui)erase_battle_ui();else battle_ui(battle_fmt_prompt(actor_turn),-1,0);}
        }else{
        /* Resolve simultaneous presses before drawing the command boxes.
           The turn or cancel message supersedes the cursor prompt. */
        if(edge&DUEL)stock^=1;
        if(edge&(UP|DOWN|LEFT|RIGHT)){
            if(edge&(UP|DOWN))action^=2;
            if(edge&(LEFT|RIGHT))action^=1;
            ++serial;
        }
        if(edge&OK){++serial;turn();}
        else if(edge&BACK){
            if((poo_in_party()&&actor_turn==3)||(jeff_in_party()&&actor_turn==2)||(paula_in_party()&&actor_turn==1)){
                action=3;battle_ui("Share a snack?",-1,0);
            }else{action=3;battle_ui("Run from the fight?",-1,0);}
        }else if(edge&(UP|DOWN|LEFT|RIGHT)){
            int who=(poo_in_party()&&actor_turn==3)?3:
                    (jeff_in_party()&&actor_turn==2)?2:
                    (paula_in_party()&&actor_turn==1)?1:0;
            battle_ui(battle_fmt_prompt(who),-1,0);
        }else if(edge&DUEL)battle_ui(motion_label(),-1,0);
        }
    }else if(performance){
        if(performance>=40)threed_step();
        else if(performance>=20)road_step();
        else chapter_step();
    }else{
        /* Keep the shortcut banner on screen if R starts a transfer. */
        if(mode==INTRO&&(keys||frames>=76)&&!(edge&DUEL)){clear();mode=WALK;}
        if(edge&MENU_KEY){mode=MENU;sub=0;menu=0;draw_menu();++serial;}
        else if(edge&DUEL){if(has_map)open_map();else if(story)goal();else fight(victories%4);}
        else step(keys);
    }
    if(story)events();
    if(performance==PHOTO_SHOT&&action_tick>=10){
        if(action_tick==10)snapshot();
    }else if(mode==MENU&&sub>=4){
        if(sub==4)townmap_tick(x,y);
    }else if(mode>=FIGHT){
        raster_tick();
    }else{
        field(x,y,restore);restore=0;
        render_cast(mode==WALK&&check&&!cool&&!performance);
        if(restore){field(x,y,1);restore=0;render_cast(0);}
    }
    if(autosave)save();
}
static __attribute__((noinline,noclone)) void wait_frame(unsigned last){
    unsigned interval=2-(unsigned)cinematic;
    __asm__ volatile("" : "+d"(interval));
    __asm__ volatile(".global idle_begin\nidle_begin:" ::: "memory");
    while((u8)(BTN(3)-last)<interval){}
    __asm__ volatile(".global idle_end\nidle_end:" ::: "memory");
}
#include "transition.h"
#include "sunrise.h"
static COLD void stone_screen(int which){
    scene_change();clear();no_sprites();song_left=0;music(0);
    threed_load_melody(which);
    /* Sound Stone uses the source's two 4bpp planes and independent
       7/4-tick palette clocks. Neither artwork uses a distortion. */
    int old=stock;stock=0;
    load_planes(stone_layers,0);
    stone_sprites(0);
    raster_layers(stone_layers,0);
    if(reveal_pending)scene_reveal();
    cinematic=1;
    unsigned last=BTN(3);
    for(int t=0;t<312;t++){
        if(t)raster_layers(stone_layers,0);
        if(t&&t%15==0)stone_sprites(t);
        music((t&1)?3:4);
        publish(MENU,x,y);
        wait_frame(last);last=BTN(3);
    }
    music(0);stock=old;scene_change();raster_end();
    clear();field(x,y,1);render_cast(0);draw_menu();prev=read_buttons();
}
#include "attract.h"
#include "prelude.h"
#include "meteor.h"
#include "gallery.h"
void start(void){
    int entry=0;
    sprite_mode(INFO(50)==1);
    /* Only the two explicit historical presentation modes opt out. */
    smooth_fades=INFO(49)!=2&&INFO(49)!=3;
    if(INFO(49)){
        cinematic=1;
        entry=INFO(49)==8?1:pre_boot();
        INFO(48)=1;
        pre_black();
        for(int i=0;i<64;i++)CACHE[i]=0;
        BTN(3)=0;
    }
    load();init_video();rng=0x1949;restore=1;mode=INTRO;if(!boss)save();trail_reset();
    if(INFO(48)==5)sprite_gallery();
    if(boss){
        /* The rewards are already banked. Resume only the field event. */
        reveal_pending=smooth_fades;
        chapter_result();boss=0;save();
    }else if(entry==1){
        meteor_play();
        apply_ui_flavor();
        save();
    }else if(story>=COP_ONE&&story<=RADIO_CALL){
        mode=WALK;clear();road_resume();
    }else if(entry==2){
        mode=WALK;clear();wake=0;
    }else{
        draw_chapter_banner();
    }
    cinematic=0;
    /* Preserve v0.7-0.8 scripted inputs 10..19 and 20..29. Wider ranges
       are disjoint so expanding the roster never changes an old replay. */
    unsigned key=INFO(48);
    if(key==4||(key>=10&&key<30)||(key>=40&&key<80)||
            (key>=80&&key<120)||(key>=120&&key<160)||
            (key>=160&&key<200)||(key>=200&&key<240)){
        viewer=1;reveal_pending=1;
        stock=(key>=20&&key<30)||(key>=60&&key<80)||(key>=120&&key<160)||key>=200;
        int pick=key==4?3:key>=200?40+(key-200):key>=160?40+(key-160):
                 key>=120?key-120:key>=80?key-80:key>=40?(key-40)%20:(key-10)%10;
        if(pick>=BATTLE_COUNT)pick=0;
        fight(pick);
        if(key==4)viewer_title();
    }
    /* The meteor sequence already hands over a fully lit bedroom. */
    reveal_pending=smooth_fades&&entry!=1;
    unsigned last=BTN(3);
    for(;;){
        unsigned keys=read_buttons();
        unsigned edge=keys&~prev;prev=keys;
        update(keys,edge);
        /* A patrol checked with F can start a fight inside render_cast. */
        if(raster_live&&!raster_clock)raster_tick();
        if(take_pan){
            sunrise();
            last=BTN(3);
        }else if(reveal_pending){
            scene_reveal();
            last=BTN(3);
        }
        INFO(12)=story;INFO(13)=performance;INFO(14)=pending;
        INFO(15)=question;INFO(16)=answer;INFO(17)=sub;INFO(18)=has_map;
        INFO(28)=threed_flags;INFO(29)=active_melody;
        INFO(30)=saturn_flags;INFO(33)=belch_honey;INFO(34)=fourside_flags;INFO(37)=dalaam_flags;INFO(38)=scaraba_flags;INFO(39)=lumine_flags;INFO(40)=finale_flags;INFO(41)=giygas_prayers;
        /* Read-only observations for controller-driven campaign checks.
         * 48..50 are the existing launcher settings. */
        INFO(42)=actor_turn;INFO(43)=action;INFO(44)=cool;INFO(45)=wake;
        INFO(46)=pp;INFO(47)=paula_pp;INFO(51)=jeff_rockets;
        INFO(52)=poo_pp;INFO(53)=goods;
        INFO(54)=story==EARTHBOUND_END&&mode==TALK&&!pending&&speech&&!*speech;
        INFO(57)=ui_flavor;INFO(58)=eq_weapon[0];INFO(59)=eq_armor[0];
        INFO(60)=bank_cash>>8;INFO(61)=bank_cash&255;INFO(62)=last_service;
        INFO(63)=last_smash;INFO(64)=page_typing;INFO(66)=skip_timer>255?255:skip_timer;
        cinematic=raster_live;
        if(raster_live&&!(raster_clock&1))music(3);
        publish(mode,x,y);
        if(raster_live)music(0);
        else if(!viewer&&mode==WALK&&!performance&&!take_pan)breeze();
        wait_frame(last);
        last=BTN(3);
    }
}



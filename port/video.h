/* Dual-video board. No host rendering code in the game. */
#include <stdint.h>
#define CAST_BASE 0x9a0000UL
#define DIALOGUE_BASE 0x9c4000UL
#define PAULA_BASE 0x600000UL
#define SATURN_BASE 0x6d8000UL
#define FOURSIDE_BASE 0x6e0000UL
#define DALAAM_BASE 0x6e8000UL
#define THREED_BASE 0x7e8000UL
#define SCARABA_BASE 0x7f4000UL
#define LUMINE_BASE 0x7f8000UL
#define FINALE_BASE 0x7fc000UL
#define BATTLE_BASE 0xf20000UL
#define NIGHT_BASE 0x9e0000UL
#define NIGHT_DIALOGUE_BASE 0x9f0000UL
#include "atlas.h"
#include "cast.h"
#include "battle.h"
#include "dialogue.h"
#include "night.h"
#include "night_dialogue.h"
#include "growth.h"
#include "font.h"
#include "shops_data.h"

typedef uint8_t u8;
typedef uint16_t u16;
typedef uint32_t u32;
#define COLD __attribute__((noinline,optimize("Os","no-tree-loop-distribute-patterns")))
#define B(addr) (*(volatile u8 *)(addr))
#define W(addr) (*(volatile u16 *)(addr))
#define L(addr) (*(volatile u32 *)(addr))
#define VD W(0xc00000)
#define VC W(0xc00004)
#define VCE(n) B(0x230000+(n))
#define PCERAM(n) B(0x200000+(n))
#define ZRAM(n) B(0x210000+(n))
#define BTN(n) B(0x500000+(n))
#define INFO(n) B(0x100000+(n))
/* Read directions and buttons as usual. Writes at the same addresses
 * select independent gains on the paired DAC inputs to the board mixer. */
static int smooth_fades;
static void gains(unsigned vce,unsigned vdp){
    BTN(0)=vce;
    BTN(1)=vdp;
}
static void exposure(unsigned value){gains(value,value);}
static unsigned rise(int t,int span){
    if(t<=0)return 0;
    if(t>=span)return 255;
    return (255*t+span/2)/span;
}
#define SVP(n) W(0x410000+4*(n))
#define SAT 0xfc00
#define PLANE 0xc000
#define UI 0x6000
#define SAVE ((volatile u16 *)0x5f0000)
static int mag(int x){return x<0?-x:x;}
static void copy32(volatile u32 *dst,const u32 *src,unsigned n){
    /* Keep source and destination on distinct address registers. GCC 16
       folded them together in MOVE.L (An)+,d(An,Dn), shifting the BAT. */
    while(n--) __asm__ volatile ("move.l (%0)+,(%1)+" : "+&a"(src), "+&a"(dst) :: "memory");
}
static void vram(int addr){
    VC=0x4000|(addr&0x3fff);
    VC=addr>>14;
}
static void putdata(const u32 *p,int n){
    while(n--) {u32 v=*p++; VD=v>>16;VD=v;}
}
static void palette(unsigned start,const u16 *p,unsigned n){
    VCE(2)=start;VCE(3)=start>>8;
    while(n--){u16 v=*p++;VCE(4)=v;VCE(5)=v>>8;}
}
enum {MOM=1,HILL,HOME,KNOCK,CHANGE,CALL,PICKY,BUZZ,VISITOR,RETURN_SONS,
      FAREWELL,STONE,MORNING,PICTURE,TOWN_MAP,GIANT_CAVE,GIANT_LEDGE,GIANT_CLIMB,GIANT_CLEAR,GIANT_SONG,
      SUMMONED,COP_ONE,COP_TWO,COP_THREE,COP_FOUR,STRONG,RADIO_CALL,ROAD_OPEN,SOUTH_ROAD,TWOSON,
      PARK_CALL,PENCIL_KIT,VALLEY_PATH,HAPPY_VILLAGE,CABIN_BADGE,CABIN_KEY,PAULA_SAVED,PAULA_HOME,
      LILLIPUT_CAVE,MONDO_CLEAR,CHAOS_DEBT,BUS_READY,THREED_TOWN,THREED_TENT_CLEAR,
      JEFF_CRASH,SATURN_VISIT,WATERFALL_KEY,BELCH_BASE,BELCH_CLEAR,MILKY_CLEAR,MILKY_SONG,
      DESERT_MINE,DESERT_DIAMOND,FOURSIDE_TOPOLLA,DEPT_BLACKOUT,
      MOONSIDE_ENTER,MONOTOLI_TOWER,MONOTOLI_RESCUE,FOURSIDE_CLEAR,
      WINTERS_LAB,RAINY_CLEAR,SUMMERS_CAKE,DALAAM_MU,SEWER_RAT,MAGNET_CLEAR,DALAAM_CLEAR,
      SCARABA_SAIL,PYRAMID_BOSS,DARKNESS_BARF,TENDA_SHYNESS,PINK_CLOUD,PINK_CLEAR,SCARABA_CLEAR,
      LUMINE_TALK,LUMINE_HALL_CLEAR,UNDERWORLD_TREK,FIRE_CLEAR,LUMINE_CLEAR,
      MAGICANT_REALM,PAST_PREP,GIYGAS_LAIR,ENDING_HOME,EARTHBOUND_END};
static int story,paula_flags,threed_flags,saturn_flags,fourside_flags,dalaam_flags,scaraba_flags,lumine_flags,finale_flags,sharks_flags;
static int night_time(void){return story&&story<MORNING;}
static int group,variant,camx,camy,lasttx,lastty;
#include "color.h"
static const CastPose *poses;
static const CastNPC *people;
static const u16 *cells;
static u32 artbank;
static int ui_flavor;
static void apply_ui_flavor(void){
    int f=(unsigned)ui_flavor<5?ui_flavor:0;
    VC=0xc060;VC=0;
    for(int j=0;j<7;j++)VD=shop_flavors[f][j];
}
static void init_video(void){
    int dark=night_time();
    poses=dark?NIGHT_POSES:CAST_POSES;
    people=dark?NIGHT_NPCS:CAST_NPCS;
    cells=dark?NIGHT_CELLS:CAST_CELLS;
    artbank=dark?NIGHT_BASE:CAST_BASE;
    VC=0x8f02; VC=0x857e; VC=0x8230;
    for(int i=0;i<8;i++)actor_sector[i]=0;
    apply_ui_flavor();
    vram(0);putdata(font,1024);
}
static void clear(void){
    vram(PLANE);
    for(int j=0;j<64*28;j++) VD=0;
}
static void cell(int x,int y){vram(PLANE+128*y+2*x);}
static COLD void box(int x,int y,int w,int h){
    for(int j=0;j<h;j++){
        cell(x,y+j);
        int a=UI+1+((!j)?0:(j==h-1?6:3));
        VD=a;
        /* A four-member battle redraws 15 rows on a command tick.
           Stream the 28 interior cells without a branch per tile. */
        if(w==30){
            __asm__ volatile(".rept 28\n move.w %0,(%1)\n .endr"
                             :: "d"((u16)(a+1)),"a"(&VD) : "memory","cc");
        }else for(int k=2;k<w;k++)VD=a+1;
        VD=a+2;
    }
}
static COLD void text(int x,int y,const char *s){
    cell(x,y);while(*s && x++<32)VD=UI|((unsigned)*s++&127);
}
static COLD void number(int x,int y,unsigned n){
    char temp[11]; char *p=&temp[10];*p=0;
    do{*--p='0'+(n%10);n/=10;}while(n);
    text(x,y,p);
}
static COLD void txtnum(int x,int y,const char *s,int nx,unsigned n){
    text(x,y,s);number(nx,y,n);
}
static const u16 *flips,*blocks;
/* After flag 104, the three barricade blocks below the hill have
 * replacements. Collision and art must use the same block choice. */
static unsigned field_block(int wx,int wy){
    unsigned b=atlas_block_id(wx,wy);
    if(!night_time()&&(unsigned)(wx-2720)<96&&(unsigned)(wy-608)<32&&b>=1&&b<=3)b+=3;
    if((threed_flags&32)&&atlas_group(wx,wy)==3&&b>=1&&b<=24){
        static const u8 grass[24]={
            25,25,25,26,27,28,26,25,29,28,28,29,25,26,26,27,30,26,25,28,26,25,25,25
        };
        b=grass[b-1];
    }
    return b;
}
static unsigned field_collision(int wx,int wy){
    if(!atlas_inside(wx,wy))return 0xc0;
    if(story&&story<ROAD_OPEN&&wx>=1648&&wx<1768&&wy>=2000&&wy<2008)return 0xc0;
    if(story>=TWOSON&&!(paula_flags&4)&&wx>=4624&&wx<4672&&wy>=1392&&wy<1408)return 0xc0;
    unsigned i=(atlas_tileset(atlas_group(wx,wy))<<10)+field_block(wx,wy);
    return ATLAS_COLLISIONS[ATLAS_COLLISION_OFFSETS[i]+atlas_cell(wx,wy)];
}
static unsigned field_tile(int wx,int wy){
    unsigned b=field_block(wx,wy);
    return blocks[(b<<4)+atlas_cell(wx,wy)];
}

/* One quartet per phase in the VDC bank: two adjacent cells, then the
 * same fan reflected. The initial copy of a bank carries the calm pose.
 * Only touch the patterns as wind passes, never rewrite the scrolling BAT. */
static unsigned grass_left,grass_right,wind_phase;
static const u32 *grass_poses;
static int wind_delay;
static COLD void breeze(void){
    if(!grass_left)return;
    if(--wind_delay>0)return;
    wind_delay=3;
    /* A broad push, a short rebound and a smaller trailing ripple.
     * Each entry is the age in tenths of a second and the tip offset. */
    static const int8_t gust[][2]={
        {0,1},{1,2},{3,3},{6,2},{7,1},{9,0},{10,-1},{12,-2},
        {13,-1},{15,0},{18,1},{20,2},{22,1},{24,0},{26,-1},{28,0}
    };
    for(unsigned i=0;i<sizeof gust/sizeof gust[0];i++){
        if(wind_phase<(unsigned)gust[i][0])break;
        unsigned lane=(wind_phase-gust[i][0])&(ATLAS_GRASS_PHASES-1);
        copy32((volatile u32 *)(0x222000+ATLAS_GRASS_SLOT*32+lane*128),
               grass_poses+32*(3+gust[i][1]),32);
    }
    if(++wind_phase==2*ATLAS_GRASS_PHASES)wind_phase=ATLAS_GRASS_PHASES;
}
static unsigned grass_tile(unsigned t,int wx,int wy,unsigned baked){
    unsigned flip=(t>>14)&1, right=(t&511)==grass_right;
    unsigned half=right^flip;
    int next=wx+(half?-8:8);
    /* A fence or tree can truncate a fan. Keep that fragment intact. */
    if(atlas_group(next,wy)!=(unsigned)group ||
       field_tile(next,wy)!=((t&~511u)|(right?grass_left:grass_right)))return baked;
    unsigned x=(wx>>3)-half,y=wy>>3;
    unsigned scatter=((x>>2)^y^(y>>3))&1;
    unsigned lane=(x+(y>>1)+scatter)&(ATLAS_GRASS_PHASES-1);
    return ATLAS_GRASS_SLOT+lane*4+flip*2+half;
}
static u16 load_tile(int wx,int wy){
    unsigned t=field_tile(wx,wy);
    unsigned baked=flips[(t&511)|((t>>5)&1536)];
    if(grass_left && !(t&0xa000) && ((t&511)==grass_left || (t&511)==grass_right))
        baked=grass_tile(t,wx,wy,baked);
    return (baked+256)|((t&0x1c00)<<2);
}
/* World-aligned 64 by 64 name table used as a circular cache. */
static void draw_area(int x,int y,int w,int h){
    for(int j=y;j<y+h;j++){
        volatile u16 *row=(volatile u16 *)(0x220000+((j&63)<<7));
        for(int i=x;i<x+w;i++){
            int wx=i*8,wy=j*8;
            u16 attr=atlas_group(wx,wy)==(unsigned)group ? load_tile(wx,wy): 1280;
            row[i&63]=(attr>>8)|(attr<<8);
        }
    }
}
static void field(int x,int y,int force){
    int g=atlas_group(x,y), v=atlas_variant(x,y);
    camx=x-128;camy=y-112;
    int tx=camx>>3,ty=camy>>3;
    if(force||g!=group){
        group=g;
        const unsigned t=atlas_tileset(g);
        flips=ATLAS_FLIPS+(t<<11); blocks=ATLAS_BLOCKS+(t<<14);
        const u16 *tuft=ATLAS_TUFTS+t*3;
        grass_left=tuft[0];grass_right=tuft[1];
        grass_poses=(const u32 *)(ATLAS_GRASS+tuft[2]);
        wind_delay=30;wind_phase=0;
        copy32((volatile u32 *)0x222000,(const u32 *)atlas_art(g,0),8192);
        for(int j=0;j<8;j++)L(0x22a000+j*4)=0;
        force=1;
    }
    if(force||v!=variant){
        variant=v;
        const u16 *night=(const u16 *)0x61f000;
        palette(32,night_time() ? night+(g*8+v)*96 : atlas_palette(g,v),96);
        VCE(2)=0;VCE(3)=0;VCE(4)=0;VCE(5)=0;
    }
    if(force||mag(tx-lasttx)>1||mag(ty-lastty)>1) draw_area(tx,ty,33,29);
    else{
        if(tx!=lasttx)draw_area(tx+(tx>lasttx?32:0),ty,1,29);
        if(ty!=lastty)draw_area(tx,ty+(ty>lastty?28:0),33,1);
    }
    lasttx=tx;lastty=ty;
}
static void no_sprites(void){vram(SAT);VD=0;VD=0;VD=0;VD=0;}
static int count;
static u16 sat[64][4];
/* Fixed-size cache slots in Genesis VRAM. Keep residency tags in SVP DRAM. */
#define CACHE ((volatile u16 *)0x420000)
/* Only field objects participate in depth sorting. The art cache stays in
 * submission order. Each hardware piece of a pose gets the same ground Y,
 * independent of the tile offsets, walking pose and palette bits. */
static int16_t ground[64];
/* The low bit of the map cell under the actor puts it behind the
 * foreground. A cap can overlap the fence from the near side, too.
 * All pieces share this test at the pose anchor, before art offsets. */
static u16 field_stencil(int px,int py){
    return (field_collision(camx+px,camy+py)&1)?0x1000:0;
}
static COLD void field_piece(const CastPose *s,int x,int y,int z,int tile){
    ground[count]=z;
    u16 *p=sat[count++];
    p[0]=SPR_Y(y+s->y+128,s->pal)|field_stencil(x,y);
    p[1]=((s->w-1)<<10)|((s->h-1)<<8);
    p[2]=((s->pal&3)<<13)|tile;p[3]=x+s->x+128;
}
static COLD void actor_at(unsigned id,int x,int y,int z){
    while(id && count<64){
        const CastPose *s=poses+id;
        sprite_field_palette(s->pal);
        int tile=128+count*16;
        u16 key=id|(artbank==NIGHT_BASE?0x8000:0);
        if(CACHE[count]!=key){
            CACHE[count]=key;
            u32 address=artbank==NIGHT_BASE?NIGHT_TONES+(s->offset-NIGHT_TILE_OFFSET)/2:
                                           CAST_TONES+(s->offset-CAST_TILE_OFFSET)/2;
            sprite_shade(tile,(const u32 *)address,s->w*s->h);
            vram(tile<<5);
            putdata((const u32 *)(artbank+s->offset),s->w*s->h*8);
        }
        field_piece(s,x,y,z,tile);
        id=s->next;
    }
}
static void actor(unsigned id,int x,int y){
    actor_at(id,x,y,y);
}
/* Chapter banks store tones immediately after each piece. A distinct tag
 * namespace per bank keeps a pose from reusing art from another chapter. */
static COLD void chapter_pose(const CastPose *table,u32 base,u16 bank,unsigned id,int px,int py){
    if(count>=64||px < -48||px>304||py < -48||py>288)return;
    do{
        const CastPose *s=table+id;
        int tile=128+count*16;
        sprite_field_palette(s->pal);
        u16 key=bank|id;
        if(CACHE[count]!=key){
            const u32 *source=(const u32 *)(base+s->offset);
            CACHE[count]=key;
            vram(tile<<5);putdata(source,s->w*s->h*8);
            sprite_shade(tile,source+s->w*s->h*8,s->w*s->h);
        }
        field_piece(s,px,py,py,tile);
        id=s->next;
    }while(id&&count<64);
}
static COLD void flush_field(void){
    if(!count){no_sprites();return;}
    /* The first linked opaque pen wins. A stable insertion sort retains
     * pose order and the leader's priority on ties. Never sort the cache
     * or reuse a reordered SAT for battle, text or the opening. */
    u8 order[64];
    for(int i=0;i<count;i++){
        int j=i;
        while(j&&ground[order[j-1]]<ground[i]){
            order[j]=order[j-1];--j;
        }
        order[j]=i;
    }
    vram(SAT);
    for(int i=0;i<count;i++){
        const u16 *p=sat[order[i]];
        VD=p[0];
        VD=p[1]|(i+1<count?i+1:0);
        VD=p[2];VD=p[3];
    }
}
static void flush_actors(void){
    if(!count){no_sprites();return;}
    sat[count-1][1]&=0xff80;
    vram(SAT);
    for(int i=0;i<count;i++)for(int j=0;j<4;j++)VD=sat[i][j];
}
/* A clockwise vector in screen coordinates. The SVP command port uses
 * low word then high word. Its output controls the actual interaction point. */
static void point(int dir,int distance,int *x,int *y){
    static const int16_t cs[]={4096,2896,0,-2896,-4096,-2896,0,2896};
    int16_t co=cs[(dir+6)&7],si=cs[(dir+4)&7];
    SVP(1)=distance;SVP(2)=0;
    SVP(3)=co;W(0x41000e)=co<0?65535:0;
    SVP(4)=si;W(0x410012)=si<0?65535:0;
    SVP(0)=1;
    *x=(int16_t)SVP(8);*y=(int16_t)SVP(9);
}
static u32 frames;
static u8 tag,serial;
/* The private work tag is distinct from both adjacent frame tags,
 * including wraparound. A video job never consumes an audio tick. */
static void video_request(unsigned job){
    PCERAM(0x2a)=job;
    B(0x400065)=tag^128;
}
static int pcm_publication(int state);
static void score_tick(int state);
static void publish(int state,int x,int y){
    ++frames;++tag;
    INFO(0)=frames;INFO(1)=frames>>8;INFO(2)=frames>>16;INFO(3)=frames>>24;
    INFO(4)=state;INFO(5)=tag;
    W(0x100006)=x;W(0x100008)=y;
    PCERAM(0x20)=camx;PCERAM(0x21)=(camx>>8)&1;
    PCERAM(0x22)=camy;PCERAM(0x23)=(camy>>8)&1;
    state=pcm_publication(state);
    if(state<6)score_tick(state);
    PCERAM(0x24)=state;PCERAM(0x25)=serial;
    ZRAM(0x1ff9)=state;ZRAM(0x1ffa)=serial;
    B(0x400065)=tag;B(0x400025)=tag;
    while(PCERAM(0x26)!=tag||ZRAM(0x1ff8)!=tag){}
    BTN(2)=tag;
}



/* Giant Step. All movement and room changes use the normal field renderer.
 * The route markers supplement the atlas without replacing side passages. */
#pragma once
#include "giant_geo.h"

static __attribute__((noinline)) void giant_pose(unsigned id,int wx,int wy){
    int px=wx-camx,py=wy-camy;
    if(count>=64||px < -16||px>272||py < -16||py>248)return;
    const CastPose *s=&giant_poses[id];
    int tile=128+count*16;
    /* Separate residency tags for the regular, night and climb banks. */
    u16 key=0x4000|id;
    sprite_field_palette(s->pal);
    if(CACHE[count]!=key){
        CACHE[count]=key;
        sprite_shade(tile,giant_tones+(s->offset>>3),s->w*s->h);
        vram(tile<<5);
        putdata(giant_art+(s->offset>>2),s->w*s->h*8);
    }
    u16 *p=sat[count++];
    p[0]=SPR_Y(py+s->y+128,s->pal);p[1]=((s->w-1)<<10)|((s->h-1)<<8)|count;
    p[2]=((s->pal&3)<<13)|tile;p[3]=px+s->x+128;
}

static int giant_rope(void){
    for(int i=0;i<4;i++){
        const GiantRope *r=&giant_ropes[i];
        if(x>=r->x-8&&x<r->x+8&&y>=r->top&&y<r->bottom){
            giant_pose(GPOSE_ROPE+((y>>3)&1),x,y);
            return 1;
        }
    }
    return 0;
}

static void giant_ant(void){
    /* This is the guardian's first Sanctuary dialogue at US C6:6670. */
    if(story<GIANT_CLEAR){
        pending=50;
        say(dialogue(209));
    }
}

static int giant_enter(const AtlasDoor *d){
    if(story<TOWN_MAP)return 0;
    /* Walking and checking the approach must enforce the same key. */
    if(story==TOWN_MAP&&sharks_door(d))return 1;
    for(int i=0;i<GATE_COUNT;i++){
        const AtlasDoor *g=&giant_gates[i];
        if(d->tx!=g->tx||d->ty!=g->ty)continue;
        if(i==GATE_SUMMIT&&story<GIANT_CLEAR){giant_ant();return 1;}
        /* Progress never regresses when leaving and retracing a passage. */
        if(i==GATE_CAVE&&story<GIANT_CAVE)story=GIANT_CAVE;
        if(i==GATE_LEDGE&&story<GIANT_LEDGE)story=GIANT_LEDGE;
        if(i>=GATE_PASS&&story<GIANT_CLIMB)story=GIANT_CLIMB;
        location=LAND_ONETT;
        dir=i==GATE_PASS?2:i==GATE_CAVE||i==GATE_TUNNEL||i==GATE_SHAFT?6:
            i==GATE_LEDGE||i==GATE_SUMMIT?4:0;
        land(d->tx,d->ty);
        return 1;
    }
    return 0;
}

/* Two optional contacts on opposite levels. A creature leaves its patrol
 * after contact, so running away can never immediately restart a fight. */
static unsigned giant_met;
static int giant_patrol(int reach){
    if(story!=GIANT_CAVE)return 0;
    int phase=(frames>>1)&63;
    int delta=(phase<32?phase:63-phase)-16;
    for(int i=0;i<2;i++){
        if(giant_met&(1u<<i))continue;
        int mx=(i?2232:2560)+delta,my=i?8400:8624;
        if(reach){
            if(mag(x-mx)+mag(y-my)<=reach){
                giant_met|=1u<<i;
                fight(4+i);return 1;
            }
        }else{
            unsigned pose=(i?GPOSE_ANT:GPOSE_MOUSE)+(phase>=32?2:0);
            giant_pose(pose+((frames>>2)&1),mx,my);
        }
    }
    return 0;
}
static void giant_cast(void){
    if(story<GIANT_CLEAR)
        giant_pose(GPOSE_STAR+((frames>>2)&3),GIANT_GUARD_X,GIANT_GUARD_Y);
    giant_patrol(0);
}
static int giant_touch(int reach){
    if(story<GIANT_CLEAR&&mag(x-GIANT_GUARD_X)+mag(y-GIANT_GUARD_Y)<=reach){
        giant_ant();return 1;
    }
    if(story==GIANT_CLEAR&&mag(x-1200)<32&&mag(y-368)<30){
        sanctuary();return 1;
    }
    return giant_patrol(reach);
}
static int giant_talk(void){
    if(giant_touch(28))return 1;
    /* A check also reaches the door one tile beyond the usual talk range
     * when standing on its approach. Do not check through a wall. */
    for(int i=0;i<GATE_COUNT;i++){
        const AtlasDoor *g=&giant_gates[i];
        int dx=x-g->x-4,dy=y-g->y-4;
        if(i==GATE_YARD||i==GATE_SHAFT){
            if(dir!=6||dx < -4||dx>24||mag(dy)>9)continue;
        }else if(dir!=0||dy<0||dy>24||mag(dx)>9)continue;
        return giant_enter(g);
    }
    return 0;
}
static void giant_events(void){
    if(giant_touch(12))return;
    /* The center of a two-cell-wide rope lies on a tile edge. Snap only
     * while intentionally climbing, including from just beside its foot. */
    for(int i=0;i<4;i++){
        const GiantRope *r=&giant_ropes[i];
        if(mag(x-r->x)>14||y<r->top-8||y>=r->bottom+8)continue;
        if((y>=r->bottom&&!(prev&UP))||(y<r->top&&!(prev&DOWN)))continue;
        if(x!=r->x&&!(field_collision(r->x,y)&0xc0)){
            x=r->x;SAVE[1]=x;
        }
        break;
    }
}

static void giant_goal(void){
    /* Advance through scenic checkpoints. There is no shortcut around the
     * guardian. Walking through the same doors advances the same flags. */
    int a,b;
    dir=0;wake=0;location=LAND_ONETT;
    if(story==TOWN_MAP){
        if(mag(x-1432)<64&&y>=480&&y<552){
            story=GIANT_CAVE;
            a=giant_ropes[0].x;b=giant_ropes[0].bottom+16;
        }else if((mag(x-1448)<64&&mag(y-592)<56)||atlas_group(x,y)==25){
            a=1424;b=512;
        }else{a=1448;b=592;}
    }else if(story==GIANT_CAVE){
        if(mag(x-2256)<96&&mag(y-8072)<112){
            story=GIANT_LEDGE;a=1264;b=472;dir=6;
        }else if(mag(x-2488)<64&&y<=8400&&y>=8144){
            a=2256;b=8072;
        }else if(x>=1872&&x<2480&&y>=8320&&y<8600){
            a=giant_ropes[1].x;b=giant_ropes[1].bottom+16;
        }else{
            a=giant_ropes[0].x;b=giant_ropes[0].bottom+16;
        }
    }else if(story==GIANT_LEDGE){
        if(mag(x-1072)<64&&mag(y-480)<40){
            story=GIANT_CLIMB;a=giant_ropes[2].x;b=giant_ropes[2].bottom+16;
        }else{a=1072;b=480;}
    }else if(story==GIANT_CLIMB){
        if(mag(x-1080)<96&&y>=2128&&y<2560){
            a=GIANT_GUARD_X;b=GIANT_GUARD_Y+24;
        }else{a=giant_ropes[2].x;b=giant_ropes[2].bottom+16;}
    }else if(story==GIANT_CLEAR){
        if(mag(x-1152)<136&&y>=304&&y<416){a=1184;b=376;dir=2;}
        else{a=1104;b=328;dir=4;}
    }else{a=1592;b=1616;dir=4;}
    land(a,b);
}

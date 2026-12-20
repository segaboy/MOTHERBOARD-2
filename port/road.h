/* Onett station. Only the durable round number goes into the save.
 * A reload re-stages the next officer without repeating any rewards. */
#pragma once
#include "road_data.h"
enum { ESCORT=20, HALLWAY, ENTER_GYM, FORM_UP, CLOSE_IN, FACE_OFF,
       RETIRE, RUN_FOR_BOSS, BOSS_IN, BOSS_TALK, BOSS_OUT };
enum { SIGN_REPLY=60, ACCEPT_TRIAL, START_ESCORT, PLACE_COPS, 
       BEGIN_MATCH, NEXT_MATCH, GET_CHIEF, GIVE_ORDER, WISH_LUCK, CLEAR_ROAD };
static int escort_x,escort_y,road_met;
static const u16 formation[5][2]={{7560,248},{7496,232},{7472,216},{7504,200},{7536,192}};
static const char *road_round(void){
    static const char *const labels[]={"Officer 1 of 4","Officer 2 of 4","Officer 3 of 4",
                                       "Officer 4 of 4","Captain Strong!"};
    return labels[story-COP_ONE];
}
static int road_visible(int n){
    if(n==126)return 0;
    if(story>=GIANT_SONG&&n==67&&story<ROAD_OPEN)return 0;
    if(story&&n>=73&&n<=77)return 0;
    if(story>=ROAD_OPEN&&((n>=177&&n<=180)||n==166||n==167))return 0;
    return 1;
}
static int road_asks(int event){return event==ACCEPT_TRIAL||event==SIGN_REPLY;}
static void road_say(const char *line,int next){
    pending=next;say(line);
}
static void road_goal(void){
    dir=0;wake=0;location=LAND_ONETT;
    if(story==GIANT_SONG&&(mag(x-1136)<160&&y<480)){
        /* Keep the old summit-to-Onett shortcut and old saves usable. */
        dir=4;land(1592,1616);
    }else if(story==GIANT_SONG&&mag(x-1456)<192&&y<800)land(1456,522);
    else if(story<=SUMMONED){
        location=LAND_POLICE_STATION;land(7072,408);
    }else if(story==ROAD_OPEN){
        dir=4;
        if(atlas_group(x,y)!=1)land(2024,1712);
        else land(1704,1970);
    }else if(story==SOUTH_ROAD){
        dir=4;
        if(y<2400||y>3200)land(1528,2640);
        else if(y<3100)land(1220,3176);
        else{story=TWOSON;location=LAND_TWOSON;land(1120,5936);}
    }else if(story==TWOSON){location=LAND_TWOSON;land(1408,6560);}
}
static int road_door(const AtlasDoor *d){
    if(d->x==6920&&d->y==392&&story<ROAD_OPEN){
        say("Staff only! Talk to Captain Strong.");return 1;
    }
    if(d->y==3200&&(d->x==1216||d->x==1232)){
        if(story<ROAD_OPEN){say(ROAD_GATE_EAST_CLOSED);return 1;}
        if(story<TWOSON)story=TWOSON;
        location=LAND_TWOSON;dir=4;land(d->tx,d->ty);return 1;
    }
    if(d->x==1112&&d->y==5928&&story>=ROAD_OPEN){
        location=LAND_ONETT;dir=0;land(d->tx,d->ty);return 1;
    }
    return 0;
}
static int road_talk(int n){
    if(n==144||n==145||((n>=177&&n<=180)&&story<ROAD_OPEN)){
        if(n==145)say(story>=ROAD_OPEN?ROAD_GATE_WEST_OPEN:ROAD_GATE_WEST_CLOSED);
        else say(story>=ROAD_OPEN?ROAD_GATE_EAST_OPEN:ROAD_GATE_EAST_CLOSED);
    }else if(story>=ROAD_OPEN&&n>=67&&n<=69)
        say(n==67?ROAD_STRONG_DONE:n==68?ROAD_OFFICER68_DONE:ROAD_OFFICER69_DONE);
    else return 0;
    return 1;
}
/* Move a pose in world space. The same palette, 4bpp pen and two-bit
 * tone formats are used for these actors as for the regular cast. */
static void road_pose(unsigned who,int a,int b,int facing,int phase){
    int px=a-camx,py=b-camy;
    if(count>=64||px < -16||px>272||py < -16||py>256)return;
    unsigned id=who*8+(facing&6)+(phase&1);
    const CastPose *s=road_poses+id;
    int tile=128+count*16;
    sprite_field_palette(s->pal);
    if(CACHE[count]!=(0x6000|id)){
        const u32 *source=(const u32 *)(0x7d8000UL+s->offset);
        CACHE[count]=0x6000|id;
        vram(tile*32);putdata(source,s->w*s->h*8);
        sprite_shade(tile,source+s->w*s->h*8,s->w*s->h);
    }
    u16 *p=sat[count++];
    p[0]=SPR_Y(py+s->y+128,s->pal);p[1]=((s->w-1)<<10)|((s->h-1)<<8)|count;
    p[2]=((s->pal&3)<<13)|tile;p[3]=px+s->x+128;
}
static int road_mix(int a,int b,int t,int n){
    return t>=n?b:a+(b-a)*t/n;
}
static int road_patrol(int reach){
    if(story<ROAD_OPEN)return 0;
    int phase=(frames>>1)&63;
    int drift=(phase<32?phase:63-phase)-16;
    for(int i=0;i<2;i++){
        if(road_met&(1<<i))continue;
        int a=i?1304:1560,b=i?6320:2640;
        if(i)a+=drift;else b+=drift;
        if(!reach)road_pose(2+i,a,b,i?(phase>=32?6:2):(phase>=32?0:4),frames>>3);
        else if(mag(x-a)+mag(y-b)<reach){
            road_met|=1<<i;fight(12+i);return 1;
        }
    }
    return 0;
}
static void road_cast(void){
    int t=action_tick,round=story-COP_ONE;
    if(performance>=ESCORT&&performance<=ENTER_GYM){
        road_pose(1,x-17,y,6,t>>2);return;
    }
    if(story==GIANT_SONG)road_pose(0,OFFICER_X,OFFICER_Y,4,0);
    if(story<=SUMMONED){
        road_pose(1,CHIEF_X,CHIEF_Y,2,0);
        if(story==SUMMONED)road_pose(0,DEPUTY_X,DEPUTY_Y,6,0);
    }
    if(performance>=FORM_UP&&performance<=BOSS_OUT){
        if(performance==FORM_UP){
            if(t<28)road_pose(1,7552+3*t,216,2,t>>2);
            for(int i=0;i<5;i++){
                int u=road_start[i][0],v=road_start[i][1],a=formation[i][0],b=formation[i][1];
                road_pose(0,road_mix(u,a,t>20?t-20:0,26),road_mix(v,b,t,20),t<20?4:a<u?6:2,t>>2);
            }
        }else if(performance>=BOSS_IN){
            int a=performance==BOSS_IN?road_mix(7632,7548,t,32):
                  performance==BOSS_OUT?road_mix(7548,7632,t,32):7548;
            road_pose(1,a,216,performance==BOSS_IN?6:2,t>>2);
        }else{
            for(int i=round;i<5;i++){
                int a=formation[i][0],b=formation[i][1],face=2,step=0;
                if(i==round&&performance!=RETIRE){
                    if(performance==RUN_FOR_BOSS){
                        a=road_mix(7548,7632,t,25);b=216;step=t>>2;
                    }else{
                        int age=performance==CLOSE_IN?t:32;
                        a=road_mix(a,7548,age,24);b=road_mix(b,216,age,24);
                        step=age<24?age>>2:0;
                    }
                }
                road_pose(0,a,b,face,step);
            }
            if(performance==RETIRE)road_pose(0,7548,216,2,0);
        }
    }
    road_patrol(0);
}
static int road_check(int dx,int dy){
    if(story==GIANT_SONG&&mag(x+dx-OFFICER_X)+mag(y+dy-OFFICER_Y)<32){
        road_say(ROAD_SIGN,SIGN_REPLY);return 1;
    }
    if(story<=SUMMONED){
        int chief=mag(x+dx-CHIEF_X)+mag(y+dy-CHIEF_Y);
        int deputy=mag(x+dx-DEPUTY_X)+mag(y+dy-DEPUTY_Y);
        if(chief<36&&(chief<=deputy||story!=SUMMONED)){
            road_say(ROAD_INVITE,ACCEPT_TRIAL);return 1;
        }
        if(story==SUMMONED&&deputy<36){say(ROAD_LECTURE);return 1;}
    }
    return road_patrol(28);
}
static void road_events(void){
    if(story==GIANT_SONG&&mag(x-OFFICER_X)<=32&&y>=496&&y<=513){
        road_say(ROAD_SIGN,SIGN_REPLY);return;
    }
    if(story==ROAD_OPEN&&x>=1648&&x<1768&&y>=2008&&y<2150){
        story=SOUTH_ROAD;autosave=1;
    }
    road_patrol(13);
}
static void road_resume(void){
    x=7569;y=216;dir=6;location=LAND_POLICE_STATION;restore=1;
    if(story==RADIO_CALL){act(BOSS_TALK);road_say(ROAD_WIN,GIVE_ORDER);}
    else if(story==STRONG)act(BOSS_IN);
    else act(CLOSE_IN);
}
static void road_result(void){
    if(!hp){
        hp=maxhp();pp=10;
        land(7569,216);road_resume();return;
    }
    land(7569,216);
    if(story==RADIO_CALL){road_resume();return;}
    act(RETIRE);road_say(road_cop_after[story-COP_ONE-1],NEXT_MATCH);
}
static void road_event(int event){
    switch(event){
    case SIGN_REPLY:
        story=SUMMONED;autosave=1;say(answer?ROAD_SIGN_NO:ROAD_SIGN_YES);break;
    case ACCEPT_TRIAL:
        if(answer)say(ROAD_DECLINE);
        else road_say(ROAD_FOLLOW,START_ESCORT);
        break;
    case START_ESCORT:
        escort_x=x;escort_y=y;dir=6;act(ESCORT);break;
    case PLACE_COPS:act(FORM_UP);break;
    case BEGIN_MATCH:
        act(0);boss=3;fight(story==STRONG?11:10);break;
    case NEXT_MATCH:act(CLOSE_IN);break;
    case GET_CHIEF:act(RUN_FOR_BOSS);break;
    case GIVE_ORDER:road_say(ROAD_RADIO,WISH_LUCK);break;
    case WISH_LUCK:road_say(ROAD_LUCK,CLEAR_ROAD);break;
    case CLEAR_ROAD:act(BOSS_OUT);break;
    }
}
static void road_step(void){
    int t=++action_tick;
    switch(performance){
    case ESCORT:
        x=road_mix(escort_x,6945,t,48);y=road_mix(escort_y,392,t,16);motion+=3;
        if(t==48){land(8168,104);autosave=0;act(HALLWAY);}
        break;
    case HALLWAY:
        x=road_mix(8168,7960,t,64);motion+=3;
        if(t==64){land(7632,216);autosave=0;act(ENTER_GYM);}
        break;
    case ENTER_GYM:
        x=road_mix(7632,7569,t,22);motion+=3;
        if(t==22){
            story=COP_ONE;autosave=1;dir=6;
            act(BOSS_TALK);road_say(ROAD_CHALLENGE,PLACE_COPS);
        }
        break;
    case FORM_UP:if(t==46)act(CLOSE_IN);break;
    case CLOSE_IN:
        if(t==24){
            act(FACE_OFF);
            if(story==STRONG)road_say(ROAD_FIFTH,GET_CHIEF);
            else road_say(road_cop_before[story-COP_ONE],BEGIN_MATCH);
        }
        break;
    case RUN_FOR_BOSS:if(t==25)act(BOSS_IN);break;
    case BOSS_IN:
        if(t==32){act(BOSS_TALK);road_say(ROAD_STRONG,BEGIN_MATCH);}
        break;
    case BOSS_OUT:
        if(t==32){act(0);story=ROAD_OPEN;autosave=1;cool=6;dir=2;
            say("The road to Twoson is open!");}
        break;
    }
}

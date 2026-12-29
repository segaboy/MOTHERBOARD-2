/* Minch homecoming and first daylight events. Keep transient animation
 * separate from story progress. Reloading during a conversation re-enters
 * the last playable checkpoint without losing an item or duplicating one. */
#include "townmap.h"
enum { GATHER=1,SCOLD,RUN_UPSTAIRS,LOAN,MOTHER,SWAT,FALL,
       PHOTO_IN,PHOTO_TALK,PHOTO_SHOT,PHOTO_PRINT,PHOTO_OUT };
enum { SONS_LEAVE=30,MOTHER_SPEAKS,SEES_BUZZ,BUZZ_FALLS,FINAL_WORDS,
       UNDERSTAND,REPEAT_STORY,RECEIVE_STONE,STONE_GIVEN,TAKE_PHOTO,
       PUT_AWAY,LEND_MAP,MAP_RECEIPT,MAP_GIVEN };
static int family_start,return_x,return_y,return_dir;
static void music(int track){
    PCERAM(0x29)=track; ZRAM(0x1ffb)=track;
}
static void act(int scene){
    performance=scene;action_tick=0;motion=0;
}
static COLD void chapter_say(int index,int next){
    pending=next;say(night_event(index));
}
static COLD void daylight_exit(void){
    dir=4;location=LAND_ONETT;
    land(2400,352);
    story=MORNING;king=0;style=0;
    init_video();
    take_pan=smooth_fades;
    if(!take_pan)music(0);
}
static COLD void chapter_line(int n){
    if(story>=TOWN_MAP&&n==209){giant_ant();return;}
    if(n==44&&story==RETURN_SONS){
        family_start=x;act(GATHER);return;
    }
    if(n==46&&story==FAREWELL){
        music(2);chapter_say(11,FINAL_WORDS);return;
    }
    if(n==98&&!night_time()){
        chapter_say(has_map?23:20,has_map?0:LEND_MAP);return;
    }
    if(n==14){if(!night_time()){mom_fav_heal();return;}hp=maxhp();pp=10;autosave=1;}
    if(n==18&&!night_time()){king_talk_say();return;}
    const char *line=!night_time()?dialogue(n):
        ((n==44||n==45)&&story>=FAREWELL)?night_repeat(n):night_dialogue(n);
    say(line?line:"No problem here.");
}
static int chapter_trigger(void){
    if(story==FAREWELL&&group==10&&x>=7120&&x<7128&&y>=824&&y<896){
        chapter_line(46);return 1;
    }
    /* US actor 183 fires inside a strict 32 by 16 pixel area by home. */
    if(story==MORNING&&group==1&&mag(x-2640)<16&&mag(y-392)<8){
        return_x=x;return_y=y;return_dir=dir;
        dir=4;act(PHOTO_IN);return 1;
    }
    return 0;
}
static COLD void chapter_event(int event){
    switch(event){
    case SONS_LEAVE: act(RUN_UPSTAIRS);break;
    case MOTHER_SPEAKS:act(MOTHER);chapter_say(9,SEES_BUZZ);break;
    case SEES_BUZZ:act(SWAT);chapter_say(10,BUZZ_FALLS);break;
    case BUZZ_FALLS:act(FALL);break;
    case FINAL_WORDS:chapter_say(12,UNDERSTAND);break;
    case UNDERSTAND:chapter_say(answer?16:13,answer?UNDERSTAND:REPEAT_STORY);break;
    case REPEAT_STORY:chapter_say(answer?14:17,answer?RECEIVE_STONE:UNDERSTAND);break;
    case RECEIVE_STONE:
        story=STONE;autosave=1;chapter_say(15,STONE_GIVEN);break;
    case STONE_GIVEN:music(0);break;
    case TAKE_PHOTO:act(PHOTO_SHOT);break;
    case PUT_AWAY:act(PHOTO_OUT);break;
    case LEND_MAP:chapter_say(answer?22:21,answer?LEND_MAP:MAP_RECEIPT);break;
    case MAP_RECEIPT:
        has_map=1;
        if(story==PICTURE){story=TOWN_MAP;sharks_activate();}
        autosave=1;chapter_say(24,MAP_GIVEN);break;
    case MAP_GIVEN:break;
    case 50:
        boss=2;hp=maxhp();pp=10;fight(6);break;
    }
}
static COLD void show_question(void){
    int row=group==10?16:9;
    if(service_asks(pending))service_fee_box(row);
    box(17,row,14,3);
    text(19,row+1,answer?"  Yes > No":" >Yes   No");
}
static COLD int asks_question(void){
    return (pending>=90&&pending<=92)||road_asks(pending)||twoson_asks(pending)||
           paula_asks(pending)||threed_asks(pending)||saturn_asks(pending)||
           fourside_asks(pending)||dalaam_asks(pending)||scaraba_asks(pending)||
           finale_asks(pending)||sharks_asks(pending)||service_asks(pending)||
           pending==UNDERSTAND||pending==REPEAT_STORY||pending==LEND_MAP;
}
static COLD void chapter_step(void){
    int t=++action_tick;
    switch(performance){
    case GATHER:
        x=family_start+(7100-family_start)*t/30;
        y=872-(t<15?t:30-t);dir=2;motion+=2;
        if(t==30){act(SCOLD);dir=0;chapter_say(7,SONS_LEAVE);}
        break;
    case RUN_UPSTAIRS:
        if(t==54){act(LOAN);chapter_say(8,MOTHER_SPEAKS);}
        break;
    case FALL:
        if(t==32){
            act(0);story=FAREWELL;dir=2;cool=5;autosave=1;
            music(2);trail_reset();
        }
        break;
    case PHOTO_IN:
        x=return_x+(2648-return_x)*t/32;
        y=return_y+(360-return_y)*t/32;
        if(t==32){act(PHOTO_TALK);chapter_say(18,TAKE_PHOTO);}
        break;
    case PHOTO_SHOT:
        if(t==10){++serial;}
        if(t==44){act(PHOTO_PRINT);chapter_say(19,PUT_AWAY);}
        break;
    case PHOTO_OUT:
        x=2648+(return_x-2648)*t/32;
        y=360+(return_y-360)*t/32;
        if(t==32){
            act(0);dir=return_dir;story=has_map?TOWN_MAP:PICTURE;
            sharks_activate();
            autosave=1;cool=8;
        }
        break;
    }
}
/* These additional poses are kept in the night bank. They share day
 * palette indices with the ordinary cast. The cache key includes the bank. */
static void extra_actor(unsigned id,int px,int py){
    const CastPose *old=poses;u32 base=artbank;
    poses=NIGHT_POSES;artbank=NIGHT_BASE;
    /* A shadow is on the ground even while its owner is airborne. */
    actor_at(id,px,py,id==NIGHT_SHADOW?-512:py);
    poses=old;artbank=base;
}
static COLD void chapter_cast(void){
    int t=action_tick;
    if(performance>=PHOTO_IN){
        int lift=performance==PHOTO_IN?32-t:performance==PHOTO_OUT?t:0;
        int d=lift?(4+((lift>>1)&7))&7:0;
        if(performance!=PHOTO_SHOT){
            extra_actor(NIGHT_PHOTO(d,frames>>2),2632-camx,446-camy-lift*lift/4);
            extra_actor(NIGHT_SHADOW,2632-camx,448-camy);
            if(!lift)extra_actor(NIGHT_CAMERA,2649-camx,435-camy);
        }
        return;
    }
    if(story!=VISITOR&&story!=RETURN_SONS)return;
    int bx=128,by=112;
    if(performance){
        int shift=performance==RUN_UPSTAIRS?t*3:0;
        if(performance<=RUN_UPSTAIRS){
            int join=performance==GATHER?30-t:0;
            int facing=shift?2:join?6:0;
            actor(NIGHT_POKEY(facing,(shift+join)>>2),7076+shift+join-camx,880-camy);
            actor(NIGHT_PICKY(facing,(shift+join)>>2),7051+shift+join-camx,879-camy);
        }
        actor(NIGHT_ALOYSIUS(performance>=LOAN?2:4,0),7056-camx,848-camy);
        int swat=performance==FALL&&t<12?(t<6?t:12-t):0;
        actor(NIGHT_LARDNA(6,swat>0),7128-camx-swat*2,864-camy);
        bx=7112-camx;by=872-camy;
        if(performance==FALL){
            int h=t>=18?0:24-(t*t*24)/324;
            actor_at(NIGHT_BUZZ(4,h?frames>>1:0),bx,by-h,by);return;
        }
    }
    static const signed char wave[]={0,4,7,9,10,9,7,4,0,-4,-7,-9,-10,-9,-7,-4};
    int k=(frames>>1)&15;
    actor_at(NIGHT_BUZZ(k<8?2:6,frames>>1),bx+wave[k],by-23+wave[(k+4)&15]/3,by+1);
}

/* A photo is reconstructed from the live field and pose, never copied
 * from host pixels. The matte doubles as the reduced-flash shutter. */
static COLD void photo_frame(void){
    for(int j=0;j<28;j++){
        cell(0,j);
        for(int i=0;i<32;i++){
            int d=i<31-i?i:31-i;
            if(j<d)d=j;
            if(27-j<d)d=27-j;
            VD=d<3?UI|32:d==3?UI|127:0;
        }
    }
    text(5,25,"01    ONETT   /   HOME");
}
static COLD void snapshot(void){
    field(2656,344,1);
    count=0;
    extra_actor(NIGHT_PEACE,120,128);
    unsigned cell_id=(368>>8)*32+(2664>>8);
    for(int i=cells[cell_id];i<cells[cell_id+1];i++){
        if(people[i].npc==183)actor(people[i].pose,136,136);
    }
    flush_field();photo_frame();
}
static COLD void review_photo(void){
    scene_change();mode=MENU;sub=5;
    snapshot();
}
static COLD void open_map(void){
    scene_change();mode=MENU;sub=4;
    townmap_show(x,y);
}
static COLD void view_control(unsigned edge){
    if(edge&(OK|BACK|MENU_KEY|DUEL)){
        scene_change();clear();apply_ui_flavor();mode=WALK;sub=0;restore=1;cool=6;
        return;
    }
    if(sub==4){
        int delta=!!(edge&(DOWN|RIGHT))-!!(edge&(UP|LEFT));
        if(delta){townmap_cycle(delta);++serial;}
    }
}

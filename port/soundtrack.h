/* Private score ROM at $FC0000. One step per 30 Hz musical tag.
 * Both sound CPUs see the completed row before the frame request. */
#include "soundtrack_data.h"

/* Keep the outcome through the outgoing fade, even after retry heals HP. */
static u8 result_song,staff_roll;
static u8 score_id,score_delay,wave_level[5];
static u16 gate_left[8];
static const u8 *score_row;

static unsigned field_song(void){
    unsigned stage = night_time() ? (story>=BUZZ ? 1 : 0) :
        story>=ENDING_HOME ? 6 : story>=SEWER_RAT ? 5 :
        story>=WINTERS_LAB ? 4 : story>=BELCH_CLEAR ? 3 : 2;
    unsigned sector = ((unsigned)y>>7)*32+((unsigned)x>>8);
    if((unsigned)x>=8192 || (unsigned)y>=10240)return 4;
    return MUSIC_MAP[stage*2560+sector];
}

static COLD void score_tick(int state){
    /* On scroll-only tags the current note still sounds. Special music
     * owns the same operators, so start fresh when it hands them back. */
    unsigned special=PCERAM(0x29);
    if(special==3)return;
    if(special){score_id=0;INFO(55)=0;return;}
    if(state!=TALK)staff_roll=0;
    unsigned id=staff_roll ? 0x5f : state==FIGHT ? MUSIC_BATTLE[foe] :
        state==RESULT ? result_song : field_song();
    const MusicTrack *song=tracks+id;
    unsigned changed=0,noise=0;
    if(score_id!=id){
        score_id=id;
        score_row=song->start;
        score_delay=0;
        for(int i=0;i<8;i++)gate_left[i]=0;
        for(int i=0;i<3;i++)ZRAM(0x1f40+i)=0;
        changed=7;
    }
    const u8 *row=score_row;
    unsigned mask=0;
    if(!score_delay){
        if(row>=song->end)row=song->loop;
        score_delay=*row++;
        mask=*row++;
    }
    --score_delay;
    for(int i=0;i<8;i++,mask>>=1){
        if(mask&1){
            unsigned gate=*row++;
            if(gate==255){gate=((unsigned)row[0]<<8)|row[1];row+=2;}
            unsigned pitch=*row++,level=*row++;
            if(pitch>=250){
                if(pitch==250){if(!noise)noise=0xfb;pitch=0;}
                else if(pitch==251){noise=0xf7;pitch=92;}
                else pitch=70;
            }
            gate_left[i]=gate;
            if(i<3){
                ZRAM(0x1f40+i)=pitch;
                ZRAM(0x1f48+i)=level;
                changed|=1u<<i;
            }else{
                PCERAM(0x40+i-3)=pitch;
                wave_level[i-3]=pitch?level:0;
            }
        }else if(gate_left[i]){
            if(!--gate_left[i]&&i<3){
                ZRAM(0x1f40+i)=0;
                changed|=1u<<i;
            }
        }
        if(i>=3){
            unsigned volume=gate_left[i]?wave_level[i-3]:0;
            /* Give sustained accompaniment a short release. */
            if(gate_left[i]==2)volume=(volume*3+2)>>2;
            if(gate_left[i]==1)volume=(volume+1)>>1;
            PCERAM(0x48+i-3)=volume?0x80|volume:0;
        }
    }
    score_row=row;
    ZRAM(0x1f50)=changed;
    ZRAM(0x1f51)=noise;
    INFO(55)=id;
}

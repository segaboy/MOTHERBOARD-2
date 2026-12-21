/* Private score ROM at $FC0000. One step per 30 Hz musical tag.
 * Both sound CPUs see the completed row before the frame request. */
#include "soundtrack_data.h"

/* Keep the outcome through the outgoing fade, even after retry heals HP. */
static u8 result_song,staff_roll;
static u8 drum_slot,score_id,score_delay,note_level[8],patch_id[8],age[8];
static u16 gate_left[8],curve_id[8];
static u8 note_pitch[8];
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
    unsigned changed=0,upload=0,hits=0;
    ZRAM(0x1f51)=0;ZRAM(0x1f59)=0;
    if(score_id!=id){
        score_id=id;
        score_row=song->start;
        score_delay=0;
        for(int i=0;i<8;i++)gate_left[i]=0;
        for(int i=0;i<3;i++)ZRAM(0x1f40+i)=0;
        changed=7;
        drum_slot=0;
        ZRAM(0x1f51)=1;ZRAM(0x1f59)=1;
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
        int ch=i-3;
        /* A zero gate updates a held voice. Advance its age and remaining
         * gate as usual without sending another key-on or wave upload. */
        if((mask&1)&&!*row){
            note_level[i]=row[1];row+=2;mask&=~1u;
        }
        if(mask&1){
            unsigned command=*row++,gate=command&127;
            if(gate==127){gate=((unsigned)row[0]<<8)|row[1];row+=2;}
            if(command&128){
                unsigned num=((unsigned)row[0]<<8)|row[1];row+=2;
                patch_id[i]=program[num][0];
                curve_id[i]=program[num][1];
                const Patch *p=patches+patch_id[i];
                if(ch>=0){
                    for(int j=0;j<32;j++)PCERAM(0xa00+32*ch+j)=p->wave[j];
                    upload|=1u<<ch;
                }else{
                    ZRAM(0x1f60+i)=p->mod;
                    ZRAM(0x1f64+i)=p->car;
                }
            }
            unsigned pitch=*row++,level=*row++;
            if(pitch>=224){
                /* Alternate slots so a second attack leaves the first
                 * sample ringing. Both can begin on the same row. */
                if(hits++<2){
                    unsigned slot=0x1f51+drum_slot;
                    drum_slot^=8;
                    ZRAM(slot)=drum_page[(pitch-224)>>2];
                    ZRAM(slot+1)=level;
                    ZRAM(slot+2)=10+(pitch&3);
                    ZRAM(slot+6)=gate*2;
                }
                pitch=0;
            }
            gate_left[i]=pitch?gate:0;
            note_level[i]=level;
            note_pitch[i]=pitch;
            age[i]=0;
            if(ch<0){
                ZRAM(0x1f40+i)=pitch;
                changed|=1u<<i;
            }
        }else if(gate_left[i]){
            if(age[i]<31)age[i]++;
            if(!--gate_left[i]&&ch<0){
                ZRAM(0x1f40+i)=0;
                changed|=1u<<i;
            }
        }
        const Patch *p=patches+patch_id[i];
        int pos=age[i]<15?age[i]:15;
        int key=2*note_pitch[i]+pitch_curve[curve_id[i]][age[i]]-128;
        if(key<2)key=2;
        if(key>440)key=440;
        if(ch<0){
            if(gate_left[i]){
                ZRAM(0x1f40+i)=(key+1)>>1;
                ZRAM(0x1f68+i)=p->tl[pos];
                int tl=note_level[i]+p->fm[pos]-16;
                ZRAM(0x1f48+i)=tl<0?0:tl>127?127:tl;
            }
        }else{
            unsigned v=gate_left[i]?(note_level[i]*p->amp[pos]+16)>>5:0;
            unsigned period=periods[key];
            PCERAM(0x40+ch)=period;
            PCERAM(0x58+ch)=period>>8;
            if(gate_left[i]==1)v=(v*3+2)>>2;
            PCERAM(0x48+ch)=v?0x80|v:0;
        }
    }
    score_row=row;
    PCERAM(0x50)=upload;
    ZRAM(0x1f50)=changed;
    ZRAM(0x1f56)=hits>2?0xfb:0;
    INFO(55)=id;
}

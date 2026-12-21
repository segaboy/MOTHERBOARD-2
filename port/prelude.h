/* 60 Hz opening sequencer. The VDC holds artwork, Plane A holds the
   distorted layer, and the title letters are individually linked sprites.
   The palette schedule is indexed by guest clock, never by host time. */
#include "prelude_data.h"
static int pre_key,pre_steady;

static unsigned pre_buttons(void){
    unsigned k=read_buttons();
    unsigned edge=k&~prev;prev=k;
    return edge;
}
/* Send a separate work tag on the existing 68000-to-HuC6280 bridge.
 * It differs from both the last frame and the next, even at wraparound.
 * The worker clears the command after committing its response. */
static void pre_request(unsigned job){
    PCERAM(0x2a)=job;
    B(0x400065)=tag^128;
}
static COLD void pre_job(unsigned job){
    pre_request(job);
    while(PCERAM(0x2a)){}
}
static COLD void pre_ramp(unsigned kind,unsigned x,unsigned n){
    PCERAM(0x2b)=x;PCERAM(0x2c)=x>>8;
    PCERAM(0x2d)=n;PCERAM(0x2e)=n>>8;
    pre_job(kind);
}
/* The VCE and CRAM apertures are on the 68000 side. The HuC6280 packs
 * both halves of every raster and sprite pen in local byte-addressed RAM. */
static void pre_letters(int t);
static COLD void pre_vce(const volatile u8 *src){
    volatile u8 *data=&VCE(4);
    __asm__ volatile (".rept 16\n move.b (%0)+,(%1)\n move.b (%0)+,1(%1)\n .endr"
                      : "+&a"(src) : "a"(data) : "memory","cc");
}
static COLD void pre_inks(const u16 *keys,int move){
    for(int i=0;i<6;i++){
        const u8 *ink=PRE_TITLE_INKS+48*keys[i];
        volatile u8 *dst=&PCERAM(0x1000+48*i+(i>=4?64:0));
        /* The bridge requires byte transfers, including adjacent bytes. */
        __asm__ volatile (".rept 48\n move.b (%0)+,(%1)+\n .endr"
                          : "+&a"(ink), "+&a"(dst) :: "memory","cc");
    }
    pre_request(5);
    if(move>=0)pre_letters(move);
    while(PCERAM(0x2a)){}
    for(int i=0;i<6;i++){
        unsigned slot=i?256+i*16:0;
        const volatile u8 *src=&PCERAM(0x1200+i*32);
        VCE(2)=slot;VCE(3)=slot>>8;
        pre_vce(src);
        src+=256;
        if(i<4){
            VC=0xc000|(i<<5);VC=0;
            volatile u16 *data=&VD;
            unsigned pen;
            __asm__ volatile (".rept 16\n move.b 1(%0),%1\n lsl.w #8,%1\n"
                              " move.b (%0),%1\n move.w %1,(%2)\n addq.l #2,%0\n .endr"
                              : "+&a"(src),"=&d"(pen) : "a"(data) : "memory","cc");
        }else{
            VCE(2)=slot+128;VCE(3)=1;
            pre_vce(src);
        }
    }
}
static void pre_palette(int frame,int move){
    const u8 *point=smooth_fades?PRE_SMOOTH+6*frame:
        (pre_steady?PRE_STEADY:PRE_TIMELINE)+4*frame;
    int index=(point[0]<<8)|point[1];
    if(smooth_fades&&frame>=2600){
        pre_inks(PRE_TITLE_KEYS+6*(frame-2600),move);
    }else if(index!=pre_key){
        const u16 *key=PRE_PALETTES+index*2;
        palette(0,PRE_VCE+key[0]*256,frame<660?16:256);
        cram_write(0,PRE_CRAM+key[1]*16,16);
        pre_key=index;
    }
    if(smooth_fades){
        if(frame<658){
            PCERAM(0x2b)=point[4];PCERAM(0x2c)=point[5];
            PCERAM(0x2d)=(frame-58)%120;
            pre_job(1);
        }else if(frame<984)pre_ramp(2,frame-814,169);
        else if(frame>=1050&&frame<1550)pre_ramp(3,frame-1050,500);
        else if(frame>=2197&&frame<2497)pre_ramp(4,frame-2197,300);
        else {gains(point[4],point[5]);BTN(3)=point[2];return;}
        gains(PCERAM(0x30),PCERAM(0x31));
    }
    BTN(3)=point[2];
}
static void pre_mark(const u32 *p,int size,const u32 *md){
    copy32((volatile u32*)0x220000,p,896);
    copy32((volatile u32*)0x222000,p+896,(size-3584)>>2);
    if(smooth_fades){
        vram(PLANE);putdata(md,896);
        vram(0);putdata(md+896,(size-3584)>>2);
    }
}
static void pre_station(void){
    no_sprites();
    copy32((volatile u32*)0x220000,PRE_GAS,LEN_GAS>>2);
    vram(0);putdata(PRE_NOISE,LEN_NOISE>>2);
    vram(PLANE);putdata(PRE_PLANE,LEN_PLANE>>2);
    vram(0xe000);putdata(PRE_ROWS,LEN_ROWS>>2);
    VC=0x8d38;VC=0x8b03;
}
static void pre_title(void){
    VC=0x8f02;VC=0x8b00;VC=0x857e;VC=0x8230;
    no_sprites();clear();
    vram(0);
    for(int i=0;i<16;i++)VD=0;
    if(smooth_fades){
        putdata(PRE_TITLE_EXTRA,LEN_TITLE_EXTRA>>2);
        sprite_shade(1,PRE_TITLE_TONES,LEN_TITLE_TONES>>4);
        copy32((volatile u32*)0x220000,PRE_AURA,LEN_AURA>>2);
        W(0x22f7fe)=0;
        for(int i=0;i<224;i++)W(0x22f800+2*i)=i;
        VCE(6)=0xa1;
    }else{
        putdata(PRE_LETTERS,LEN_LETTERS>>2);
        copy32((volatile u32*)0x220000,PRE_TITLE,LEN_TITLE>>2);
    }
    pre_key=-1;camx=camy=0;
}
static void pre_letters(int t){
    /* Independent 16-line bands let all letters share one continuous
     * reflection. The two narrow ends of the B share the fifth bank. */
    static const u8 inks[]={5,1,3,4,5};
    if(t<0)t=0;
    count=0;
    for(int i=0;i<9;i++){
        int left=(t>=151?PRE_END[i]:smooth_fades?PRE_GLIDE[9*t+i]:
                  PRE_START[i]+((PRE_STEP[i]*t+128)>>8))-12;
        if(left<=-24||left>=256)continue;
        for(int part=0;part<(smooth_fades?3:2);part++){
            u16 *p=sat[count++];
            p[0]=smooth_fades?SPR_Y(203+part*16,inks[part+1]):203u+part*24;
            p[1]=(smooth_fades?0x900:0xa00)|count;
            p[2]=1+18*i+(smooth_fades?part*6+((inks[part+1]&3)<<13):part*9);
            p[3]=128+left;
        }
    }
    if(smooth_fades){
        /* The tall B never changes layer during the halo fade. Five
         * 32x24 pieces carry the original two lines of fine print. */
        for(int i=0;i<5;i++){
            u16 *p=sat[count++];
            p[0]=SPR_Y(187+16*i,inks[i]);p[1]=0x900|count;
            p[2]=163+6*i+((inks[i]&3)<<13);p[3]=128+126;
        }
        for(int i=0;i<5;i++){
            u16 *p=sat[count++];
            p[0]=SPR_Y(308,2);p[1]=0xe00|count;
            p[2]=0x4000+193+12*i;p[3]=128+48+32*i;
        }
    }
    flush_actors();
}
static void pre_black(void){
    BTN(3)=63;
    VCE(6)=0;
    exposure(255);
    VC=0x8f02;VC=0x8b00;VC=0x857e;VC=0x8230;
    camx=camy=0;no_sprites();clear();pre_key=-1;
}
static int pre_elapsed;
static unsigned pre_last;
static void pre_reset(void){pre_elapsed=0;pre_last=BTN(3);}
static void pre_tick(void){
    wait_frame(pre_last);
    unsigned now=BTN(3);
    pre_elapsed+=(u8)(now-pre_last);pre_last=now;
}
static int pre_run(void){
    int scene=-1,playing=0,noise=1;
    cue(0);pre_black();pre_reset();
    while(pre_elapsed<3552){
        int t=pre_elapsed;
        unsigned edge=pre_buttons();
        int skip_mark=smooth_fades?(t>=183&&t<=627):
            ((t>=328&&t<=447)||(t>=508&&t<=627));
        if(edge&&(skip_mark||(t>=802&&t<=2494))){
            return t<660?1:2;
        }
        if((edge&(MENU_KEY|OK|BACK))&&t>=2673&&t<3490)return t<3321?3:4;
        int next=t<298?0:t<478?1:t<658?2:t<2497?3:4;
        /* The enhanced timeline schedules each upload in the blackout
         * before its first gain step. Keep the three reference cuts intact. */
        if(smooth_fades&&t<658)next=PRE_SMOOTH[6*t+3];
        if(next!=scene){
            if(scene>=0){BTN(3)=63;publish(t<658?6:t<2497?7:8,t,0);}
            if(next==0)pre_mark(PRE_NINTENDO,LEN_NINTENDO,PRE_NINTENDO_MD);
            if(next==1)pre_mark(PRE_APE,LEN_APE,PRE_APE_MD);
            if(next==2)pre_mark(PRE_HALKEN,LEN_HALKEN,PRE_HALKEN_MD);
            if(next==5)pre_mark(PRE_BOOTHUSH,LEN_BOOTHUSH,PRE_BOOTHUSH_MD);
            if(next==6)pre_mark(PRE_STINGFELD,LEN_STINGFELD,PRE_STINGFELD_MD);
            if(next==3)pre_station();
            if(next==4)pre_title();
            scene=next;
        }
        if(t>=720&&!playing){cue(1);playing=1;}
        if(t>=1550&&noise){VC=0x8b00;clear();noise=0;}
        if(t<63||(!smooth_fades&&((t>=298&&t<303)||(t>=478&&t<483)))||
           (t>=658&&t<815)||(t>=2497&&t<2600))
            BTN(3)=63;
        else {
            int move=t<2675?0:t-2675;
            if(t>=2600&&!smooth_fades)pre_letters(move);
            pre_palette(t,move);
        }
        publish(t<660?6:t<2497?7:8,t,0);
        pre_tick();
    }
    return 0;
}
/* 1 publisher jump, 2 gas station jump, 3 title cut, 5 after credits. */
static int pre_short(int kind){
    int begin=kind==1?84:kind==2?82:kind==3?28:35;
    int duration=kind==3?4:kind==1?9:7;
    int prepared=0;
    if(kind!=3)cue(2);
    pre_reset();
    while(pre_elapsed<begin+824){
        int t=pre_elapsed;
        unsigned edge=pre_buttons();
        if(t>=begin+56&&t<begin+762&&(edge&(MENU_KEY|OK|BACK)))return 1;
        if(t<duration){
            if(kind==5&&smooth_fades)BTN(3)=63;
            else if(t>=2){
                /* The short jump may start mid-dissolve. Keep the relative
                 * layer gains and attenuate the finished mix, including ADD. */
                if(smooth_fades){
                    int i=(kind==1||kind==2)?64:0;
                    BTN(3)=i|((t-1)*63/(duration-1));
                }else BTN(3)=63*(t-1)/(duration-1);
            }
        }else if(t<begin){
            BTN(3)=63;
            if(!prepared){
                publish(8,t,0);pre_title();pre_letters(151);
                pre_palette(3491,-1);BTN(3)=63;prepared=1;
            }
        }else{
            int n=t-begin;
            if(smooth_fades){
                pre_palette(3306+n%186,-1);
                exposure(n>=764?255-rise(n-763,57):kind==3?255:rise(n+1,7));
            }else{
                BTN(3)=(n<6&&kind!=3)?(3-n/2)*16:0;
                if(n>=764)BTN(3)=((n-764)/4+1)*63/15;
            }
        }
        publish(8,t,0);pre_tick();
    }
    return 0;
}
static void pre_fade(void){
    cue(3);pre_reset();
    while(pre_elapsed<79){
        int t=pre_elapsed;
        if(smooth_fades){
            BTN(3)=0;
            exposure(255-rise(t-1,57));
        }else BTN(3)=t<2?0:t>=58?63:((t-2)/4+1)*63/15;
        pre_buttons();publish(8,t,0);pre_tick();
    }
    pre_black();init_video();pre_key=-1;
}
static int pre_boot(void){
    pre_steady=INFO(49)!=2;
    int action=pre_run();
    for(;;){
        if(action==4||(action&&pre_short(action))){
            pre_fade();setup_begin();cinematic=0;
            int option=0;
            pre_reset();
            while(!option){
                unsigned edge=pre_buttons();
                option=setup_step(prev,edge);
                if(su_state==SU_HOLD){
                    int elapsed=(u8)(BTN(3)-su_confirmed);
                    if(option)break;
                    if(elapsed>=SU_FADE_START){
                        /* Sample the confirmation fade at the display rate.
                         * Keep the older seven-step presentation available. */
                        int t=elapsed-SU_FADE_START;
                        cinematic=1;
                        exposure(255-(INFO(49)==3?rise(t/2,7):rise(t+1,15)));
                        publish(setup_phase(),0,0);
                        pre_tick();
                        continue;
                    }
                }
                if(smooth_fades&&option){
                    /* Continue or return to title, even during file fade-in. */
                    scene_ramp(0,setup_phase(),0,0,rise(pre_elapsed+1,29));
                    prev=read_buttons();
                    break;
                }
                if(smooth_fades){
                    BTN(3)=0;
                    exposure(rise(pre_elapsed+1,29));
                }else if(pre_elapsed<28)BTN(3)=63-(1+pre_elapsed/2)*63/15;
                else BTN(3)=0;
                publish(setup_phase(),0,0);
                /* A second video exposure on the intervening 60 Hz tick.
                 * Keep keys, keyboard repeat and character poses at 30 Hz. */
                if(smooth_fades&&pre_elapsed<28){
                    int before=pre_elapsed;
                    cinematic=1;
                    pre_tick();
                    if(pre_elapsed==before+1){
                        exposure(rise(pre_elapsed+1,29));
                        publish(setup_phase(),0,0);
                        pre_tick();
                    }
                    cinematic=0;
                }else pre_tick();
            }
            cinematic=1;
            if(option>0)return option;
            action=5;
        }else{
            pre_black();BTN(3)=0;cue(8);
            attract_play();
            action=5;
        }
    }
}

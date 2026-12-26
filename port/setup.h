/* EarthBound US file select, setup dialogs and naming. 68000-side controls
 * and persistence adapted from Phase Distorter, generated/us/game/cutscenes/
 * intro/file_select_menu_loop and dialogue/prompts/text_input_dialog.
 * See LICENSE-Phase-Distorter.txt. All controls and text are live guest data. */
#pragma once
#include "setup_data.h"

enum {SU_FILES,SU_OPTIONS,SU_COPY_TO,SU_ERASE,SU_PACE,SU_AUDIO,SU_TASTE,
      SU_QUESTION,SU_KEYS,SU_FINAL,SU_HOLD};
static int su_state,su_slot,su_idx,su_speed,su_flavor,su_sound,su_who,su_focus,su_case;
static int su_age,su_tick,su_repeat,su_trial,su_delay,su_next,su_last_pose,su_last_party;
static int su_names_active;
static char su_names[7][7];

/* The normal guest works from the first 320 bytes. On boot, snapshot that
 * work area into its numbered slot before presenting the file menu. A slot
 * marker is set only on launch, so copy/delete never resurrect stale data. */
#define SU_RECORD(i) ((volatile u8 *)0x5f0200 + (i)*512)
#define SU_ACTIVE B(0x5f01ff)
#define SU_WORK ((volatile u8 *)0x5f0000)
static int su_used(int i){
    volatile u8 *p=SU_RECORD(i);
    return p[0]==0x50 && p[1]==0x44;
}
static void su_copy(volatile u8 *to,const volatile u8 *from){
    for(int j=0;j<320;j++)to[j]=from?from[j]:0;
}
static int su_max(int i){return i<4?5:6;}
static int su_len(const char *s){int n=0;while(s[n])n++;return n;}
static void su_read_name(char *out,int slot,int which){
    volatile u8 *p=SU_RECORD(slot)+240+7*which;
    int k=0;
    while(k<su_max(which)&&p[k]>=32&&p[k]<=127){out[k]=p[k];k++;}
    if(!k){const char *s=su_defaults[which*7];while(*s)out[k++]=*s++;}
    out[k]=0;
}
static void su_settings(int slot){
    const volatile u8 *p=SU_RECORD(slot);
    su_speed=p[289]<3?p[289]:1;
    su_sound=p[290]&1;
    su_flavor=p[291]<5?p[291]:0;
}
static void su_write_settings(volatile u8 *p){
    p[289]=su_speed;p[290]=su_sound;p[291]=su_flavor;
}
static int su_launch(int resume){
    if(resume){
        su_settings(su_slot);
        for(int j=0;j<7;j++)su_read_name(su_names[j],su_slot,j);
    }
    su_copy(SU_WORK,resume?SU_RECORD(su_slot):0);
    for(int i=0;i<7;i++)for(int j=0;j<7;j++)SU_WORK[240+i*7+j]=su_names[i][j];
    su_write_settings(SU_WORK);
    SU_ACTIVE=su_slot+1;su_names_active=1;
    return resume?2:1;
}
static inline const char *setup_name(int i){
    return su_names_active?su_names[i]:su_defaults[i*7];
}
static int su_letter(char c){return (c>='A'&&c<='Z')||(c>='a'&&c<='z');}
static inline const char *setup_dialogue(const char *s){
    static char out[1536];
    if(!su_names_active||!s||!*s)return s;
    const char *p=s;
    char *dst=out;
    while(*p&&dst<out+sizeof(out)-8){
        if(p==s||!su_letter(p[-1])){
            int key=0;
            for(;key<7;key++){
                const char *a=su_defaults[key*7],*b=p;
                while(*a&&*a==*b){a++;b++;}
                if(!*a&&!su_letter(*b)){
                    const char *q=setup_name(key);while(*q)*dst++=*q++;
                    p=b;break;
                }
            }
            if(key<7)continue;
        }
        *dst++=*p++;
    }
    *dst=0;return out;
}

/* The HuC6270 displays windows as indexed tiles. Name entry uses five/six
 * variable-width characters, so compose the currently edited line in VRAM. */
static u16 su_map[29][32];
static int su_free;
static void su_put(int a,int b,int tile,int pal){
    const u16 t=(pal<<12)|tile;
    su_map[b][a]=(t>>8)|(t<<8);
}
static void su_refresh(void){
    for(int y0=0;y0<29;y0++)
        copy32((volatile u32 *)(0x220000+y0*128),(const u32 *)su_map[y0],16);
}
static void su_clear(void){
    su_free=1400;
    for(int y0=0;y0<29;y0++)for(int x0=0;x0<32;x0++)
        su_put(x0,y0,SU_SOLID,4-((x0^y0)&1));
}
static void su_box(int id){
    const u8 *rect=su_windows+4*id;
    int a=rect[0],b=rect[1],w=rect[2],h=rect[3];
    const u16 *tiles=su_frames+(su_flavor?9:0);
    for(int j=0;j<h;j++){
        int r=(!j?0:j==h-1?6:3);
        for(int k=0;k<w;k++){
            int col=!k?0:k==w-1?2:1;
            int palette_bank=4-((a+k+b+j)&1);
            int tile=tiles[r+col];
            if(r==3&&col==1){tile=su_pointer[4];palette_bank=0;}
            su_put(a+k,b+j,tile,palette_bank);
        }
    }
}
static void su_print(int a,int b,int id,int highlight){
    const u16 *line=su_labels[id];
    int n=*line++,p=highlight?6:0;
    for(int i=0;i<n&&a+i<32;i++){
        su_put(a+i,b,*line++,p);
        su_put(a+i,b+1,*line++,p);
    }
}
static COLD void su_dynamic(int a,int b,const char *s,int pad,int width,int hi){
    /* Each row keeps a rolling 16-bit glyph mask spanning adjacent cells. */
    u8 strips[9][16];
    for(int i=0;i<9;i++)for(int j=0;j<16;j++)strips[i][j]=0;
    int px=0;
    while(*s){
        int code=(unsigned char)*s++-32;
        if(code<0||code>=96)code=0;
        if(px+su_widths[code]>8*width)break;
        const u8 *glyph=su_ink+code*16;
        int k=px>>3,shift=8-(px&7);
        for(int row=0;row<16;row++){
            unsigned bits=glyph[row]<<shift;
            strips[k][row]|=bits>>8;
            strips[k+1][row]|=bits;
        }
        px+=su_widths[code]+1;
    }
    for(int i=0;i<pad;i++){
        int k=px>>3,shift=8-(px&7);
        if(k>=width)break;
        for(int row=5;row<=8;row++){
            unsigned dots=i?(row==6||row==7?0xc0u:0u):
                          (row==6||row==7?0x70u:0x20u);
            unsigned bits=dots<<shift;
            strips[k][row]|=bits>>8;
            strips[k+1][row]|=bits;
        }
        px+=i?3:6;
    }
    for(int k=0;k<width;k++){
        for(int row=0;row<2;row++){
            int t=su_free++;
            volatile u16 *v=(volatile u16 *)(0x220000+t*32);
            for(int i=0;i<8;i++)v[i]=0xffffu^strips[k][row*8+i];
            for(int i=8;i<16;i++)v[i]=0;
            su_put(a+k,b+row,t,hi?6:0);
        }
    }
}
static void su_arrow(int a,int b,int phase){
    su_put(a,b,su_pointer[phase],1);su_put(a,b+1,su_pointer[phase+1],1);
}
static int su_keyx(int index){
    if(index<56)return (index%14)*2;
    static const u8 tail[]={0,7,22,24,0,17,25};
    return tail[index-56];
}
static int su_keyy(int index){return index<56?index/14:index<60?4:6;}
static int su_valid(int index){return index>=56||su_grid[index]!=0;}
static void su_move(int dx,int dy){
    int cx=su_keyx(su_focus),cy=su_keyy(su_focus);
    int line=cy;
    if(dy){line=(line+dy+7)%7;if(line==5)line+=dy;}
    int best=999,selected=su_focus;
    for(int i=0;i<63;i++){
        if(!su_valid(i)||su_keyy(i)!=line)continue;
        int d=(su_keyx(i)-cx);
        if(dx){d*=dx;if(d<=0)d+=28;}else d=mag(d);
        if(d<best){best=d;selected=i;}
    }
    su_focus=selected;
}
static COLD void su_pointer_draw(void){
    int phase=(su_tick/6)&1?2:0;
    switch(su_state){
    case SU_FILES:su_arrow(2,3+su_slot*2,phase);break;
    case SU_OPTIONS:su_arrow(6+su_idx*5+(su_idx==1),10,phase);break;
    case SU_COPY_TO:su_arrow(2,3+su_idx*2,phase);break;
    case SU_ERASE:su_arrow(11+su_idx*5,15,phase);break;
    case SU_PACE:su_arrow(4,17+su_speed*2,phase);break;
    case SU_AUDIO:su_arrow(9,18+su_sound*2,phase);break;
    case SU_TASTE:su_arrow(15,16+su_flavor*2,phase);break;
    case SU_QUESTION:if(!su_delay)su_put(28,7,su_prompt[(su_flavor?2:0)+(su_tick/6&1)],7);break;
    case SU_KEYS:su_arrow(2+su_keyx(su_focus),10+su_keyy(su_focus)*2,phase);break;
    case SU_FINAL:su_arrow(19+su_idx*4,22,phase);break;
    }
}
/* A soft-wrapped line retains the US font's one-pixel spacing. The two
 * windows beneath it touch at their left corners. The opaque corner join
 * excludes the checkerboard pixels that ordinary outer corners show. */
static void su_wrapped_style(void){
    const u16 *line=su_labels[SU_STYLE2];
    for(int y0=0;y0<2;y0++){
        u16 carry[8]={0};
        for(int x0=0;x0<line[0];x0++){
            int tile=su_free++;
            const u8 *in=(const u8 *)SU_TILES+(line[1+x0*2+y0]-256)*32;
            volatile u16 *out=(volatile u16 *)(0x220000+tile*32);
            for(int row=0;row<8;row++){
                unsigned ink=255-in[2*row+1];
                out[row]=65535^((ink>>1)|carry[row]);
                carry[row]=(ink&1)<<7;
                out[row+8]=0;
            }
            su_put(15+x0,14+y0,tile,0);
        }
    }
}
static void su_join(void){
    for(int i=0;i<2;i++){
        int tile=su_free++;
        int src=su_frames[(su_flavor?9:0)+i*6];
        const u8 *s=(const u8 *)SU_TILES+(src-256)*32;
        volatile u8 *dst=(volatile u8 *)(0x220000+tile*32);
        for(int row=0;row<16;row++){
            dst[row]=s[row]|s[16+(row&~1)];
            dst[16+row]=0;
        }
        su_put(8,15+7*i,tile,7);
    }
}
static COLD void su_files(void){
    su_box(19);
    for(int i=0;i<3;i++){
        int row=3+i*2,selected=su_state!=SU_FILES&&su_slot==i;
        if(!su_used(i))su_print(3,row,SU_SLOT0+i,selected);
        else{
            char name[7];
            su_read_name(name,i,0);
            const volatile u8 *record=SU_RECORD(i);
            int experience=record[14]*256+record[15],lv=1;
            while(lv<20&&xp_table[lv]<=(unsigned)experience)lv++;
            su_print(3,row,SU_DIGIT0+i,selected);
            su_dynamic(5,row,name,0,5,selected);
            su_print(11,row,SU_LEVEL,0);
            char n[3]={(char)('0'+lv/10),(char)('0'+lv%10),0};
            su_dynamic(15,row,n+(lv<10),0,2,0);
            su_print(18,row,SU_TEXT,0);
            su_print(25,row,SU_FAST+(record[289]>2?1:record[289]),0);
        }
    }
    if(su_state==SU_FILES)return;
    if(su_state==SU_OPTIONS){
        su_box(20);
        for(int i=0;i<4;i++)su_print(7+i*5+(i==1),10,SU_RESUME+i,0);
    }else if(su_state==SU_ERASE){
        su_box(47);su_print(4,11,SU_DELETEASK,0);
        su_print(12,15,SU_NO,0);su_print(17,15,SU_YES,0);
    }else if(su_state==SU_COPY_TO){
        su_box(20);su_print(7,10,SU_DEST,0);
    }else{
        su_box(24);su_print(4,15,SU_SPEED,0);
        for(int i=0;i<3;i++)su_print(5,17+2*i,SU_FAST+i,su_state!=SU_PACE&&su_speed==i);
        if(su_state==SU_PACE)return;
        su_box(25);su_join();su_print(9,16,SU_SOUND,0);
        for(int i=0;i<2;i++)su_print(10,18+2*i,SU_STEREO+i,su_state!=SU_AUDIO&&su_sound==i);
        if(su_state==SU_AUDIO)return;
        su_box(50);su_print(15,12,SU_STYLE1,0);su_wrapped_style();
        for(int i=0;i<5;i++)su_print(16,16+2*i,SU_PLAIN+i,0);
    }
}
static COLD void su_naming(void){
    if(su_state==SU_FINAL||su_state==SU_HOLD){
        for(int i=0;i<5;i++){
            su_box(29+i);
            su_dynamic(i==4?21:8,i==4?4:4+4*i,su_names[i],0,i==4?6:5,0);
        }
        for(int i=0;i<2;i++){
            su_box(34+i);su_print(16,8+6*i,SU_FOOD+i,0);
            const char *item=su_names[5+i];
            int w=0;
            for(const char *t=item;*t;t++)w+=su_widths[(unsigned char)*t-32]+1;
            int cells=w/8+1;
            if(cells>6)cells=6;
            su_dynamic(27-cells,10+6*i,item,0,cells,0);
        }
        su_box(36);su_print(5,22,SU_SURE,0);
        su_print(20,22,SU_YEP,su_state==SU_HOLD);su_print(24,22,SU_NOPE,0);
        if(su_state==SU_HOLD){su_put(22,22,su_pointer[4],6);su_put(22,23,su_pointer[5],6);}
        return;
    }
    su_box(26);su_box(27);
    su_dynamic(6,5,su_names[su_who],su_max(su_who)-su_len(su_names[su_who]),6,0);
    su_print(14,5,SU_ASK0+su_who,0);
    if(su_state!=SU_KEYS)return;
    su_box(28);
    for(int idx=0;idx<70;idx++){
        int c=su_grid[su_case*70+idx];
        if(c)su_print(3+2*(idx%14),10+2*(idx/14),SU_ASCII0+c-32,0);
    }
    su_print(3,18,SU_CAP,0);su_print(10,18,SU_LOWER,0);
    su_print(3,22,SU_DONT,0);su_print(20,22,SU_BACK,0);su_print(28,22,SU_OK,0);
}
static COLD void su_redraw(void){
    su_clear();
    if(su_state<SU_QUESTION)su_files();else su_naming();
    su_pointer_draw();su_refresh();
}
static void su_paint(int brightness){
    const u16 *p=su_palette+su_flavor*128;
    if(brightness==7){palette(0,p,128);return;}
    u16 dim[128];
    for(int i=0;i<128;i++){
        int col=p[i];
        dim[i]=((((col>>6)&7)*brightness/7)<<6)|((((col>>3)&7)*brightness/7)<<3)|
            ((col&7)*brightness/7);
    }
    palette(0,dim,128);
}
static void su_obj_palette(const u16 *p,int brightness){
    if(brightness==7){sprite_palette(0,p);return;}
    u16 dim[16];
    for(int i=0;i<16;i++){
        unsigned c=p[i];
        dim[i]=((((c>>10)&31)*brightness/7)<<10)|((((c>>5)&31)*brightness/7)<<5)|
               ((c&31)*brightness/7);
    }
    sprite_palette(0,dim);
}
static void su_sprite(int a,int b,int w,int tile){
    u16 *s=sat[count++];
    s[0]=SPR_Y(128+b,0);s[1]=((w-1)<<10)|(3<<8)|count;s[2]=tile;s[3]=a+128;
}
static COLD void su_preview(void){
    if(su_state<SU_QUESTION){no_sprites();return;}
    if(su_state>=SU_FINAL){
        int stance=(su_age>>3)&1;
        if(stance==su_last_party)return;
        if(su_last_party<0){
            su_obj_palette(su_party_rgb555,7);
            sprite_shade(1,SU_PARTY_TONES,160);
            vram(32);putdata(SU_PARTY,1280);
        }
        count=0;
        for(int i=0;i<5;i++)su_sprite(i==4?120:24,i==4?22:22+i*32,4,1+16*(i+stance*5));
        flush_actors();su_last_party=stance;su_last_pose=-1;return;
    }
    int begin=su_ranges[2*su_who],len=su_ranges[2*su_who+1],index=su_age>>1;
    if(index>=len)index=12+(index-12)%(len-12);
    int elapsed=(su_who==6?42:24)-su_delay;
    int id=(su_delay&&elapsed>=4)?su_seq[su_exits[su_who]+((elapsed-4)>>1)]:su_seq[begin+index];
    if(id==su_last_pose)return;
    if(su_last_pose<0)su_obj_palette(su_rgb555+su_who*16,7);
    sprite_shade(1,SU_TONES+id*160,40);
    vram(32);putdata(SU_POSES+id*320,320);
    count=0;
    su_sprite(0,0,4,1);su_sprite(32,0,1,17);
    su_sprite(0,32,4,21);su_sprite(32,32,1,37);
    flush_actors();su_last_pose=id;
}
static inline int setup_phase(void){return su_state>=SU_QUESTION?10:9;}
static void su_enter(int stage){
    su_state=stage;su_tick=su_delay=su_repeat=0;su_idx=0;
    if(stage==SU_QUESTION){
        su_age=0;su_case=0;su_focus=0;su_trial=-1;
        su_last_pose=su_last_party=-1;
    }
    if(stage==SU_FINAL)su_age=0;
    if(stage==SU_COPY_TO){
        su_idx=su_slot;
        for(int i=0;i<3;i++)if(!su_used(i)){su_idx=i;break;}
    }
    su_redraw();su_preview();
}
static COLD void setup_begin(void){
    if(SU_ACTIVE>0&&SU_ACTIVE<4&&SAVE[0]==0x5044)su_copy(SU_RECORD(SU_ACTIVE-1),SU_WORK);
    SU_ACTIVE=0;
    su_slot=su_flavor=su_sound=su_who=su_names_active=su_age=0;su_speed=1;
    for(int i=0;i<7;i++)for(int j=0;j<7;j++)su_names[i][j]=0;
    camx=0;camy=1;
    VC=0x8f02;VC=0x857e;VC=0x8230;
    vram(0);for(int i=0;i<16;i++)VD=0;
    /* pre_black already cleared Plane A and the sprite table. Repeating
     * a 1792-word fill here can miss the first file-select fade tick. */
    for(int j=0;j<64;j++)CACHE[j]=0;
    copy32((volatile u32 *)0x222000,SU_TILES,SU_TILE_WORDS);
    su_paint(7);su_enter(SU_FILES);
}
static void su_suggest(void){
    su_trial=(su_trial+1)%7;
    int i=0;
    const char *s=su_defaults[su_who*7+su_trial];
    while(*s)su_names[su_who][i++]=*s++;
    su_names[su_who][i]=0;
}
static void su_accept(void){
    if(!su_names[su_who][0])return;
    su_next=su_who==6?SU_FINAL:SU_QUESTION;
    su_delay=su_who==6?42:24;
    su_redraw();
}
static COLD void su_edit(int edge,int dx,int dy){
    char *s=su_names[su_who];
    int n=su_len(s);
    if(edge&DUEL){su_suggest();su_accept();return;}
    if(su_state==SU_QUESTION){
        if(edge&(OK|MENU_KEY|BACK))su_enter(SU_KEYS);
        return;
    }
    if(dx||dy)su_move(dx,dy);
    else if((edge&BACK)||((edge&OK)&&su_focus==61)){
        if(n)s[n-1]=0;
        else if(su_who){--su_who;su_enter(SU_QUESTION);return;}
        else{cue(3);su_enter(SU_TASTE);return;}
    }else if((edge&MENU_KEY)||((edge&OK)&&su_focus==62)){
        su_accept();return;
    }else if(edge&OK){
        if(su_focus==60)su_suggest();
        else if(su_focus==56||su_focus==57)su_case=su_focus-56;
        else if(n<su_max(su_who)){
            int k=su_focus>57?67+su_focus-58:su_focus;
            s[n]=su_grid[su_case*70+k];s[n+1]=0;
        }
    }
    su_redraw();
}
/* The source holds Yep for 192 ticks and fades over the next 15.
 * Use the display clock rather than the number of menu redraws. */
enum { SU_FADE_START=192, SU_ONETT_TICKS=207 };
static u8 su_confirmed,su_dismissed;
static COLD int setup_step(unsigned keys,unsigned edge){
    if(edge&16)edge|=LEFT;
    if(edge&32)edge|=RIGHT;
    if(keys&16)keys|=LEFT;
    if(keys&32)keys|=RIGHT;
    ++su_tick;++su_age;
    if(su_state==SU_HOLD){
        int elapsed=(u8)(BTN(3)-su_confirmed);
        if(elapsed>=SU_ONETT_TICKS){
            cue(4);
            return su_launch(0);
        }
        /* The windows and party leave together, one tick before the
         * checkerboard fades out. Do not redraw them during that fade. */
        if(elapsed>=SU_FADE_START-3){
            cinematic=1;
            if(elapsed>=SU_FADE_START-2&&!su_dismissed){
                su_clear();su_refresh();no_sprites();su_dismissed=1;
            }
        }else su_preview();
        return 0;
    }
    if(su_delay){
        if(!--su_delay){
            if(su_next==SU_QUESTION&&su_state>=SU_QUESTION)su_who++;
            su_enter(su_next);
        }else{
            if(su_state>=SU_QUESTION && su_delay==(su_who==6?38:20)){
                su_state=SU_QUESTION;su_redraw();
            }
            if(su_state==SU_QUESTION&&su_who==6&&su_delay==8){su_clear();su_refresh();}
            su_preview();
        }
        return 0;
    }
    if(!(keys&15))su_repeat=0;
    else if(++su_repeat>12&&!(su_repeat%3))edge|=keys&15;
    if(!edge){
        if(su_tick%6==0){su_pointer_draw();su_refresh();}
        su_preview();return 0;
    }
    ++serial;
    int dx=!!(edge&RIGHT)-!!(edge&LEFT),dy=!!(edge&DOWN)-!!(edge&UP);
    int d=dy?dy:dx;
    int enter_key=edge&(OK|MENU_KEY);
    int cancel=edge&BACK;
    if(su_state==SU_KEYS||su_state==SU_QUESTION){
        su_edit(edge,dx,dy);su_preview();return 0;
    }
    if(su_state==SU_FILES){
        su_slot=(su_slot+3+d)%3;
        if(cancel)return -1;
        if(enter_key){
            if(su_used(su_slot)){su_settings(su_slot);su_enter(SU_OPTIONS);}
            else{su_speed=1;su_sound=su_flavor=0;su_enter(SU_PACE);}
            /* Apply the selected file's palette before publishing its windows. */
            su_paint(7);
            return 0;
        }
    }else if(su_state==SU_OPTIONS){
        su_idx=(su_idx+d+4)%4;
        if(cancel)su_enter(SU_FILES);
        else if(enter_key){
            if(!su_idx)return su_launch(1);
            if(su_idx==1){
                if(!su_used(0)||!su_used(1)||!su_used(2))su_enter(SU_COPY_TO);
            }else su_enter(su_idx==2?SU_ERASE:SU_PACE);
        }
    }else if(su_state==SU_COPY_TO){
        if(d)do{su_idx=(su_idx+d+3)%3;}while(su_used(su_idx));
        if(cancel)su_enter(SU_OPTIONS);
        else if(enter_key){
            su_copy(SU_RECORD(su_idx),SU_RECORD(su_slot));su_slot=su_idx;su_enter(SU_FILES);
        }
    }else if(su_state==SU_ERASE){
        if(d)su_idx^=1;
        if(cancel||enter_key){
            if(!cancel&&su_idx)su_copy(SU_RECORD(su_slot),0);
            su_enter(SU_FILES);
        }
    }else if(su_state==SU_PACE){
        su_speed=(su_speed+d+3)%3;
        if(cancel)su_enter(su_used(su_slot)?SU_OPTIONS:SU_FILES);
        else if(enter_key)su_enter(SU_AUDIO);
    }else if(su_state==SU_AUDIO){
        if(d)su_sound^=1;
        if(cancel)su_enter(SU_PACE);
        else if(enter_key)su_enter(SU_TASTE);
    }else if(su_state==SU_TASTE){
        su_flavor=(su_flavor+d+5)%5;
        if(d)su_paint(7);
        if(cancel)su_enter(SU_AUDIO);
        else if(enter_key){
            if(su_used(su_slot)){su_write_settings(SU_RECORD(su_slot));su_enter(SU_FILES);}
            else{cue(6);su_delay=11;su_next=SU_QUESTION;}
        }
    }else if(su_state==SU_FINAL){
        if(d)su_idx^=1;
        if(cancel||(enter_key&&su_idx)){
            su_who=0;su_enter(SU_QUESTION);
        }else if(enter_key){su_confirmed=BTN(3);su_dismissed=0;cue(7);su_enter(SU_HOLD);}
    }
    su_redraw();su_preview();return 0;
}

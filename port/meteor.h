/* The three Onett flyovers and Ness's wake-up. These are camera tracks,
 * not captured screens. The 68000 feeds the same PCE map as free play and
 * sends the cast, scenery props and card lettering to the Genesis VDP. */
typedef struct { u16 left,top; u8 shot,light; } MeteorFrame;
typedef struct { int16_t dx,dy; u16 tile,shape; } MeteorPart;
#include "meteor_data.h"

static int meteor_room_active;
static void meteor_colors(int room,int light){
    palette(32,MET_BG+((room<<4)+light)*96,96);
    const u16 *rgb=MET_RGB555+light*48;
    for(int i=0;i<3;++i)sprite_palette(i,rgb+i*16);
}

static void meteor_sprite(int id,int px,int py){
    const MeteorPart *s=MET_PARTS+id*2;
    for(int i=0;i<2&&s[i].tile;i++){
        int a=px-camx+s[i].dx,b=py-camy+s[i].dy;
        if(a<=-32||a>=256||b<=-32||b>=224)continue;
        u16 *p=sat[count++];
        p[0]=SPR_Y(b+128,s[i].tile>>13);
        p[1]=s[i].shape|count;
        p[2]=s[i].tile;
        p[3]=a+128;
    }
}
static void meteor_bedroom(int t){
    /* Curtains, window shade, Zs, alternating sleeping poses, then the
       short sequence of left-facing steps that brings Ness out of bed. */
    meteor_sprite(3,8080,1072);
    meteor_sprite(4,8176,1104);
    if(t<12388){
        if(t<12164&&(t<11588||(t-11588)%72>=24))meteor_sprite(5,8152,1080);
        int high=t>=12196?(t<12255||(t>=12279&&(t-12279)%72<48)):
                          (t>=11540&&t<12188&&(t-11540)%72<48);
        meteor_sprite(6+high,8136,1089);
    }else{
        int pose=t==12389?4:(t==12404||t==12405)?7:6;
        meteor_sprite(8+pose,camx+128,camy+111);
    }
}
static void meteor_end_room(void){
    if(!meteor_room_active)return;
    meteor_room_active=0;
    const u16 *night=(const u16 *)0x61f000;
    palette(32,night+(group*8+variant)*96,96);
}
static int meteor_in_room(void){
    if(!meteor_room_active)return 0;
    if(story!=MOM||!style||group!=12||x<7900||y<1010||y>1170){
        meteor_end_room();
        return 0;
    }
    static const u8 index[8]={0,8,2,10,4,12,6,14};
    ++camy; /* SNES first visible scanline. */
    count=0;
    meteor_sprite(8+index[dir&7]+((motion>>3)&1),x,y);
    meteor_sprite(3,8080,1072);
    meteor_sprite(4,8176,1104);
    flush_actors();
    return 1;
}

/* Render the variable-width fourth font at the source baseline, including
 * the name the player actually chose. A card occupies just 64 Plane A tiles. */
static COLD void meteor_card(int number){
    static u16 rows[16][17];
    const char *first=number==0?"The year is 199X":
                      number==1?"Onett, a small town in Eagleland":setup_name(0);
    const char *parts[2]={first,number==2?"'s house":""};
    int width=0;
    for(int p=0;p<2;p++){
        for(const char *c=parts[p];*c;c++){
            unsigned k=(unsigned char)*c-32u;
            width+=MET_WIDTH[k<96?k:0];
        }
    }
    for(int j=0;j<16;j++)for(int k=0;k<17;k++)rows[j][k]=0;
    int at=(254-width)>>1;
    for(int p=0;p<2;p++){
        for(const char *c=parts[p];*c;c++){
            unsigned k=(unsigned char)*c-32u;
            if(k>=96)k=0;
            const u16 *glyph=MET_FONT+k*16;
            int col=at>>4,shift=at&15;
            for(int j=0;j<15;j++){
                unsigned ink=glyph[j+1];
                rows[j][col]|=ink>>shift;
                rows[j][col+1]|=ink<<(16-shift);
            }
            at+=MET_WIDTH[k];
        }
    }
    vram(MET_CARD<<5);
    for(int y0=0;y0<16;y0+=8)for(int tx=0;tx<32;tx++){
        unsigned sh=tx&1?0:8;
        for(int yy=y0;yy<y0+8;yy++){
            unsigned line=rows[yy][tx>>1]>>sh;
            VD=MET_NIBBLES[(line>>4)&15];VD=MET_NIBBLES[line&15];
        }
    }
    for(int j=0;j<2;j++){
        cell(0,13+j);
        for(int i=0;i<32;i++)VD=UI|(MET_CARD+j*32+i);
    }
}
static void meteor_load_field(int next){
    cell(0,13);
    for(int i=0;i<96;i++)VD=0;
    const MeteorFrame *f=MET_TRACK+(next-MET_START);
    field(f->left+128,f->top+112,1);
    /* Prefetch the first camera jump and the vertical overscan needed by
     * the impact. Normal panning then only touches new rows and columns. */
    if(next==8640)draw_area(lasttx-4,lastty-1,38,30);
    if(next==11500)draw_area(999,121,35,34);
}
static void meteor_prepare(int t){
    no_sprites();
    if(t<8640){
        clear();
        sprite_shade(MET_SPRITES,MET_TONES,MET_ART_WORDS/8);
        vram(MET_SPRITES<<5);putdata(MET_ART,MET_ART_WORDS);
        meteor_load_field(8640);
    }
    else if(t<9074)meteor_card(0);
    else if(t<9450)meteor_load_field(9450);
    else if(t<9904)meteor_card(1);
    else if(t<10277)meteor_load_field(10277);
    else if(t<11103)meteor_card(2);
    else if(t>=MET_BEDROOM)meteor_load_field(11500);
}
static void meteor_field(const MeteorFrame *f,int t){
    if(f->shot==4||(f->shot==1&&t<=8643)){
        camx=f->left;camy=f->top;
        lasttx=camx>>3;lastty=camy>>3;
    }else field(f->left+128,f->top+112,0);
    count=0;
    if(f->shot==1||f->shot==2){
        if(t<9559)meteor_sprite(0,1968,1504);
        meteor_sprite(1,2008,1440);
        if(f->shot==2)meteor_sprite(0,2128,1184);
    }else if(f->shot==3)meteor_sprite(2,2664,368);
    else meteor_bedroom(t);
    flush_actors();
}
static COLD void meteor_play(void){
    int shot=-1,light=-1,bedroom=0;
    if(INFO(49)==8)cue(4);
    pre_reset();
    /* Video initialization and the first save happen in the black gap
     * after confirmation. Count that time toward the first shot. */
    if(INFO(49)!=8){
        unsigned elapsed=(u8)(pre_last-su_confirmed);
        if(elapsed>SU_ONETT_TICKS)pre_elapsed=elapsed-SU_ONETT_TICKS;
    }
    while(pre_elapsed<MET_END-MET_START){
        int t=MET_START+pre_elapsed;
        const MeteorFrame *f=MET_TRACK+pre_elapsed;
        pre_buttons();
        /* The last card has three dark ticks before the next cue. Loading
         * VRAM across that boundary would start the rumble four ticks late. */
        if(!bedroom&&t>=MET_BEDROOM){cue(5);bedroom=1;shot=-1;}
        if(!f->shot){
            if(shot){
                BTN(3)=63;
                publish(bedroom?12:11,0,0);
                meteor_prepare(t);
            }
        }else if(f->shot<5){
            meteor_field(f,t);
            if(shot!=f->shot||(!smooth_fades&&f->light!=light))
                meteor_colors(f->shot==4,smooth_fades?15:f->light);
            BTN(3)=0;
        }else{
            if(shot!=f->shot)palette(32,MET_BG,96);
            if(shot!=f->shot||(!smooth_fades&&light!=f->light)){
                VC=0xc062;VC=0;VD=MET_INK[smooth_fades?15:f->light];
            }
            BTN(3)=0;
        }
        if(smooth_fades)exposure(MET_GAIN[pre_elapsed]);
        shot=f->shot;light=f->light;
        publish(bedroom?12:11,f->left+128,f->top+112);
        pre_tick();
    }
    x=8120;y=1106;dir=6;motion=0;style=1;story=MOM;location=LAND_BEDROOM;
    wake=0;mode=WALK;restore=0;cool=0;meteor_room_active=1;
    trail_reset();pcm_tail(600);
}

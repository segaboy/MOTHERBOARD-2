/* The two 256 x 256 planes remain intact in VRAM. The guest issues a new
 * x/y origin for each of their 224 scanlines. Data flow follows the native
 * Phase Distorter BattleBackground::advance and ::sample routines. */
typedef struct {
    u16 x,y,vx,vy,remaining,wave_left;
    u8 track,phase,pal,subtick,old_phase,old_base;
} Oscillator;
static Oscillator waves[2];
static int raster_live,viewer,stock,hide_ui,show_actor,legend,help;
static unsigned raster_clock;
static void cram_write(int start,const u16 *p,int n){
    VC=0xc000|(start<<1);VC=0;
    while(n--)VD=*p++;
}
static int ants;
static void fight_sprites(void){
    const Battle *b=BATTLES+foe;
    int tile=128;
    count=0;
    for(int j=0;j<b->h;j+=32)for(int i=0;i<b->w;i+=32){
        u16 *p=sat[count++];
        p[0]=SPR_Y(240-b->h/2+j,2);p[1]=0xf00|count;p[2]=0x4000|tile;
        p[3]=256-b->w/2+i;tile+=16;
    }
    if(foe==6)for(int i=0;i<ants;i++){
        u16 *p=sat[count++];
        p[0]=SPR_Y(234,4);p[1]=0xf00|count;p[2]=tile;p[3]=i?300:180;
    }
    flush_actors();
}
static void load_planes(const Raster *layers,u16 clip){
    raster_live=1;raster_clock=0;hide_ui=0;
    VC=0x8f02;VC=0x8405; /* Plane B tile map 0xa000 */
    for(int i=0;i<2;i++){
        const Raster *r=layers+i;
        if(!r->size)continue;
        Oscillator *o=waves+i;
        o->x=o->y=o->vx=o->vy=o->track=o->pal=o->old_phase=o->old_base=0;
        o->phase=r->speed;o->remaining=1;o->subtick=0;o->wave_left=r->wave_duration;
        const u32 *art=(const u32 *)(BATTLE_BASE+r->art);
        if(i==0){
            copy32((volatile u32 *)0x220000,art,r->size>>2);
            /* The HuC6280 reuses the title's exchange page during battle.
             * Copy the signed waveform once, through the byte-only bridge. */
            const u8 *wave=(const u8 *)(BATTLE_BASE+r->wave);
            for(int j=0;j<256;j++)PCERAM(0x1000+j)=wave[j];
        }
        else{
            vram(0xa000);putdata(art,512);
            vram(384*32);putdata(art+512,(r->size-2048)>>2);
        }
    }
    W(0x22f7fe)=clip;
    VCE(6)=layers[1].size?0xa3:0xa1;
 }
static void raster_begin(void){
    const Battle *b=BATTLES+foe;
    load_planes(b->layers,b->clip);
    /* Battle and field actors share tile 128. Retire each overwritten
       32x32 slot in SVP RAM before it can be reused by the field. */
    for(unsigned j=0;j<(b->size>>9);j++) CACHE[j]=0;
    ants=foe==6?2:0;
    vram(128*32);putdata((const u32 *)(BATTLE_BASE+b->art),b->size>>2);
    sprite_shade(128,(const u32 *)(BATTLE_BASE+b->tones),b->size>>5);
    sprite_palette(2,b->palette);
    if(foe==6)sprite_palette(4,b->companions);
    if(!viewer||show_actor)fight_sprites();
}
static void stone_sprites(int tick){
    if(!tick){
        /* Upload only the 8 active (unlit or lit) 32x32 icons plus 4 orb frames (144 tiles). */
        for(int i=0;i<4;i++)sprite_palette(i+2,stone_rgb555[i]);
        count=0;
        for(int i=0;i<8;i++){
            int lit=(i==1&&(threed_flags&2))||(i==2&&(saturn_flags&32))||
                    (i==3&&(dalaam_flags&2))||(i==4&&(dalaam_flags&32))||
                    (i==5&&(scaraba_flags&64))||(i==6&&(lumine_flags&4))||
                    (i==7&&(lumine_flags&32));
            unsigned src=lit?144u+(unsigned)(i-1)*16u:(unsigned)i*16u;
            vram((128+i*16)*32);putdata((const u32 *)STONE_ART+src*8,16*8);
            sprite_shade(128+i*16,(const u32 *)STONE_TONES+src*4,16);
            CACHE[i]=0;
            u16 *p=sat[count++];
            p[0]=SPR_Y(112+stone_xy[i][1],i==0?2:lit?5:3);p[1]=0xf00|count;
            p[2]=(i==0?0x4000:lit?0x2000:0x6000)|(128+i*16);
            p[3]=112+stone_xy[i][0];
        }
        vram(256*32);putdata((const u32 *)STONE_ART+128*8,16*8);
        sprite_shade(256,(const u32 *)STONE_TONES+128*4,16);
        for(int i=8;i<16;i++)CACHE[i]=0;
        u16 *p=sat[count++];
        p[0]=SPR_Y(232,4);p[1]=0x500;p[3]=248;
    }
    sat[8][2]=256+4*((tick/15)&3);
    flush_actors();
}
static void raster_end(void){
    if(!raster_live)return;
    VCE(6)=0;raster_live=cinematic=hide_ui=0;
    init_video();no_sprites();
    /* Plane B patterns at tile 384 also overlap slots 16 and up. */
    for(int i=16;i<64;i++)CACHE[i]=0;
}
static void raster_layer(const Raster *r,Oscillator *o,int second,int dual){
    /* Stock mode, Sound Stone and the reference capture switch use
       the same clock but hold the original pen until the next key. */
    if(!o->subtick||r->delay){
        unsigned n=r->pens;
        unsigned t=stock||r==stone_layers+second||INFO(56)?0:o->subtick;
        const u16 *keys=(const u16 *)(BATTLE_BASE+r->colors)+o->pal*n;
        VCE(2)=second*16;VCE(3)=0;
        VC=0xc000|(second<<5);VC=0;
        for(unsigned i=0;i<n;i++){
            const u16 *pair=BATTLE_RAMPS+2*(keys[i]+t);
            u16 v=pair[0];
            VCE(4)=v;VCE(5)=v>>8;VD=pair[1];
        }
        if(++o->subtick==r->delay){
            o->subtick=0;
            if(++o->pal>=r->period)o->pal=0;
        }
    }
    if(o->remaining&&!--o->remaining){
        o->track=(o->track^1)&r->paired;
        const Drift *d=r->track+o->track;
        o->remaining=d->duration;o->vx=d->vx;o->vy=d->vy;
    }
    const Drift *d=r->track+o->track;
    o->vx+=d->ax;o->vy+=d->ay;
    o->x+=o->vx;o->y+=o->vy;
    unsigned dx=o->x>>8,dy=o->y>>8;
    /* Restart only the wave on the next tick after its last sample.
       The original keeps scroll and palette clocks running across loops. */
    if(r->wave_duration){
        if(!o->wave_left){o->wave_left=r->wave_duration;o->phase=r->speed;}
        --o->wave_left;
    }
    o->phase+=r->accel;
    unsigned phase=o->phase+(r->style<=2?dy:0);
    unsigned base=r->style>=3?dy:dx;
    int vertical=r->style==3;
    int flip=(r->style==2||r->style==4);
    /* The original skips one layer's distortion publication per tick.
     * Only its distorted axis is held. Scroll and palette keep running. */
    int held=stock&&dual&&(raster_clock&1)!=(unsigned)second;
    int flat=held&&!raster_clock;
    if(held){phase=o->old_phase;base=o->old_base;}
    o->old_phase=phase;o->old_base=base;
    const signed char *wave=(const signed char *)(BATTLE_BASE+r->wave);
    u16 inc=r->frequency;
    if(!second){
        /* The first layer always updates on the first tick. The HuC6280
         * streams its rows through VWR while we prepare Genesis plane B. */
        PCERAM(0x2b)=vertical?dx:base;
        PCERAM(0x2c)=(vertical?base:dy)+1;
        PCERAM(0x2d)=phase;
        PCERAM(0x2e)=inc;PCERAM(0x2f)=inc>>8;
        PCERAM(0x30)=r->style;
        video_request(6);
        return;
    }
    u16 p16=(u16)(phase<<8);
    vram(0xf800);
    /* Keep the sign and the wrap of the source even at -1. Both
       outputs have one coordinate in each byte, but opposite endian.
       Use 8.8 phase stepping to match the US 65816 HDMA loop at C0:ACC2. */
    unsigned sy=(dy+1)<<8;
    u16 step=flat?0:inc;
    if(flat)p16=0;
    if(vertical){
        unsigned pos=((base+1)<<8)|dx;
        for(unsigned y=0;y<224;y++,pos+=256,p16+=step)
            VD=pos+(int)wave[p16>>8]*256;
    }else if(flip){
        for(unsigned y=0;y<112;y++){
            int w=wave[p16>>8];p16+=step;
            VD=sy|((base+w)&255);sy+=256;
            w=wave[p16>>8];p16+=step;
            VD=sy|((base-w)&255);sy+=256;
        }
    }else{
        for(unsigned y=0;y<224;y++,sy+=256,p16+=step)
            VD=sy|((base+wave[p16>>8])&255);
    }
}
static void raster_layers(const Raster *r,int dual){
    raster_layer(r,waves,0,dual);
    if(r[1].size)raster_layer(r+1,waves+1,1,dual);
    while(PCERAM(0x2a)){} /* Both origin tables must precede publication. */
}
static void raster_tick(void){
    const Raster *r=BATTLES[foe].layers;
    raster_layers(r,r[1].size!=0);
    INFO(19)=foe;W(0x100014)=raster_clock;INFO(22)=stock;INFO(23)=viewer;
    ++raster_clock;
}


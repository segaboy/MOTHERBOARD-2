/* The two 256 x 256 planes remain intact in VRAM. The guest issues a new
 * x/y origin for each of their 224 scanlines. Data flow follows the native
 * Phase Distorter BattleBackground::advance and ::sample routines. */
typedef struct {
    u16 x,y,vx,vy,remaining,wave_left;
    u8 track,phase,pal,left,old_phase,old_base;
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
        o->phase=r->speed;o->remaining=1;o->left=1;o->wave_left=r->wave_duration;
        const u32 *art=(const u32 *)(BATTLE_BASE+r->art);
        if(i==0)copy32((volatile u32 *)0x220000,art,r->size>>2);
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
        /* Eight 32x32 icons, followed by four 16x16 animation frames.
           Slot 4 frees the orb from sharing the two icon palettes. */
        vram(128*32);putdata((const u32 *)STONE_ART,144*8);
        sprite_shade(128,(const u32 *)STONE_TONES,144);
        for(int i=0;i<3;i++)sprite_palette(i+2,stone_rgb555[i]);
        count=0;
        for(int i=0;i<8;i++){
            CACHE[i]=0;
            u16 *p=sat[count++];
            p[0]=SPR_Y(112+stone_xy[i][1],i?3:2);p[1]=0xf00|count;
            p[2]=(i?0x6000:0x4000)|(128+i*16);p[3]=112+stone_xy[i][0];
        }
        CACHE[8]=0;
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
    if(o->left&&!--o->left){
        unsigned n=r->pens;
        const u16 *colors=(const u16 *)(BATTLE_BASE+r->colors)+o->pal*(n*2);
        palette(second*16,colors,n);
        cram_write(second*16,colors+n,n);
        if(++o->pal>=r->period)o->pal=0;
        o->left=r->delay;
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
    unsigned inc=r->frequency;
    volatile u16 *dest=(volatile u16 *)0x22f800;
    if(second)vram(0xf800);
    /* Keep the sign and the wrap of the source even at -1. Both
       outputs have one coordinate in each byte, but opposite endian.
       Use row pairs on the VDC for the alternating distortion modes. */
    if(second){
        unsigned sy=(dy+1)<<8;
        unsigned step=flat?0:inc;
        if(flat)phase=0;
        if(vertical){
            unsigned pos=((base+1)<<8)|dx;
            for(unsigned y=0;y<224;y++,pos+=256,phase+=step)
                VD=pos+(int)wave[phase&255]*256;
        }else{
            for(unsigned y=0;y<224;y++,sy+=256,phase+=step)
                VD=sy|((base+wave[phase&255])&255);
        }
    }else if(vertical){
        unsigned pos=base+1;
        for(unsigned y=0;y<224;y++,pos++,phase+=inc)
            *dest++=(dx<<8)|((pos+wave[phase&255])&255);
    }else{
        unsigned pos=dy+1;
        for(unsigned y=0;y<112;y++){
            int w=wave[phase&255];phase+=inc;
            *dest++=((base+w)<<8)|(pos++&255);
            w=wave[phase&255];phase+=inc;
            *dest++=((base+(flip?-w:w))<<8)|(pos++&255);
        }
    }
}
static void raster_tick(void){
    const Raster *r=BATTLES[foe].layers;
    raster_layer(r,waves,0,r[1].size!=0);
    if(r[1].size)raster_layer(r+1,waves+1,1,1);
    INFO(19)=foe;W(0x100014)=raster_clock;INFO(22)=stock;INFO(23)=viewer;
    ++raster_clock;
}


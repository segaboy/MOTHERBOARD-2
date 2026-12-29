/* Two SAT chains share one set of art, tone tiles and palette. Bit 14 on
 * the left half selects RGB555 even when the board is in RGB666 mode. */
typedef struct {
    const char *name;
    u32 offset;
    u16 cols,rows,zoom,source,mixed;
    u16 inks[16];
} Gallery;
#include "gallery_data.h"
enum { GALLERY_SIZE=sizeof gallery/sizeof *gallery };
static COLD void gallery_label(int col,int row,int bank,const char *label){
    cell(col,row);
    while(*label)VD=(bank<<13)|*label++;
}
static COLD void gallery_draw(int index,int paper){
    const Gallery *g=&gallery[index];
    static const u16 colors[]={(2<<6)|(2<<3)|3,(6<<6)|(6<<3)|6,0};
    static const char *const papers[]={"F Slate  ","F Light  ","F Black  "};
    palette(0,&colors[paper],1);
    if(CACHE[0]==index+1){gallery_label(21,26,0,papers[paper]);return;}
    CACHE[0]=index+1;
    const u32 *pic=(const u32 *)(0x7a0000UL+g->offset);
    int blocks=g->cols*g->rows;
    vram(128*32);putdata(pic,128*blocks);
    sprite_shade(128,pic+128*blocks,16*blocks);
    sprite_palette(2,g->inks);
    count=0;
    for(int side=0;side<2;side++){
        for(int j=0;j<g->rows;j++)for(int i=0;i<g->cols;i++){
            u16 *p=sat[count++];
            p[0]=SPR_Y(128+112-g->rows*16+j*32,2)|(side?0:0x4000);
            p[1]=0xf00|count;
            p[2]=0x4000|(128+(j*g->cols+i)*16);
            p[3]=128+64+side*128-g->cols*16+i*32;
        }
    }
    flush_actors();
    clear();
    for(int row=0;row<28;row++)if(row<6||row>=22){
        cell(0,row);
        for(int col=0;col<32;col++)VD=UI|32;
    }
    int length=0;while(g->name[length])length++;
    gallery_label(1,1,0,"<");gallery_label(30,1,0,">");
    text((33-length)/2,1,g->name);
    gallery_label(2,4,1,"SNES  15-BIT");
    gallery_label(18,4,0,"DUAL  18-BIT");
    for(int col=0;col<=16;col+=16){
        int n=col?g->mixed:g->source;
        number(col+(n<10?4:3),23,n);
        text(col+6,23,"colors");
    }
    char meta[28];char *mp=meta,*mend=meta+sizeof(meta)-1;*mp=0;
    mp=str_put(mp,mend,"#");mp=str_num(mp,mend,index+1);
    mp=str_put(mp,mend,"/");mp=str_num(mp,mend,GALLERY_SIZE);
    mp=str_put(mp,mend,"  +");mp=str_num(mp,mend,g->mixed>g->source?g->mixed-g->source:0);
    str_put(mp,mend," new shades");
    int mlen=0;while(meta[mlen])mlen++;
    gallery_label((32-mlen)/2,24,0,meta);
    gallery_label(1,26,1,"< > Browse");
    number(15,26,g->zoom);text(16,26,"x");
    gallery_label(21,26,0,papers[paper]);
    INFO(19)=index;INFO(20)=g->source;INFO(21)=g->mixed;
}
static COLD void sprite_gallery(void){
    mode=MENU;cinematic=0;camx=camy=0;
    VCE(6)=0;sprite_mode(0);exposure(0);
    /* Leave the BAT pointing at zero and use a flat VCE backdrop. */
    for(int i=0;i<32;i+=4)L(0x220000+i)=0;
    VC=0x8f02;VC=0xc000;VC=0;VD=0;VD=0x200;VD=0x8ec;
    VC=0xc020;VC=0;VD=0;VD=0x200;VD=0x8ce;
    int index=0,paper=0;
    CACHE[0]=0;
    gallery_draw(index,paper);
    scene_reveal();
    unsigned last=BTN(3);
    for(;;){
        unsigned keys=read_buttons(),edge=keys&~prev;prev=keys;
        if(edge&(LEFT|RIGHT|UP|DOWN|OK)){
            scene_change();
            if(edge&LEFT)index=index?index-1:GALLERY_SIZE-1;
            else if(edge&RIGHT)index=index+1==GALLERY_SIZE?0:index+1;
            else if(edge&UP)index=(index+GALLERY_SIZE-5)%GALLERY_SIZE;
            else if(edge&DOWN)index=(index+5)%GALLERY_SIZE;
            else paper=paper==2?0:paper+1;
            gallery_draw(index,paper);
            scene_reveal();
            last=BTN(3);
        }
        publish(MENU,x,y);
        wait_frame(last);last=BTN(3);
    }
}

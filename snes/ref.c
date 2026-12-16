/* Build-time reference only. Always read-only on the cartridge. */
#include "snes.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>
#ifdef _WIN32
#include <direct.h>
#define mk(dir) _mkdir(dir)
#else
#include <sys/stat.h>
#define mk(dir) mkdir(dir, 0755)
#endif

static const char *out;
static FILE *create(const char *name) {
  char path[2048];
  int n = snprintf(path, sizeof(path), "%s/%s", out, name);
  if (n<0 || n >= (int)sizeof(path)) exit(2);
  FILE *fp=fopen(path,"wb");
  if (!fp) {perror(path);exit(2);}
  return fp;
}
static void save(FILE *f,const void *src,size_t len){
  if (fwrite(src,1,len,f)!=len) {perror("write");exit(2);}
}
#ifdef REF_TRACE
extern uint16_t traceScroll[8][224];
extern uint8_t traceWindows[224][4],traceColors[224][4],tracePalette[512],traceOam[544];
extern unsigned traceLineCount,traceParams[18];
static FILE *traceFiles[13];
static void beginTrace(void){
  const char *names[]={"bg1x.bin","bg1y.bin","bg2x.bin","bg2y.bin","bg3x.bin","bg3y.bin",
      "bg4x.bin","bg4y.bin","cgram.bin","oam.bin","windows.bin","fixed.bin","color.csv"};
  for(unsigned i=0;i<13;i++)traceFiles[i]=create(names[i]);
  fprintf(traceFiles[12],"frame,mode,forcedBlank,brightness,main,sub,math,fixedR,fixedG,fixedB,clip,prevent,addSubscreen,subtract,half,directColor,mainWindow,subWindow,mosaic,lines\n");
}
static void writeTrace(int t){
  for(unsigned i=0;i<8;i++)save(traceFiles[i],traceScroll[i],448);
  save(traceFiles[8],tracePalette,512);
  save(traceFiles[9],traceOam,544);
  save(traceFiles[10],traceWindows,896);
  save(traceFiles[11],traceColors,896);
  fprintf(traceFiles[12],"%d",t);
  for(unsigned i=0;i<18;i++)fprintf(traceFiles[12],",%u",traceParams[i]);
  fprintf(traceFiles[12],",%u\n",traceLineCount);
}
#endif
static void dump(const char *key, int frame, const void *data, size_t len){
  char name[80];snprintf(name,sizeof(name),"%s-%06d.bin",key,frame);
  FILE *f=create(name);save(f,data,len);if(fclose(f))exit(2);
}
static int next(FILE *fp,int *when,unsigned *state){
  if (!fp) return 0;
  char line[200];
  while(fgets(line,sizeof(line),fp)) {
    char *p=strchr(line,',');if(p)*p=' ';
    if(sscanf(line,"%d %u",when,state)==2)return 1;
  }
  return 0;
}

int main(int argc,char **argv){
  if(argc<4){fprintf(stderr,"ref ROM OUT COUNT [PAD.csv|-] [FIRST] [STRIDE] [DUMP_PERIOD]\n");return 1;}
  int n=atoi(argv[3]), first=argc>5?atoi(argv[5]):0, stride=argc>6?atoi(argv[6]):1, period=argc>7?atoi(argv[7]):0;
  if(n<1 || first<0 || n<=first || stride<1 || period<0)return 1;
  FILE *fp=fopen(argv[1],"rb");if(!fp){perror(argv[1]);return 1;}
  fseek(fp,0,SEEK_END);long len=ftell(fp);rewind(fp);
  if(len!=3145728 && len!=3146240)return 1;
  unsigned char *data=malloc(len);
  if(fread(data,1,len,fp)!=(size_t)len)return 1;
  fclose(fp);
  Snes *sn=snes_init();
  if(!snes_loadRom(sn,data,(int)len))return 1;
  free(data);
  snes_setPixelFormat(sn,pixelFormatXRGB);
  FILE *keys=NULL;
  if(argc>4 && strcmp(argv[4],"-")) {
    keys=fopen(argv[4],"r");if(!keys){perror(argv[4]);return 1;}
  }
  out=argv[2];if(mk(out)){perror(out);return 1;}
  FILE *video=create("frames.rgb"),*audio=create("audio.pcm"),*log=create("log.csv");
#ifdef REF_TRACE
  beginTrace();
#endif
  setvbuf(video,NULL,_IOFBF,1<<20);
  fprintf(log,"frame,buttons,cycles,pc,mode,forcedBlank,brightness,bg1x,bg1y,bg2x,bg2y,bg3x,bg3y,obj1,obj2,objSize,bg1map,bg1chr,bg2map,bg2chr,bg3map,bg3chr,main,sub,math,fixedR,fixedG,fixedB\n");
  int when=0;unsigned state=0;int pending=next(keys,&when,&state);
  static uint8_t rgb[256*224*3];static int16_t pcm[735*2];
  for(int t=0;t<n;t++){
    while(pending && when<=t){
      sn->input1->currentState=state;
      pending=next(keys,&when,&state);
    }
#ifdef REF_TRACE
    traceLineCount=0;
#endif
    snes_runFrame(sn);
    if(t<first)continue;
#ifdef REF_TRACE
    writeTrace(t);
#endif
    snes_setSamples(sn,pcm,735);save(audio,pcm,sizeof(pcm));
    Ppu *p=sn->ppu;BgLayer *b=p->bgLayer;
    unsigned main=0,sub=0,math=0;
    for(int j=0;j<5;j++){
      main|=(unsigned)p->layer[j].mainScreenEnabled<<j;
      sub|=(unsigned)p->layer[j].subScreenEnabled<<j;
      math|=(unsigned)p->mathEnabled[j]<<j;
    }
    fprintf(log,"%d,%u,%llu,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u\n",
      t,sn->input1->currentState,(unsigned long long)sn->cycles,((unsigned)sn->cpu->k<<16)|sn->cpu->pc,
      p->mode,p->forcedBlank,p->brightness,b[0].hScroll,b[0].vScroll,b[1].hScroll,b[1].vScroll,b[2].hScroll,b[2].vScroll,
      p->objTileAdr1,p->objTileAdr2,p->objSize,b[0].tilemapAdr,b[0].tileAdr,b[1].tilemapAdr,b[1].tileAdr,
      b[2].tilemapAdr,b[2].tileAdr,main,sub,math,p->fixedColorR,p->fixedColorG,p->fixedColorB);
    if((t-first)%stride==0){
      const uint8_t *ptr=p->pixelBuffer+(p->evenFrame?0:239*2048)+4;
      for(int i=0;i<224*256;i++,ptr+=8){
        rgb[3*i]=ptr[2];rgb[3*i+1]=ptr[1];rgb[3*i+2]=ptr[0];
      }
      save(video,rgb,sizeof(rgb));
    }
    if(period && (t-first)%period==0){
      dump("ram",t,sn->ram,sizeof(sn->ram));
      dump("vram",t,p->vram,sizeof(p->vram));
      dump("cgram",t,p->cgram,sizeof(p->cgram));
      uint8_t oam[544];memcpy(oam,p->oam,512);memcpy(oam+512,p->highOam,32);
      dump("oam",t,oam,sizeof(oam));
      dump("aram",t,sn->apu->ram,sizeof(sn->apu->ram));
    }
    if(t%120==119){fflush(video);fflush(log);fflush(audio);}
  }
  if(keys)fclose(keys);
#ifdef REF_TRACE
  for(unsigned i=0;i<13;i++)if(fclose(traceFiles[i]))return 2;
#endif
  if(fclose(log)||fclose(video)||fclose(audio))return 2;
  snes_free(sn);
  return 0;
}

/* Capture PPU state just before LakeSnes renders each visible line.
   Compile this file instead of ppu.c for the diagnostic executable. */
#define ppu_runLine renderLine
#include "LakeSnes/snes/ppu.c"
#undef ppu_runLine

uint16_t traceScroll[8][224];
uint8_t traceWindows[224][4];
uint8_t traceColors[224][4];
uint8_t tracePalette[512],traceOam[544];
unsigned traceLineCount,traceParams[18];

void ppu_runLine(Ppu *p, int line){
  if(line>=1 && line<=224){
    if(line==1) {
      memcpy(tracePalette,p->cgram,512);
      memcpy(traceOam,p->oam,512);
      memcpy(traceOam+512,p->highOam,32);
      unsigned main=0,sub=0,math=0,mainWin=0,subWin=0;
      for(unsigned j=0;j<5;j++){
        main|=(unsigned)p->layer[j].mainScreenEnabled<<j;
        sub|=(unsigned)p->layer[j].subScreenEnabled<<j;
        mainWin|=(unsigned)p->layer[j].mainScreenWindowed<<j;
        subWin|=(unsigned)p->layer[j].subScreenWindowed<<j;
      }
      for(unsigned j=0;j<6;j++)math|=(unsigned)p->mathEnabled[j]<<j;
      unsigned params[]={p->mode,p->forcedBlank,p->brightness,main,sub,math,p->fixedColorR,
                         p->fixedColorG,p->fixedColorB,p->clipMode,p->preventMathMode,
                         p->addSubscreen,p->subtractColor,p->halfColor,p->directColor,
                         mainWin,subWin,p->mosaicSize};
      memcpy(traceParams,params,sizeof(params));
    }
    unsigned y=line-1;
    for(unsigned i=0;i<4;i++){
      traceScroll[2*i][y]=p->bgLayer[i].hScroll;
      traceScroll[2*i+1][y]=p->bgLayer[i].vScroll;
    }
    traceWindows[y][0]=p->window1left;traceWindows[y][1]=p->window1right;
    traceWindows[y][2]=p->window2left;traceWindows[y][3]=p->window2right;
    traceColors[y][0]=p->fixedColorR;traceColors[y][1]=p->fixedColorG;
    traceColors[y][2]=p->fixedColorB;traceColors[y][3]=p->brightness;
    traceLineCount++;
  }
  renderLine(p,line);
}

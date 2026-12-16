/* Opening cues ride the cartridge's Z80 read-only aperture. Changing the
   descriptor does not affect a running voice until the next publication. */
#pragma once
#include "pcm_data.h"

static u8 pcm_sequence;
static int pcm_tail_frames;
static inline void cue(int id) {
    if ((unsigned)id >= sizeof(pcm_tracks)/sizeof(pcm_tracks[0])) id=0;
    const u8 *s=pcm_tracks[id];
    /* Separate constant destinations. A loop with this m68k GCC can
       fold a postincrement source into its indexed destination. */
    ZRAM(0x1fc0)=s[0]; ZRAM(0x1fc1)=s[1];
    ZRAM(0x1fc2)=s[2]; ZRAM(0x1fc3)=s[3];
    ZRAM(0x1fc4)=s[4]; ZRAM(0x1fc5)=s[5];
    ZRAM(0x1fc6)=s[6]; ZRAM(0x1fc7)=s[7];
    ZRAM(0x1fc9)=(u8)id;
    PCERAM(0x28)=(u8)id;
    ZRAM(0x1fc8)=++pcm_sequence;
    pcm_tail_frames=0;
}
/* Hold back field music for the final rumble. The field publishes at
   30 Hz, so convert 60 Hz reference ticks to field updates. */
static inline void pcm_tail(int ticks) {
    pcm_tail_frames=(ticks+1)/2;
}
static int pcm_publication(int state) {
    if (pcm_tail_frames && state<6) {
        if (state==1) {
            --pcm_tail_frames;
            return 12;
        }
        pcm_tail_frames=0;
    }
    return state;
}

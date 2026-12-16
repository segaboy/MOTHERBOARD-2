/* Shared gameplay scene boundary. Call scene_change() before touching either
 * chip's visible VRAM. The main loop reveals the fully prepared destination
 * once, after the field, actors, battle or next dialogue have been drawn. */
enum { FADE_TICKS=12 };
static int reveal_pending;

static unsigned read_buttons(void){
    unsigned keys=BTN(0);keys|=(unsigned)BTN(1)<<8;
    if(keys&16)keys|=LEFT;
    if(keys&32)keys|=RIGHT;
    return keys;
}

/* Both inputs start at the same gain during gameplay. Scale the layers
 * together so text, actors and scenery reach black on the same tick.
 * Keep the audio sequencers at 30 Hz. Between worker requests only the
 * gains change, so the mixer can present the last acknowledged frame. */
static void scene_ramp(int incoming,int state,int px,int py,unsigned level){
    int old_clock=cinematic;
    cinematic=1;
    unsigned last=BTN(3);
    for(int t=0;t<FADE_TICKS;t++){
        unsigned light=incoming?rise(t,FADE_TICKS):255-rise(t+1,FADE_TICKS);
        exposure((level*light+127)/255);
        if(t&1)BTN(2)=tag;
        else publish(state,px,py);
        wait_frame(last);
        last=BTN(3);
    }
    cinematic=old_clock;
}

static void scene_change(void){
    if(!smooth_fades||reveal_pending)return;
    scene_ramp(0,INFO(4),W(0x100006),W(0x100008),255);
    reveal_pending=1;
}

static void scene_reveal(void){
    scene_ramp(1,mode,x,y,255);
    exposure(255);
    reveal_pending=0;
    /* A held direction resumes on the next update. A held confirm or
     * attack must be released first to avoid acting in the new scene. */
    prev=read_buttons();
}

/* Scripted travel across disconnected regions of the imported atlas.
 * Depart only through the named exit after the room objective is complete.
 * Returning to an earlier room must never roll back the campaign. */
#pragma once
static COLD int campaign_exit(const AtlasDoor *d){
    static const struct {
        u8 before,after,region,facing;
        u16 exit_x,exit_y,arrival_x,arrival_y;
    } routes[]={
        {MILKY_SONG,DESERT_MINE,LAND_DUSTY_DUNES_DESERT,2,624,5280,1280,10008},
        {MILKY_SONG,DESERT_MINE,LAND_DUSTY_DUNES_DESERT,2,632,5280,1280,10008},
        {MOONSIDE_ENTER,MOONSIDE_ENTER,LAND_FOURSIDE,4,6128,5096,3608,4296},
        {FOURSIDE_CLEAR,WINTERS_LAB,LAND_WINTERS,0,5648,5976,320,4896},
        {SEWER_RAT,SEWER_RAT,LAND_FOURSIDE,0,8144,8328,3944,4120},
        {DALAAM_CLEAR,SCARABA_SAIL,LAND_SUMMERS,2,3944,4104,6944,2872},
        {DALAAM_CLEAR,SCARABA_SAIL,LAND_SUMMERS,2,3944,4112,6944,2872},
        {PINK_CLOUD,PINK_CLOUD,LAND_DALAAM,4,688,112,4560,3592},
        {SCARABA_CLEAR,LUMINE_TALK,LAND_TENDA_VILLAGE,0,3624,6184,152,416},
        {UNDERWORLD_TREK,UNDERWORLD_TREK,LAND_LOST_UNDERWORLD,0,6440,4808,2600,2808},
        {UNDERWORLD_TREK,UNDERWORLD_TREK,LAND_LOST_UNDERWORLD,0,6448,4808,2600,2808},
        {LUMINE_CLEAR,MAGICANT_REALM,LAND_ONETT,0,6344,9872,6016,4536},
        {LUMINE_CLEAR,MAGICANT_REALM,LAND_ONETT,0,6352,9872,6016,4536},
        {PAST_PREP,PAST_PREP,LAND_LOST_UNDERWORLD,6,1976,2624,6056,272}
    };
    for(unsigned i=0;i<sizeof(routes)/sizeof(routes[0]);++i){
        if(story!=routes[i].before||d->x!=routes[i].exit_x||d->y!=routes[i].exit_y)continue;
        story=routes[i].after;
        location=routes[i].region;
        dir=routes[i].facing;
        land(routes[i].arrival_x,routes[i].arrival_y);
        return 1;
    }
    return 0;
}

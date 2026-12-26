/* The viewer uses the same setup, live simulation and mixer as combat. */
static const char *motion_label(void){
    if(!stock)return "Enhanced   /  60 Hz";
    return BATTLES[foe].layers[1].size?"Original   /  30 Hz each":"Original   /  stepped";
}
static void viewer_erase(void){
    for(int j=1;j<6;j++){cell(2,j);for(int k=0;k<28;k++)VD=0;}
}
static COLD void viewer_title(void){
    legend=120;
    box(2,1,28,5);
    text(4,2,battle_name(&BATTLES[foe]));
    text(4,4,motion_label());
    if(help){
        box(2,19,28,8);
        text(4,20,"Up  Compare sprite color");
        text(4,21,"Left / Right   Scene");
        text(4,22,"F   Toggle enemies");
        text(4,23,"R   Compare motion");
        text(4,24,"E   Hide controls");
    }
}
static COLD void viewer_tick(unsigned edge){
    if(edge&(LEFT|RIGHT)){
        int next=foe+((edge&LEFT)?-1:1);
        if(next<0)next=BATTLE_COUNT-1;
        if(next>=BATTLE_COUNT)next=0;
        fight(next);viewer_title();
    }else if(edge&UP){
        sprite_mode(!original_inks);
        if(!show_actor){show_actor=1;fight_sprites();}
        viewer_title();
        text(4,4,original_inks?"Sprites   /  15-bit SNES":"Sprites   /  18-bit pair");
    }else if(edge&OK){
        show_actor^=1;
        if(show_actor)fight_sprites();else no_sprites();
    }else if(edge&DUEL){
        stock^=1;
        viewer_title();
    }else if(edge&MENU_KEY){
        help^=1;
        if(help)viewer_title();else{clear();legend=0;}
    }else if(!help&&legend&&!--legend)viewer_erase();
}


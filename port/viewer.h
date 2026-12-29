/* The viewer uses the same setup, live simulation and mixer as combat. */
static COLD const char *motion_label(void){
    if(!stock)return "Enhanced   /  60 Hz";
    return BATTLES[foe].layers[1].size?"Original   /  30 Hz each":"Original   /  stepped";
}
static COLD void viewer_erase(void){
    for(int j=1;j<6;j++){cell(2,j);for(int k=0;k<28;k++)VD=0;}
}
static COLD void viewer_drop_line(int row,const Battle *b){
    char ln[26];char *ip=str_put(ln,ln+25,"Drop: ");
    ip=str_put(ip,ln+19,battle_item(b));
    ip=str_put(ip,ln+25," ");
    str_put(ip,ln+25,shop_drop_odds[b->drop_rate&7]);
    text(4,row,ln);
}
static COLD void viewer_title(void){
    legend=120;
    const Battle *b=&BATTLES[foe];
    box(2,1,28,5);
    text(4,2,battle_name(b));
    if(SHOP_FOE_SPY[foe])text(28,2,"*");
    char st[28];char *p=st,*end=st+sizeof(st)-1;*p=0;
    p=str_put(p,end,"#");p=str_num(p,end,foe+1);p=str_put(p,end,"/");p=str_num(p,end,BATTLE_COUNT);
    p=str_put(p,end," HP ");p=str_num(p,end,b->hp);
    p=str_put(p,end," O");p=str_num(p,end,b->offense);
    p=str_put(p,end," D");str_num(p,end,b->defense);
    text(4,3,st);
    text(4,4,motion_label());
    if(help){
        box(2,19,28,8);
        char ds[26];char *dp=ds,*dend=ds+sizeof(ds)-1;*dp=0;
        dp=str_put(dp,dend,"EXP ");dp=str_num(dp,dend,b->exp);
        dp=str_put(dp,dend," $");dp=str_num(dp,dend,b->money);
        dp=str_put(dp,dend," LV ");dp=str_num(dp,dend,b->level);
        dp=str_put(dp,dend," S");str_num(dp,dend,b->speed);
        text(4,20,ds);
        int dummy=0;
        const char *sh=SHOP_FOE_SPY[foe]?battle_fmt_spy(foe,b,&dummy):0;
        if(sh&&sh[0]=='S'&&sh[1]=='p'&&sh[2]=='y'&&sh[3]==':'&&sh[4]==' ')sh+=5;
        char ln[26];*ln=0;
        if(sh){str_put(ln,ln+25,sh);text(4,21,ln);}
        else if(b->item)viewer_drop_line(21,b);
        else text(4,21,"No item drop");
        if(sh&&b->item)viewer_drop_line(22,b);
        text(4,23,"L/R Scene Dn +8 Up Color");
        text(4,24,"F Foe  R Motion  Spc Flv");
        text(4,25,"E Hide controls");
    }
}
static COLD void viewer_tick(unsigned edge){
    if(edge&(LEFT|RIGHT|DOWN)){
        int step=(edge&DOWN)?8:((edge&LEFT)?-1:1);
        int next=(foe+step+BATTLE_COUNT)%BATTLE_COUNT;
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
    }else if(edge&BACK){
        ui_flavor=(ui_flavor+1)%5;apply_ui_flavor();
        viewer_title();
        text(4,4,"Flavor    /             ");
        text(17,4,shop_flavor_names[(unsigned)ui_flavor<5?ui_flavor:0]);
    }else if(edge&MENU_KEY){
        help^=1;
        if(help)viewer_title();else{clear();legend=0;}
    }else if(!help&&legend&&!--legend)viewer_erase();
}


/* ROM-backed shops, town hotels, telephones (Dad save & EXP), ATMs,
 * hospital doctors/healers, hint shops, real presents, per-hero equipment,
 * field PSI Lifeup fallback and all five EarthBound window flavors.
 * Persistent state occupies 13 previously unused save bytes at 0x5f0030..38
 * and 0x5f003a..3d (SAVE[29..30]), preserving all 256-byte chapter saves
 * and 2048-byte opening slots. */
#pragma once
#include "shops_data.h"

enum { HOTEL_ASK=290, MEDIC_ASK=291, HINT_ASK=292 };
static u8 eq_weapon[4], eq_armor[4], atm_sel, last_service, text_speed, last_smash, paula_shield, teddy_hp;
static int shop_cur_id, shop_cur_sell, shop_sel;
static u16 service_price, bank_cash, bank_wins, skip_timer;
static char shop_msg[40], item_buf[160], battle_msg_buf[36];

static COLD void shops_reset(void){
    for(int i=0;i<4;i++){eq_weapon[i]=0;eq_armor[i]=0;}
    bank_cash=0;bank_wins=0;last_service=0;last_smash=0;teddy_hp=0;skip_timer=0;
    int sf=B(0x5f0123);
    ui_flavor=sf<5?sf:0;
    u8 spd=B(0x5f0121);
    text_speed=spd<3?spd:1;
}
static COLD void shops_load(void){
    for(int i=0;i<4;i++){
        u8 w=B(0x5f0030+i), a=B(0x5f0034+i);
        eq_weapon[i]=w<SHOP_ITEM_COUNT?w:0;
        eq_armor[i]=a<SHOP_ITEM_COUNT?a:0;
    }
    bank_cash=SAVE[29]<=65000u?SAVE[29]:0;
    bank_wins=SAVE[30];
    teddy_hp=B(0x5f0039);
    last_service=0;last_smash=0;skip_timer=0;
    if(!su_names_active&&B(0x5f00f0)>=32&&B(0x5f00f0)<=127){
        for(int w=0;w<7;w++){
            int k=0,lim=w<4?5:6;
            const volatile u8 *p=(const volatile u8 *)(0x5f00f0+7*w);
            while(k<lim&&p[k]>=32&&p[k]<=127){su_names[w][k]=p[k];k++;}
            if(!k){const char *s=su_defaults[w*7];while(*s)su_names[w][k++]=*s++;}
            su_names[w][k]=0;
        }
        su_names_active=1;
    }
    u8 spd=B(0x5f0121);
    text_speed=spd<3?spd:1;
    if(INFO(49)){
        u8 sf=B(0x5f0123);
        ui_flavor=sf<5?sf:0;
    }else{
        u8 ov=B(0x5f0038);
        ui_flavor=(ov>=1&&ov<=5)?(ov-1):0;
    }
}
static COLD void shops_save(void){
    for(int i=0;i<4;i++){
        if(eq_weapon[i]||B(0x5f0030+i))B(0x5f0030+i)=eq_weapon[i];
        if(eq_armor[i]||B(0x5f0034+i))B(0x5f0034+i)=eq_armor[i];
    }
    if(INFO(49))B(0x5f0123)=ui_flavor;
    else if(ui_flavor||B(0x5f0038))B(0x5f0038)=ui_flavor+1;
    if(teddy_hp||B(0x5f0039))B(0x5f0039)=teddy_hp;
    if(bank_cash||SAVE[29])SAVE[29]=bank_cash;
    if(bank_wins||SAVE[30])SAVE[30]=bank_wins;
}
static inline const ShopItem *shop_item(unsigned id){
    return id<SHOP_ITEM_COUNT?&SHOP_ITEMS[id]:&SHOP_ITEMS[0];
}
static inline const char *shop_item_name(unsigned id){
    return SHOP_STRINGS+shop_item(id)->name_off;
}
static COLD int hero_off(int who){
    if((unsigned)who<4&&eq_weapon[who]){
        const ShopItem *it=shop_item(eq_weapon[who]);
        if(it->kind==ITEM_WEAPON)return it->power;
    }
    return who==0?bat*4:0;
}
static COLD int hero_def(int who){
    if((unsigned)who<4&&eq_armor[who]){
        const ShopItem *it=shop_item(eq_armor[who]);
        if(it->kind==ITEM_ARMOR)return it->power;
    }
    return 0;
}
static COLD int hero_active(int who){
    if(who==0)return 1;
    if(who==1)return paula_in_party();
    if(who==2)return jeff_in_party();
    return poo_in_party();
}
static COLD int *hero_hp_ptr(int w){
    return w==0?&hp:w==1?&paula_hp:w==2?&jeff_hp:&poo_hp;
}
static COLD int *hero_xp_ptr(int w){
    return w==0?&xp:w==1?&paula_xp:w==2?&jeff_xp:&poo_xp;
}
static COLD int hero_level(int w){
    return xp_level((unsigned)*hero_xp_ptr(w));
}
static COLD int hero_maxhp(int who){
    return who==0?maxhp():who==1?paula_maxhp():who==2?jeff_maxhp():poo_maxhp();
}
static COLD void cycle_flavor(int delta){
    ui_flavor=(ui_flavor+delta)%5;
    apply_ui_flavor();
    if(INFO(49))B(0x5f0123)=ui_flavor;
    else B(0x5f0038)=ui_flavor+1;
    autosave=1;
}
static COLD void flavor_toast(void){
    cycle_flavor(1);
    char *p=shop_msg,*end=shop_msg+sizeof(shop_msg)-1;
    p=str_put(p,end,"Flavor: ");
    p=str_put(p,end,shop_flavor_names[(unsigned)ui_flavor<5?ui_flavor:0]);
    str_put(p,end,"!");
}
static COLD int heal_first_hurt(int amt){
    int best=-1,best_def=0;
    for(int w=0;w<4;w++){
        if(!hero_active(w))continue;
        int def=hero_maxhp(w)-*hero_hp_ptr(w);
        if(def>best_def){best_def=def;best=w;}
    }
    if(best<0)return -1;
    int *p=hero_hp_ptr(best),m=hero_maxhp(best);
    *p+=amt;if(*p>m)*p=m;
    return best;
}
static COLD int most_hurt_hero(void){
    int best=0,best_def=-1;
    for(int w=0;w<4;w++){
        if(!hero_active(w))continue;
        int cur=*hero_hp_ptr(w),mv=meter_value_at(w);
        if(cur<mv)cur=mv;
        int def=hero_maxhp(w)-cur;
        if(def>best_def){best_def=def;best=w;}
    }
    return best;
}
static COLD int present_count(void){
    int c=(opened[175]>>7)&1;
    for(int i=176;i<198;i++){
        unsigned v=opened[i];
        while(v){c+=v&1;v>>=1;}
    }
    return c;
}
static COLD char *str_put(char *dst,char *end,const char *s){
    while(*s&&dst<end)*dst++=*s++;
    *dst=0;return dst;
}
static COLD char *str_num(char *dst,char *end,unsigned n){
    char tmp[11];char *p=&tmp[10];*p=0;
    do{*--p='0'+(n%10);n/=10;}while(n);
    return str_put(dst,end,p);
}
static COLD int find_gear_target(const ShopItem *it){
    int best=-1,best_gain=0;
    for(int w=0;w<4;w++){
        if(!hero_active(w)||!(it->equip_mask&(1<<w)))continue;
        int cur=it->kind==ITEM_WEAPON?hero_off(w):hero_def(w);
        int gain=(int)it->power-cur;
        if(gain>best_gain){best_gain=gain;best=w;}
    }
    return best;
}
static COLD int gear_owner(const ShopItem *it){
    for(int w=0;w<4;w++)if(it->equip_mask&(1<<w))return w;
    return -1;
}
static COLD int gear_can_active(const ShopItem *it){
    for(int w=0;w<4;w++)if(hero_active(w)&&(it->equip_mask&(1<<w)))return 1;
    return 0;
}
/* Apply a ROM item ID. Returns 1 if consumed/equipped, 0 if shop should decline. */
static COLD int apply_item(unsigned id,int from_shop,char *msg,int cap){
    const ShopItem *it=shop_item(id);
    char *p=msg,*end=msg+cap-1;
    *p=0;
    if(it->kind==ITEM_WEAPON||it->kind==ITEM_ARMOR){
        int who=find_gear_target(it);
        if(who>=0){
            if(it->kind==ITEM_WEAPON){
                eq_weapon[who]=id;
                if(who==0)bat=1;
            }else eq_armor[who]=id;
            p=str_put(p,end,setup_name(who));
            p=str_put(p,end," equipped it! ");
            p=str_put(p,end,it->kind==ITEM_WEAPON?"Off +":"Def +");
            str_num(p,end,it->power);
            return 1;
        }
        if(from_shop){
            str_put(p,end,gear_can_active(it)?"Already equipped better!":"Can't equip right now!");
            return 0;
        }
        if(goods<99)++goods;
        str_put(p,end,"Packed as spare (+1 snack).");
        return 1;
    }
    if(it->kind==ITEM_BROKEN){
        if(jeff_in_party()){
            const ShopItem *rep=shop_item(it->power);
            if(rep->kind==ITEM_WEAPON&&rep->power>hero_off(2)){
                eq_weapon[2]=it->power;
                p=str_put(p,end,setup_name(2));
                p=str_put(p,end," fixed ");
                p=str_put(p,end,shop_item_name(it->power));
                p=str_put(p,end,"! Off +");
                str_num(p,end,rep->power);
                return 1;
            }
            int add=it->param?it->param:2;
            jeff_rockets+=add;if(jeff_rockets>99)jeff_rockets=99;
            p=str_put(p,end,setup_name(2));
            p=str_put(p,end," built ");
            p=str_put(p,end,shop_item_name(it->power));
            p=str_put(p,end,"! +");
            p=str_num(p,end,add);
            str_put(p,end,"Rk");
            return 1;
        }
        if(from_shop){
            p=str_put(p,end,"Only ");p=str_put(p,end,setup_name(2));
            str_put(p,end," can fix this!");
            return 0;
        }
        if(goods<99)++goods;
        p=str_put(p,end,"Saved for ");p=str_put(p,end,setup_name(2));
        str_put(p,end," (+1 snack).");
        return 1;
    }
    if(it->kind==ITEM_ROCKET){
        int add=it->param?it->param:1;
        if(jeff_in_party()){
            jeff_rockets+=add;if(jeff_rockets>99)jeff_rockets=99;
            p=str_put(p,end,setup_name(2));
            p=str_put(p,end," packed +");
            p=str_num(p,end,add);
            str_put(p,end," rocket!");
            return 1;
        }
        goods+=add;if(goods>99)goods=99;
        p=str_put(p,end,"Packed as snack (+");
        p=str_num(p,end,add);
        str_put(p,end,").");
        return 1;
    }
    if(it->kind==ITEM_CAPSULE){
        unsigned gain=it->power?it->power:50;
        for(int w=0;w<4;w++)if(hero_active(w)){int *q=hero_xp_ptr(w);*q+=gain;if(*q>65000)*q=65000;}
        party_full_heal();
        if(goods<99)++goods;
        p=str_put(p,end,"Power surged! +");
        p=str_num(p,end,gain);
        str_put(p,end," EXP!");
        return 1;
    }
    if(it->kind==ITEM_PP){
        int gain=it->power?it->power:10;
        int add=it->param?it->param:1;
        pp+=gain;if(pp>10)pp=10;
        if(paula_in_party()){paula_pp+=gain;if(paula_pp>paula_maxpp())paula_pp=paula_maxpp();}
        if(poo_in_party()){poo_pp+=gain;if(poo_pp>poo_maxpp())poo_pp=poo_maxpp();}
        goods+=add;if(goods>99)goods=99;
        p=str_put(p,end,"PP restored & snack +");
        p=str_num(p,end,add);
        str_put(p,end,"!");
        return 1;
    }
    int add=it->param?it->param:1;
    if(from_shop&&goods>=99){str_put(p,end,"Your snack bag is full.");return 0;}
    goods+=add;if(goods>99)goods=99;
    if(id==224||id==225){
        skip_timer=id==225?600:300;
        str_put(p,end,"Skip dash! 2x speed!");
    }else if(it->kind==ITEM_CURE||it->kind==ITEM_FOOD){
        heal_first_hurt(it->power);
        if(id==2||id==3){
            u8 bhp=id==3?200:80;
            if(teddy_hp<bhp)teddy_hp=bhp;
            p=str_put(p,end,"Bear guards! ");p=str_num(p,end,teddy_hp);str_put(p,end," HP!");
            return 1;
        }
        p=str_put(p,end,"Refreshed & snack +");
        p=str_num(p,end,add);
        str_put(p,end,"!");
    }else if(id==250){
        unsigned next=(unsigned)cash+2000u;
        cash=next>65000u?65000:next;
        str_put(p,end,"Rare ore! Sold for $2000!");
    }else{
        p=str_put(p,end,"Packed in bag (+");
        p=str_num(p,end,add);
        str_put(p,end," snack).");
    }
    return 1;
}
static COLD void open_present(const CastNPC *n){
    opened[n->npc>>3]|=1<<(n->npc&7);
    char *p=item_buf,*end=item_buf+sizeof(item_buf)-1;
    *p=0;
    if(n->npc==1418){
        autosave=1;
        p=str_put(p,end,setup_name(0));
        p=str_put(p,end," found a Broken machine!");
        if(jeff_in_party()){
            jeff_rockets+=2;if(jeff_rockets>99)jeff_rockets=99;
            p=str_put(p,end,"\n");p=str_put(p,end,setup_name(2));
            str_put(p,end," salvaged +2Rk!");
        }
        say(item_buf);return;
    }
    if(n->npc==1412){
        bat=1;if(!eq_weapon[0])eq_weapon[0]=17;
        autosave=1;
        p=str_put(p,end,setup_name(0));
        str_put(p,end," found the Cracked bat! Offense went up by 4.");
        say(item_buf);return;
    }
    if(n->argument>=256){
        unsigned amt=n->argument-256;
        if(amt){
            cash+=amt;autosave=1;
            p=str_put(p,end,setup_name(0));
            p=str_put(p,end," opened the present!\nFound $");
            p=str_num(p,end,amt);
            str_put(p,end,"!");
            say(item_buf);return;
        }
    }
    if(n->argument>=1&&n->argument<SHOP_ITEM_COUNT){
        char note[48];
        apply_item(n->argument,0,note,sizeof(note));
        autosave=1;
        p=str_put(p,end,setup_name(0));
        p=str_put(p,end," opened the present!\nFound ");
        p=str_put(p,end,shop_item_name(n->argument));
        p=str_put(p,end,"!\n");
        str_put(p,end,note);
        say(item_buf);return;
    }
    if(goods<99)goods++;
    autosave=1;
    p=str_put(p,end,setup_name(0));
    str_put(p,end," opened the present! A snack was inside.");
    say(item_buf);
}
static COLD int shop_stock_count(void){
    const u8 *st=SHOP_STOCKS+(shop_cur_id-1)*7;
    int n=0;
    while(n<7&&st[n])++n;
    return n;
}
static COLD void shop_draw(void){
    clear();
    int count=shop_stock_count();
    int total=count+(shop_cur_sell&&goods>0?1:0);
    if(shop_sel>=total)shop_sel=total?total-1:0;
    const u8 *st=SHOP_STOCKS+(shop_cur_id-1)*7;
    int stat_who=0;
    unsigned hover_id=shop_sel<count?st[shop_sel]:0;
    const ShopItem *hover_it=hover_id?shop_item(hover_id):0;
    int food_who=-1;
    if(hover_it){
        if(hover_it->kind==ITEM_WEAPON||hover_it->kind==ITEM_ARMOR){
            int t=find_gear_target(hover_it);
            if(t>=0)stat_who=t;
            else{int ow=gear_owner(hover_it);if(ow>=0&&hero_active(ow))stat_who=ow;}
        }else if(hover_id!=2&&hover_id!=3&&hover_id!=224&&hover_id!=225&&
                 (hover_it->kind==ITEM_FOOD||hover_it->kind==ITEM_CURE)){
            food_who=heal_first_hurt(0);
            if(food_who>0)stat_who=food_who;
        }
    }
    box(1,1,30,4);
    text(3,2,stat_who?setup_name(stat_who):"Shop");text(10,2,"Cash $");number(16,2,cash);
    text(23,2,"Snk");number(27,2,goods);
    text(3,3,"Off+");number(7,3,hero_off(stat_who));
    if(hover_id==2||hover_id==3){text(12,3,"Ted ");number(16,3,teddy_hp);}
    else if(hover_id==224||hover_id==225){text(12,3,"Skp ");number(16,3,(skip_timer+29)/30);}
    else if(hover_it&&jeff_in_party()&&(hover_it->kind==ITEM_ROCKET||hover_it->kind==ITEM_BROKEN)){text(12,3,"Rk  ");number(16,3,jeff_rockets);}
    else if(hover_it&&hover_it->kind==ITEM_PP){
        int show_pp=pp<10?pp:(paula_in_party()&&paula_pp<paula_maxpp())?paula_pp:(poo_in_party()&&poo_pp<poo_maxpp())?poo_pp:pp;
        text(12,3,"PP  ");number(16,3,show_pp);
    }else if(hover_it&&(hover_it->kind==ITEM_FOOD||hover_it->kind==ITEM_CURE)){
        text(12,3,"HP  ");number(16,3,*hero_hp_ptr(food_who<0?0:food_who));
    }else{text(12,3,"Def+");number(16,3,hero_def(stat_who));}
    text(21,3,"Spc Exit");

    box(1,5,30,17);
    for(int i=0;i<count;i++){
        unsigned id=st[i];
        const ShopItem *it=shop_item(id);
        int row=6+i*2;
        text(2,row,i==shop_sel?">":" ");
        text(4,row,shop_item_name(id));
        text(24,row,"$");number(25,row,it->cost);
    }
    if(shop_cur_sell&&goods>0){
        int row=6+count*2;
        text(2,row,shop_sel==count?">":" ");
        text(4,row,"Sell 1 snack");
        text(24,row,"+$10");
    }

    box(1,22,30,5);
    if(shop_sel<count){
        unsigned id=st[shop_sel];
        const ShopItem *it=shop_item(id);
        char info[32];char *p=info,*end=info+sizeof(info)-1;*p=0;
        if(it->kind==ITEM_WEAPON||it->kind==ITEM_ARMOR){
            int t=find_gear_target(it);
            p=str_put(p,end,it->kind==ITEM_WEAPON?"Off+":"Def+");
            p=str_num(p,end,it->power);
            if(t>=0){
                int cur=it->kind==ITEM_WEAPON?hero_off(t):hero_def(t);
                p=str_put(p,end," -> ");p=str_put(p,end,setup_name(t));
                p=str_put(p,end," (+");p=str_num(p,end,(unsigned)((int)it->power-cur));str_put(p,end,")");
            }else if(gear_can_active(it)){
                int cur=it->kind==ITEM_WEAPON?hero_off(stat_who):hero_def(stat_who);
                if(cur>(int)it->power){
                    p=str_put(p,end," (Have +");p=str_num(p,end,(unsigned)cur);str_put(p,end,")");
                }else str_put(p,end," (Owned)");
            }else{
                int ow=gear_owner(it);
                if(ow>=0){p=str_put(p,end," (For ");p=str_put(p,end,setup_name(ow));str_put(p,end,")");}
                else str_put(p,end," (Gear)");
            }
        }else if(it->kind==ITEM_BROKEN){
            const ShopItem *rep=shop_item(it->power);
            p=str_put(p,end,"Fix->");p=str_put(p,end,shop_item_name(it->power));
            p=str_put(p,end," +");
            if(rep->kind==ITEM_WEAPON)str_num(p,end,rep->power);
            else{p=str_num(p,end,it->param?it->param:2);str_put(p,end,"Rk");}
        }else if(it->kind==ITEM_ROCKET){
            p=str_put(p,end,setup_name(2));p=str_put(p,end," Rocket (+");p=str_num(p,end,it->param);str_put(p,end,")");
        }else if(it->kind==ITEM_PP){
            p=str_put(p,end,"Restores ");p=str_num(p,end,it->power);str_put(p,end," PP + Snack");
        }else if(id==224||id==225){
            p=str_put(p,end,id==225?"Speed 2x! 20s (+1 Snk)":"Speed 2x! 10s (+1 Snk)");
        }else if(it->kind==ITEM_CURE||it->kind==ITEM_FOOD){
            if(id==2||id==3){p=str_put(p,end,"Guard ");p=str_num(p,end,id==3?200:80);}
            else{p=str_put(p,end,"Heals ");p=str_num(p,end,it->power);}
            p=str_put(p,end," HP (+");p=str_num(p,end,it->param?it->param:1);str_put(p,end," Snk)");
        }else{
            p=str_put(p,end,"Supply (+");p=str_num(p,end,it->param?it->param:1);str_put(p,end," Snack)");
        }
        text(3,23,info);
    }else{
        char sinfo[28];char *sp=sinfo,*send=sinfo+sizeof(sinfo)-1;*sp=0;
        sp=str_put(sp,send,"Sell 1/");sp=str_num(sp,send,goods);
        str_put(sp,send," snacks (+$10)");
        text(3,23,sinfo);
    }
    if(shop_msg[0]){
        text(3,25,shop_msg);
    }else if(hover_it&&(unsigned)cash<hover_it->cost){
        char sh[30];char *qp=str_put(sh,sh+29,"Need $");
        qp=str_num(qp,sh+29,hover_it->cost-(unsigned)cash);
        str_put(qp,sh+29,"  R Flv  Spc Exit");
        text(3,25,sh);
    }else{
        text(3,25,"F Buy   R Flv   Spc Leave");
    }
}
static COLD void shop_control(unsigned pressed){
    int count=shop_stock_count();
    int total=count+(shop_cur_sell&&goods>0?1:0);
    if(pressed&(BACK|MENU_KEY)){sub=0;clear();mode=WALK;return;}
    if(pressed&DUEL){flavor_toast();shop_draw();return;}
    if(pressed&(UP|LEFT)){if(total)shop_sel=(shop_sel+total-1)%total;shop_msg[0]=0;}
    else if(pressed&(DOWN|RIGHT)){if(total)shop_sel=(shop_sel+1)%total;shop_msg[0]=0;}
    else if(pressed&OK){
        if(shop_sel==count&&shop_cur_sell&&goods>0){
            goods--;cash+=10;autosave=1;
            str_put(shop_msg,shop_msg+sizeof(shop_msg)-1,"Sold 1 snack for $10!");
        }else if(shop_sel<count){
            unsigned id=SHOP_STOCKS[(shop_cur_id-1)*7+shop_sel];
            const ShopItem *it=shop_item(id);
            if((unsigned)cash<it->cost){
                str_put(shop_msg,shop_msg+sizeof(shop_msg)-1,"Not enough cash!");
            }else if(apply_item(id,1,shop_msg,sizeof(shop_msg))){
                cash-=it->cost;autosave=1;
            }
        }
    }
    shop_draw();
}
static COLD unsigned dad_sync(void){
    unsigned bonus=0;
    if((unsigned)victories>bank_wins){
        bonus=((unsigned)victories-bank_wins)*25u;
        unsigned next=(unsigned)bank_cash+bonus;
        bank_cash=next>65000u?65000u:next;
        bank_wins=victories;
    }
    return bonus;
}
static COLD void atm_draw(void){
    clear();
    box(1,1,30,5);
    char hdr[14];char *hp2=str_put(hdr,hdr+13,setup_name(0));str_put(hp2,hdr+13," ATM");
    text(3,2,hdr);text(15,2,"Cash $");number(21,2,cash);
    text(3,4,"Bank $");number(9,4,bank_cash);text(21,4,"Spc Exit");
    static const char *const opts[4]={
        "Withdraw $100","Withdraw All","Deposit $100","Deposit All"
    };
    box(1,7,30,11);
    for(int i=0;i<4;i++){
        text(3,9+i*2,i==atm_sel?">":" ");
        text(5,9+i*2,opts[i]);
    }
    box(1,19,30,6);
    if(shop_msg[0]){
        text(3,21,shop_msg);
    }else{
        char preview[30];char *pp2=preview,*pend=preview+sizeof(preview)-1;*pp2=0;
        if(atm_sel<=1){
            unsigned a=atm_sel==0&&bank_cash>100u?100u:bank_cash;
            if(!a)str_put(pp2,pend,"Bank account is empty.");
            else{
                pp2=str_put(pp2,pend,atm_sel?"Take all $":"Take $");
                pp2=str_num(pp2,pend,a);str_put(pp2,pend," from bank.");
            }
        }else{
            unsigned a=atm_sel==2&&(unsigned)cash>100u?100u:(unsigned)cash;
            if(!a)str_put(pp2,pend,"No cash on hand.");
            else{
                pp2=str_put(pp2,pend,atm_sel==3?"Save all $":"Save $");
                pp2=str_num(pp2,pend,a);str_put(pp2,pend," into bank.");
            }
        }
        text(3,21,preview);
    }
    text(3,23,"F OK    R Flv   Spc Leave");
}
static COLD void atm_control(unsigned pressed){
    if(pressed&(BACK|MENU_KEY)){sub=0;clear();mode=WALK;return;}
    if(pressed&DUEL){flavor_toast();atm_draw();return;}
    if(pressed&(UP|LEFT)){atm_sel=(atm_sel+3)&3;shop_msg[0]=0;}
    else if(pressed&(DOWN|RIGHT)){atm_sel=(atm_sel+1)&3;shop_msg[0]=0;}
    else if(pressed&OK){
        char *p=shop_msg,*end=shop_msg+sizeof(shop_msg)-1;*p=0;
        if(atm_sel<=1){
            unsigned want=atm_sel==0&&bank_cash>100u?100u:bank_cash;
            unsigned room=cash<65000?65000u-(unsigned)cash:0u;
            unsigned amt=want<room?want:room;
            if(!amt){str_put(p,end,bank_cash?"Wallet is full.":"Bank account is empty.");}
            else{
                bank_cash-=amt;cash+=amt;autosave=1;
                p=str_put(p,end,"Withdrew $");p=str_num(p,end,amt);str_put(p,end,"!");
            }
        }else{
            unsigned want=atm_sel==2&&(unsigned)cash>100u?100u:(unsigned)cash;
            unsigned room=bank_cash<65000u?65000u-bank_cash:0u;
            unsigned amt=want<room?want:room;
            if(!amt){str_put(p,end,cash?"Bank account is full.":"No cash on hand.");}
            else{
                cash-=amt;bank_cash+=amt;autosave=1;
                p=str_put(p,end,"Deposited $");p=str_num(p,end,amt);str_put(p,end,"!");
            }
        }
    }
    atm_draw();
}
static COLD int shop_talk(int npc){
    for(unsigned i=0;i<SHOP_NPC_COUNT;i++){
        if(SHOP_NPCS[i].npc==npc){
            shop_cur_id=SHOP_NPCS[i].shop_id;
            shop_cur_sell=SHOP_NPCS[i].can_sell;
            shop_sel=0;shop_msg[0]=0;
            mode=MENU;sub=10;shop_draw();++serial;
            return 1;
        }
    }
    return 0;
}
static COLD int service_ask_talk(const ServiceNpc *list,unsigned n,int npc,int ev,const char *fb){
    for(unsigned i=0;i<n;i++){
        if(list[i].npc==npc){
            service_price=list[i].price;
            pending=ev;
            const char *line=dialogue(npc);
            say(line?line:fb);
            return 1;
        }
    }
    return 0;
}
static COLD int phone_talk(int npc){
    for(unsigned i=0;i<SHOP_PHONE_COUNT;i++){
        if(SHOP_PHONES[i]==npc){
            unsigned bonus=dad_sync();
            int lv=level();
            char *p=item_buf,*end=item_buf+sizeof(item_buf)-1;*p=0;
            p=str_put(p,end,"Ring! Hi ");
            p=str_put(p,end,setup_name(0));
            p=str_put(p,end,"! Dad saved\nyour progress");
            if(bonus){
                p=str_put(p,end," and sent\n$");
                p=str_num(p,end,bonus);
                p=str_put(p,end,"! ATM $");
                p=str_num(p,end,bank_cash);
                p=str_put(p,end,".\n");
            }else{
                p=str_put(p,end,"!\nATM balance: $");
                p=str_num(p,end,bank_cash);
                p=str_put(p,end,".\n");
            }
            if(lv<20&&(unsigned)xp<xp_table[lv]){
                p=str_put(p,end,"Next LV in ");
                p=str_num(p,end,xp_table[lv]-(unsigned)xp);
                str_put(p,end," EXP.");
            }else{
                str_put(p,end,"You reached max level!");
            }
            last_service=1;
            autosave=1;
            say(item_buf);
            return 1;
        }
    }
    return 0;
}
static COLD int atm_talk(int npc){
    for(unsigned i=0;i<SHOP_ATM_COUNT;i++){
        if(SHOP_ATMS[i]==npc){
            unsigned bonus=dad_sync();
            shop_msg[0]=0;
            if(bonus){
                char *p=shop_msg,*end=shop_msg+sizeof(shop_msg)-1;
                p=str_put(p,end,"Dad sent $");p=str_num(p,end,bonus);str_put(p,end," to ATM!");
                autosave=1;
            }
            atm_sel=0;last_service=2;
            mode=MENU;sub=11;atm_draw();++serial;
            return 1;
        }
    }
    return 0;
}
static COLD int tracy_talk(int npc){
    if(npc!=20)return 0;
    last_service=7;
    if(goods<5){
        goods=5;autosave=1;
        say("Tracy packed your bag with\nfresh snacks! Call if you\nneed Escargo Express!");
    }else{
        char *p=item_buf,*end=item_buf+sizeof(item_buf)-1;*p=0;
        p=str_put(p,end,"Tracy: Stocked up, ");
        p=str_put(p,end,setup_name(0));
        p=str_put(p,end,"!\nGifts ");
        p=str_num(p,end,present_count());
        p=str_put(p,end,"/177  Bank $");
        p=str_num(p,end,bank_cash);
        str_put(p,end,"\nStay safe out there!");
        say(item_buf);
    }
    return 1;
}
static COLD int service_talk(int npc){
    if(night_time())return 0;
    return shop_talk(npc)||
           service_ask_talk(SHOP_HOTELS,SHOP_HOTEL_COUNT,npc,HOTEL_ASK,"Would you like to stay the night?")||
           phone_talk(npc)||atm_talk(npc)||
           service_ask_talk(SHOP_MEDICS,SHOP_MEDIC_COUNT,npc,MEDIC_ASK,"Would you like treatment?")||
           service_ask_talk(SHOP_HINTS,SHOP_HINT_COUNT,npc,HINT_ASK,"Would you like a hint?")||
           tracy_talk(npc);
}
static COLD int service_asks(int event){return event>=HOTEL_ASK&&event<=HINT_ASK;}
static COLD void service_fee_box(int row){
    box(1,row,16,3);
    char fb[15];char *fp=fb,*fend=fb+14;*fp=0;
    if(service_price){fp=str_put(fp,fend,"$");fp=str_num(fp,fend,service_price);}
    else fp=str_put(fp,fend,"Free");
    fp=str_put(fp,fend," ($");fp=str_num(fp,fend,cash);str_put(fp,fend,")");
    text(2,row+1,fb);
}
static COLD int melody_count(void){
    return (story>=GIANT_SONG)+!!(threed_flags&TF_MELODY2)+!!(saturn_flags&SF_MELODY3)+
           !!(dalaam_flags&DF_MELODY4)+!!(dalaam_flags&DF_MELODY5)+
           !!(scaraba_flags&SCF_MELODY6)+!!(lumine_flags&LF_MELODY7)+
           !!(lumine_flags&LF_MELODY8);
}
static COLD void service_event(int event){
    if(event==HOTEL_ASK){
        if(answer){say("Please come again!");return;}
        if((unsigned)cash<service_price){say("You don't have enough money.");return;}
        scene_change();
        cash-=service_price;
        party_full_heal();
        autosave=1;
        char *p=item_buf,*end=item_buf+sizeof(item_buf)-1;*p=0;
        p=str_put(p,end,"Good morning, ");p=str_put(p,end,setup_name(0));
        p=str_put(p,end,"!\nYou look refreshed!");
        if(jeff_in_party()&&jeff_rockets<99){
            ++jeff_rockets;
            p=str_put(p,end,"\n");p=str_put(p,end,setup_name(2));
            str_put(p,end," tinkered +1 Rk!");
        }
        say(item_buf);
        return;
    }
    if(event==MEDIC_ASK){
        if(answer){say("Take care of yourself!");return;}
        if((unsigned)cash<service_price){say("You don't have enough money.");return;}
        scene_change();
        cash-=service_price;
        party_full_heal();
        autosave=1;
        last_service=service_price?3:4;
        char *p=item_buf,*end=item_buf+sizeof(item_buf)-1;*p=0;
        if(service_price){
            p=str_put(p,end,"You're patched up, ");p=str_put(p,end,setup_name(0));
            str_put(p,end,"!\nAll HP & PP restored!");
        }else{
            p=str_put(p,end,"A warm light restores\n");p=str_put(p,end,setup_name(0));
            str_put(p,end,"'s whole party!");
        }
        say(item_buf);
        return;
    }
    if(event==HINT_ASK){
        if(answer){say("Suit yourself, youngster!");return;}
        if((unsigned)cash<service_price){say("Come back with enough cash!");return;}
        cash-=service_price;
        autosave=1;
        last_service=5;
        char *p=item_buf,*end=item_buf+sizeof(item_buf)-1;*p=0;
        if(story){
            const char *gt=story==TWOSON?twoson_goal_text():sharks_goal_text();
            p=str_put(p,end,"Hint: ");
            p=str_put(p,end,gt?gt:goals[story]);
            p=str_put(p,end,"\nStone ");
            p=str_num(p,end,melody_count());
            p=str_put(p,end,"/8  Gifts ");
            p=str_num(p,end,present_count());
            str_put(p,end,"/177");
        }else{
            p=str_put(p,end,"Hint: Visit shops for gear\nor press R to spar!\nGifts ");
            p=str_num(p,end,present_count());
            p=str_put(p,end,"/177  ");
            if(bank_cash){
                p=str_put(p,end,"Bank $");
                str_num(p,end,bank_cash);
            }else str_put(p,end,"Call Dad!");
        }
        say(item_buf);
    }
}
static const char *const shop_drop_odds[8]={
    "1/128","1/64","1/32","1/16","1/8","1/4","1/2","100%"
};
static COLD void mom_fav_heal(void){
    party_full_heal();autosave=1;
    char *p=item_buf,*end=item_buf+sizeof(item_buf)-1;*p=0;
    p=str_put(p,end,"Mom served ");p=str_put(p,end,setup_name(5));
    str_put(p,end,"!\nParty HP & PP restored!");
    say(item_buf);
}
static COLD void king_talk_say(void){
    char *p=item_buf,*end=item_buf+sizeof(item_buf)-1;*p=0;
    p=str_put(p,end,setup_name(4));
    p=str_put(p,end,": Woof! Woof!\n");
    p=str_put(p,end,setup_name(4));
    p=str_put(p,end," wags his tail for ");
    p=str_put(p,end,setup_name(0));
    str_put(p,end,"!");
    say(item_buf);
}
static COLD void fmt_heal_hp(char *p,char *end,int who){
    p=str_put(p,end,"HP ");
    p=str_num(p,end,*hero_hp_ptr(who));
    p=str_put(p,end,"/");
    p=str_num(p,end,hero_maxhp(who));
    str_put(p,end,"!");
}
static COLD void field_heal_action(void){
    char *p=item_buf,*end=item_buf+sizeof(item_buf)-1;*p=0;
    if(goods){
        int who=heal_first_hurt(24);
        if(who<0){say("Everyone is already healthy.");return;}
        goods--;autosave=1;
        p=str_put(p,end,setup_name(who));
        p=str_put(p,end," ate a snack.\n");
        fmt_heal_hp(p,end,who);
        say(item_buf);return;
    }
    if(pp>=4){
        int who=heal_first_hurt(36);
        if(who>=0){
            pp-=4;last_service=6;autosave=1;
            p=str_put(p,end,setup_name(0));
            p=str_put(p,end," cast PSI Lifeup!\n");
            p=str_put(p,end,setup_name(who));
            p=str_put(p,end," ");
            fmt_heal_hp(p,end,who);
            say(item_buf);return;
        }
    }
    if(poo_in_party()&&poo_pp>=5&&heal_first_hurt(0)>=0){
        poo_pp-=5;
        for(int w=0;w<4;w++)if(hero_active(w)){int *q=hero_hp_ptr(w),m=hero_maxhp(w);*q+=36;if(*q>m)*q=m;}
        last_service=6;autosave=1;
        p=str_put(p,end,setup_name(3));
        str_put(p,end," cast PSI Lifeup!\nParty healed +36 HP!");
        say(item_buf);return;
    }
    say("There are no snacks left.");
}
static inline const char *enemy_attack_msg(int id){
    return (unsigned)id<SHOP_FOE_COUNT?SHOP_STRINGS+SHOP_FOE_ATTACK[id]:"The enemy struck back!";
}
static COLD const char *battle_fmt_spy(int id,const Battle *b,int *is_hint){
    if(id==54){
        *is_hint=1;
        char *p=battle_msg_buf,*end=battle_msg_buf+sizeof(battle_msg_buf)-1;*p=0;
        p=str_put(p,end,"Spy: ");p=str_put(p,end,setup_name(1));
        str_put(p,end,"! Pray for help!");
        return battle_msg_buf;
    }
    if((unsigned)id<SHOP_FOE_COUNT&&SHOP_FOE_SPY[id]){
        *is_hint=1;
        return SHOP_STRINGS+SHOP_FOE_SPY[id];
    }
    *is_hint=0;
    char *p=battle_msg_buf,*end=battle_msg_buf+sizeof(battle_msg_buf)-1;*p=0;
    p=str_put(p,end,"Spy: Off ");p=str_num(p,end,b->offense);
    p=str_put(p,end," Def ");p=str_num(p,end,b->defense);
    str_put(p,end,"!");
    return battle_msg_buf;
}
static COLD const char *battle_fmt_psi(int courage){
    char *p=battle_msg_buf,*end=battle_msg_buf+sizeof(battle_msg_buf)-1;*p=0;
    if(courage)p=str_put(p,end,"Courage! ");
    p=str_put(p,end,"PSI ");
    p=str_put(p,end,setup_name(6));
    str_put(p,end,"!");
    return battle_msg_buf;
}
static COLD const char *battle_fmt_act(int who,const char *suf){
    char *p=battle_msg_buf,*end=battle_msg_buf+sizeof(battle_msg_buf)-1;*p=0;
    p=str_put(p,end,setup_name(who));
    str_put(p,end,suf);
    return battle_msg_buf;
}
static COLD const char *battle_fmt_prompt(int who){
    char *p=battle_msg_buf,*end=battle_msg_buf+sizeof(battle_msg_buf)-1;*p=0;
    p=str_put(p,end,"What will ");
    p=str_put(p,end,setup_name(who));
    str_put(p,end," do?");
    return battle_msg_buf;
}
static COLD const char *battle_fmt_lvl(int who,int lv,int mhp){
    char *p=battle_msg_buf,*end=battle_msg_buf+sizeof(battle_msg_buf)-1;*p=0;
    p=str_put(p,end,setup_name(who));
    p=str_put(p,end," LV ");
    p=str_num(p,end,lv);
    p=str_put(p,end,"! MaxHP ");
    str_num(p,end,mhp);
    return battle_msg_buf;
}
static COLD const char *hero_tag(int who,int maxc){
    static char tag[4];
    const char *s=setup_name(who);
    int i=0;
    while(i<maxc&&s[i]){tag[i]=s[i];++i;}
    tag[i]=0;
    return tag;
}
static COLD const char *battle_fmt_pair_fell(int partner){
    char *p=battle_msg_buf,*end=battle_msg_buf+sizeof(battle_msg_buf)-1;*p=0;
    p=str_put(p,end,setup_name(0));
    p=str_put(p,end," and ");
    p=str_put(p,end,setup_name(partner));
    str_put(p,end," fell.");
    return battle_msg_buf;
}
static COLD const char *battle_fmt_extra_lvl(int mask){
    char *p=battle_msg_buf,*end=battle_msg_buf+sizeof(battle_msg_buf)-1;*p=0;
    int first=1;
    p=str_put(p,end,"+");
    for(int w=0;w<4;w++){
        if(!(mask&(1<<w)))continue;
        if(!first)p=str_put(p,end,",");
        p=str_put(p,end,setup_name(w));
        first=0;
    }
    str_put(p,end," LV up!");
    return battle_msg_buf;
}
static COLD void status_draw(void){
    clear();
    box(1,1,30,4);
    text(3,2,"Status");text(11,2,"Cash $");number(17,2,cash);
    if(skip_timer){text(23,2,"Skp");number(27,2,(skip_timer+29)/30);}
    else if(bike_riding)text(23,2,"Bike!");
    else if(teddy_hp){text(23,2,"Ted");number(27,2,teddy_hp);}
    else{text(23,2,"Gft");number(27,2,present_count());}
    text(3,3,"Bank $");number(9,3,bank_cash);
    int lv0=level();
    if(lv0<20&&(unsigned)xp<xp_table[lv0]){
        text(17,3,"Next ");number(22,3,xp_table[lv0]-(unsigned)xp);
    }else{
        text(17,3,"Max LV!");
    }
    box(1,5,30,18);
    int row=6;
    for(int w=0;w<4;w++){
        if(!hero_active(w))continue;
        int lv=hero_level(w);
        int chp=*hero_hp_ptr(w);
        int mhp=hero_maxhp(w);
        int res=w==0?pp:w==1?paula_pp:w==2?jeff_rockets:poo_pp;
        text(3,row,setup_name(w));
        text(9,row,"L");number(10,row,lv);
        text(13,row,"HP");number(16,row,chp);text(19,row,"/");number(20,row,mhp);
        text(24,row,w==2?"Rk":"PP");number(27,row,res);
        const char *wn=eq_weapon[w]?shop_item_name(eq_weapon[w]):(w==0&&bat?"Cracked bat":"Hands");
        const char *an=eq_armor[w]?shop_item_name(eq_armor[w]):"None";
        text(3,row+1,"Off+");number(7,row+1,hero_off(w));
        text(11,row+1,wn);
        text(3,row+2,"Def+");number(7,row+2,hero_def(w));
        text(11,row+2,an);
        row+=4;
    }
    text(3,21,"Pet ");text(7,21,setup_name(4));
    text(14,21,"Snk");number(18,21,goods);
    text(22,21,"Win");number(26,21,victories);
    box(1,23,30,4);
    text(3,24,"L/R ");text(7,24,shop_flavor_names[(unsigned)ui_flavor<5?ui_flavor:0]);
    text(20,24,"Stone ");number(26,24,melody_count());text(27,24,"/8");
    static const char *const spd_names[3]={"Fast","Med ","Slow"};
    text(2,25,"PSI ");text(6,25,setup_name(6));
    text(13,25,"Fav ");text(17,25,setup_name(5));
    text(24,25,"R:");text(26,25,spd_names[text_speed<3?text_speed:1]);
}
static COLD void status_control(unsigned pressed){
    if(pressed&(LEFT|RIGHT)){
        cycle_flavor(pressed&RIGHT?1:4);
        status_draw();return;
    }
    if(pressed&DUEL){
        text_speed=(text_speed+1)%3;
        B(0x5f0121)=text_speed;
        autosave=1;
        status_draw();return;
    }
    if(pressed&MENU_KEY){
        sub=story>=STONE?3:0;
        draw_menu();return;
    }
    if(pressed&(BACK|OK)){
        sub=0;draw_menu();return;
    }
}

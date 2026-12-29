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
static char *bp, *bend;
static COLD void binit(char *dst,int cap){bp=dst;bend=dst+cap-1;*bp=0;}
static COLD void bput(const char *s){while(*s&&bp<bend)*bp++=*s++;*bp=0;}
static COLD void bnum(unsigned n){
    char tmp[11];char *p=&tmp[10];*p=0;
    do{*--p='0'+(n%10);n/=10;}while(n);
    bput(p);
}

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
static COLD int party_wiped(void){
    for(int w=0;w<4;w++)if(hero_active(w)&&*hero_hp_ptr(w))return 0;
    return 1;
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
    binit(shop_msg,sizeof(shop_msg));
    bput("Flavor: ");
    bput(shop_flavor_names[(unsigned)ui_flavor<5?ui_flavor:0]);
    bput("!");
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
    binit(msg,cap);
    if(it->kind==ITEM_WEAPON||it->kind==ITEM_ARMOR){
        int who=find_gear_target(it);
        if(who>=0){
            if(it->kind==ITEM_WEAPON){
                eq_weapon[who]=id;
                if(who==0)bat=1;
            }else eq_armor[who]=id;
            bput(setup_name(who));
            bput(" equipped it! ");
            bput(it->kind==ITEM_WEAPON?"Off +":"Def +");
            bnum(it->power);
            return 1;
        }
        if(from_shop){
            bput(gear_can_active(it)?"Already equipped better!":"Can't equip right now!");
            return 0;
        }
        if(goods<99)++goods;
        bput("Packed as spare (+1 snack).");
        return 1;
    }
    if(it->kind==ITEM_BROKEN){
        if(jeff_in_party()){
            const ShopItem *rep=shop_item(it->power);
            if(rep->kind==ITEM_WEAPON&&rep->power>hero_off(2)){
                eq_weapon[2]=it->power;
                bput(setup_name(2));bput(" fixed ");bput(shop_item_name(it->power));
                bput("! Off +");bnum(rep->power);
                return 1;
            }
            int add=it->param?it->param:2;
            jeff_rockets+=add;if(jeff_rockets>99)jeff_rockets=99;
            bput(setup_name(2));bput(" built ");bput(shop_item_name(it->power));
            bput("! +");bnum(add);bput("Rk");
            return 1;
        }
        if(from_shop){
            bput("Only ");bput(setup_name(2));bput(" can fix this!");
            return 0;
        }
        if(goods<99)++goods;
        bput("Saved for ");bput(setup_name(2));bput(" (+1 snack).");
        return 1;
    }
    if(it->kind==ITEM_ROCKET){
        int add=it->param?it->param:1;
        if(jeff_in_party()){
            jeff_rockets+=add;if(jeff_rockets>99)jeff_rockets=99;
            bput(setup_name(2));bput(" packed +");bnum(add);bput(" rocket!");
            return 1;
        }
        goods+=add;if(goods>99)goods=99;
        bput("Packed as snack (+");bnum(add);bput(").");
        return 1;
    }
    if(it->kind==ITEM_CAPSULE){
        unsigned gain=it->power?it->power:50;
        for(int w=0;w<4;w++)if(hero_active(w)){int *q=hero_xp_ptr(w);*q+=gain;if(*q>65000)*q=65000;}
        party_full_heal();
        if(goods<99)++goods;
        bput("Power surged! +");bnum(gain);bput(" EXP!");
        return 1;
    }
    if(it->kind==ITEM_PP){
        int gain=it->power?it->power:10;
        int add=it->param?it->param:1;
        pp+=gain;if(pp>10)pp=10;
        if(paula_in_party()){paula_pp+=gain;if(paula_pp>paula_maxpp())paula_pp=paula_maxpp();}
        if(poo_in_party()){poo_pp+=gain;if(poo_pp>poo_maxpp())poo_pp=poo_maxpp();}
        goods+=add;if(goods>99)goods=99;
        bput("PP restored & snack +");bnum(add);bput("!");
        return 1;
    }
    int add=it->param?it->param:1;
    if(from_shop&&goods>=99){bput("Your snack bag is full.");return 0;}
    goods+=add;if(goods>99)goods=99;
    if(id==224||id==225){
        skip_timer=id==225?600:300;
        bput("Skip dash! 2x speed!");
    }else if(it->kind==ITEM_CURE||it->kind==ITEM_FOOD){
        heal_first_hurt(it->power);
        if(id==2||id==3){
            u8 bhp=id==3?200:80;
            if(teddy_hp<bhp)teddy_hp=bhp;
            bput("Bear guards! ");bnum(teddy_hp);bput(" HP!");
            return 1;
        }
        bput("Refreshed & snack +");bnum(add);bput("!");
    }else if(id==250){
        unsigned next=(unsigned)cash+2000u;
        cash=next>65000u?65000:next;
        bput("Rare ore! Sold for $2000!");
    }else{
        bput("Packed in bag (+");bnum(add);bput(" snack).");
    }
    return 1;
}
static COLD void open_present(const CastNPC *n){
    opened[n->npc>>3]|=1<<(n->npc&7);
    if(n->npc==1418){
        autosave=1;
        binit(item_buf,sizeof(item_buf));
        bput(setup_name(0));bput(" found a Broken machine!");
        if(jeff_in_party()){
            jeff_rockets+=2;if(jeff_rockets>99)jeff_rockets=99;
            bput("\n");bput(setup_name(2));bput(" salvaged +2Rk!");
        }
        say(item_buf);return;
    }
    if(n->npc==1412){
        bat=1;if(!eq_weapon[0])eq_weapon[0]=17;
        autosave=1;
        binit(item_buf,sizeof(item_buf));
        bput(setup_name(0));bput(" found the Cracked bat! Offense went up by 4.");
        say(item_buf);return;
    }
    if(n->argument>=256){
        unsigned amt=n->argument-256;
        if(amt){
            cash+=amt;autosave=1;
            binit(item_buf,sizeof(item_buf));
            bput(setup_name(0));bput(" opened the present!\nFound $");bnum(amt);bput("!");
            say(item_buf);return;
        }
    }
    if(n->argument>=1&&n->argument<SHOP_ITEM_COUNT){
        char note[48];
        apply_item(n->argument,0,note,sizeof(note));
        autosave=1;
        binit(item_buf,sizeof(item_buf));
        bput(setup_name(0));bput(" opened the present!\nFound ");
        bput(shop_item_name(n->argument));bput("!\n");bput(note);
        say(item_buf);return;
    }
    if(goods<99)goods++;
    autosave=1;
    binit(item_buf,sizeof(item_buf));
    bput(setup_name(0));bput(" opened the present! A snack was inside.");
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
    text(3,2,stat_who?setup_name(stat_who):"Shop");txtnum(10,2,"Cash $",16,cash);
    txtnum(23,2,"Snk",27,goods);
    txtnum(3,3,"Off+",7,hero_off(stat_who));
    if(hover_id==2||hover_id==3)txtnum(12,3,"Ted ",16,teddy_hp);
    else if(hover_id==224||hover_id==225)txtnum(12,3,"Skp ",16,(skip_timer+29)/30);
    else if(hover_it&&jeff_in_party()&&(hover_it->kind==ITEM_ROCKET||hover_it->kind==ITEM_BROKEN))txtnum(12,3,"Rk  ",16,jeff_rockets);
    else if(hover_it&&hover_it->kind==ITEM_PP){
        int show_pp=pp<10?pp:(paula_in_party()&&paula_pp<paula_maxpp())?paula_pp:(poo_in_party()&&poo_pp<poo_maxpp())?poo_pp:pp;
        txtnum(12,3,"PP  ",16,show_pp);
    }else if(hover_it&&(hover_it->kind==ITEM_FOOD||hover_it->kind==ITEM_CURE)){
        txtnum(12,3,"HP  ",16,*hero_hp_ptr(food_who<0?0:food_who));
    }else txtnum(12,3,"Def+",16,hero_def(stat_who));
    text(21,3,"Spc Exit");

    box(1,5,30,17);
    for(int i=0;i<count;i++){
        unsigned id=st[i];
        const ShopItem *it=shop_item(id);
        int row=6+i*2;
        text(2,row,i==shop_sel?">":" ");
        text(4,row,shop_item_name(id));
        txtnum(24,row,"$",25,it->cost);
    }
    if(shop_cur_sell&&goods>0){
        int row=6+count*2;
        text(2,row,shop_sel==count?">":" ");
        text(4,row,"Sell 1 snack");
        text(24,row,"+$10");
    }

    box(1,22,30,5);
    char info[32];binit(info,sizeof(info));
    if(shop_sel<count){
        unsigned id=st[shop_sel];
        const ShopItem *it=shop_item(id);
        if(it->kind==ITEM_WEAPON||it->kind==ITEM_ARMOR){
            int t=find_gear_target(it);
            bput(it->kind==ITEM_WEAPON?"Off+":"Def+");bnum(it->power);
            if(t>=0){
                int cur=it->kind==ITEM_WEAPON?hero_off(t):hero_def(t);
                bput(" -> ");bput(setup_name(t));bput(" (+");bnum((unsigned)((int)it->power-cur));bput(")");
            }else if(gear_can_active(it)){
                int cur=it->kind==ITEM_WEAPON?hero_off(stat_who):hero_def(stat_who);
                if(cur>(int)it->power){bput(" (Have +");bnum((unsigned)cur);bput(")");}
                else bput(" (Owned)");
            }else{
                int ow=gear_owner(it);
                if(ow>=0){bput(" (For ");bput(setup_name(ow));bput(")");}
                else bput(" (Gear)");
            }
        }else if(it->kind==ITEM_BROKEN){
            const ShopItem *rep=shop_item(it->power);
            bput("Fix->");bput(shop_item_name(it->power));bput(" +");
            if(rep->kind==ITEM_WEAPON)bnum(rep->power);
            else{bnum(it->param?it->param:2);bput("Rk");}
        }else if(it->kind==ITEM_ROCKET){
            bput(setup_name(2));bput(" Rocket (+");bnum(it->param);bput(")");
        }else if(it->kind==ITEM_PP){
            bput("Restores ");bnum(it->power);bput(" PP + Snack");
        }else if(id==224||id==225){
            bput(id==225?"Speed 2x! 20s (+1 Snk)":"Speed 2x! 10s (+1 Snk)");
        }else if(it->kind==ITEM_CURE||it->kind==ITEM_FOOD){
            if(id==2||id==3){bput("Guard ");bnum(id==3?200:80);}
            else{bput("Heals ");bnum(it->power);}
            bput(" HP (+");bnum(it->param?it->param:1);bput(" Snk)");
        }else{
            bput("Supply (+");bnum(it->param?it->param:1);bput(" Snack)");
        }
    }else{
        bput("Sell 1/");bnum(goods);bput(" snacks (+$10)");
    }
    text(3,23,info);
    if(shop_msg[0]){
        text(3,25,shop_msg);
    }else if(!hover_it){
        binit(info,30);bput("F Sell -> $");bnum((unsigned)cash+10u);bput("  Spc Exit");
        text(3,25,info);
    }else if((unsigned)cash<hover_it->cost){
        binit(info,30);bput("Need $");bnum(hover_it->cost-(unsigned)cash);bput("  R Flv  Spc Exit");
        text(3,25,info);
    }else{
        binit(info,30);bput("F Buy -> $");bnum((unsigned)cash-hover_it->cost);bput("  R Flv");
        text(3,25,info);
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
            binit(shop_msg,sizeof(shop_msg));bput("Sold 1 snack for $10!");
        }else if(shop_sel<count){
            unsigned id=SHOP_STOCKS[(shop_cur_id-1)*7+shop_sel];
            const ShopItem *it=shop_item(id);
            if((unsigned)cash<it->cost){
                binit(shop_msg,sizeof(shop_msg));bput("Not enough cash!");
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
    char hdr[14];binit(hdr,sizeof(hdr));bput(setup_name(0));bput(" ATM");
    text(3,2,hdr);txtnum(15,2,"Cash $",21,cash);
    txtnum(3,3,"Total $",10,(unsigned)cash+bank_cash);
    txtnum(3,4,"Bank $",9,bank_cash);text(21,4,"Spc Exit");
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
        char preview[30];binit(preview,sizeof(preview));
        unsigned amt=0,nc=(unsigned)cash,nb=bank_cash;
        if(atm_sel<=1){
            unsigned want=atm_sel==0&&bank_cash>100u?100u:bank_cash;
            unsigned room=cash<65000?65000u-(unsigned)cash:0u;
            amt=want<room?want:room;
            if(!amt)bput(bank_cash?"Wallet is full.":"Bank account is empty.");
            else{nc+=amt;nb-=amt;bput(atm_sel?"Take all $":"Take $");bnum(amt);bput(" from bank.");}
        }else{
            unsigned want=atm_sel==2&&(unsigned)cash>100u?100u:(unsigned)cash;
            unsigned room=bank_cash<65000u?65000u-bank_cash:0u;
            amt=want<room?want:room;
            if(!amt)bput(cash?"Bank account is full.":"No cash on hand.");
            else{nc-=amt;nb+=amt;bput(atm_sel==3?"Save all $":"Save $");bnum(amt);bput(" into bank.");}
        }
        text(3,21,preview);
        if(amt){
            binit(preview,sizeof(preview));
            bput("-> Cash $");bnum(nc);bput(" Bank $");bnum(nb);
            text(3,22,preview);
        }
    }
    text(3,23,"F OK    R Flv   Spc Leave");
}
static COLD void atm_control(unsigned pressed){
    if(pressed&(BACK|MENU_KEY)){sub=0;clear();mode=WALK;return;}
    if(pressed&DUEL){flavor_toast();atm_draw();return;}
    if(pressed&(UP|LEFT)){atm_sel=(atm_sel+3)&3;shop_msg[0]=0;}
    else if(pressed&(DOWN|RIGHT)){atm_sel=(atm_sel+1)&3;shop_msg[0]=0;}
    else if(pressed&OK){
        binit(shop_msg,sizeof(shop_msg));
        if(atm_sel<=1){
            unsigned want=atm_sel==0&&bank_cash>100u?100u:bank_cash;
            unsigned room=cash<65000?65000u-(unsigned)cash:0u;
            unsigned amt=want<room?want:room;
            if(!amt)bput(bank_cash?"Wallet is full.":"Bank account is empty.");
            else{bank_cash-=amt;cash+=amt;autosave=1;bput("Withdrew $");bnum(amt);bput("!");}
        }else{
            unsigned want=atm_sel==2&&(unsigned)cash>100u?100u:(unsigned)cash;
            unsigned room=bank_cash<65000u?65000u-bank_cash:0u;
            unsigned amt=want<room?want:room;
            if(!amt)bput(cash?"Bank account is full.":"No cash on hand.");
            else{cash-=amt;bank_cash+=amt;autosave=1;bput("Deposited $");bnum(amt);bput("!");}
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
            binit(item_buf,sizeof(item_buf));
            bput("Ring! Hi ");bput(setup_name(0));bput("! Dad saved\nyour progress");
            if(bonus){bput(" and sent\n$");bnum(bonus);bput("! ATM $");bnum(bank_cash);bput(".\n");}
            else{bput("!\nATM balance: $");bnum(bank_cash);bput(".\n");}
            if(lv<20&&(unsigned)xp<xp_table[lv]){bput("Next LV in ");bnum(xp_table[lv]-(unsigned)xp);bput(" EXP.");}
            else bput("You reached max level!");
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
                binit(shop_msg,sizeof(shop_msg));
                bput("Dad sent $");bnum(bonus);bput(" to ATM!");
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
        binit(item_buf,sizeof(item_buf));
        bput("Tracy: Stocked up, ");bput(setup_name(0));bput("!\nGifts ");
        bnum(present_count());bput("/177  Bank $");bnum(bank_cash);bput("\nStay safe out there!");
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
    char fb[15];binit(fb,sizeof(fb));
    if(service_price){bput("$");bnum(service_price);}
    else bput("Free");
    bput(" ($");bnum(cash);bput(")");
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
        binit(item_buf,sizeof(item_buf));
        bput("Good morning, ");bput(setup_name(0));bput("!\nYou look refreshed!");
        if(jeff_in_party()&&jeff_rockets<99){
            ++jeff_rockets;
            bput("\n");bput(setup_name(2));bput(" tinkered +1 Rk!");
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
        binit(item_buf,sizeof(item_buf));
        if(service_price){bput("You're patched up, ");bput(setup_name(0));bput("!\nAll HP & PP restored!");}
        else{bput("A warm light restores\n");bput(setup_name(0));bput("'s whole party!");}
        say(item_buf);
        return;
    }
    if(event==HINT_ASK){
        if(answer){say("Suit yourself, youngster!");return;}
        if((unsigned)cash<service_price){say("Come back with enough cash!");return;}
        cash-=service_price;
        autosave=1;
        last_service=5;
        binit(item_buf,sizeof(item_buf));
        if(story){
            const char *gt=story==TWOSON?twoson_goal_text():sharks_goal_text();
            bput("Hint: ");bput(gt?gt:goals[story]);bput("\nStone ");
            bnum(melody_count());bput("/8  Gifts ");bnum(present_count());bput("/177");
        }else{
            bput("Hint: Visit shops for gear\nor press R to spar!\nGifts ");
            bnum(present_count());bput("/177  ");
            if(bank_cash){bput("Bank $");bnum(bank_cash);}
            else bput("Call Dad!");
        }
        say(item_buf);
    }
}
static const char *const shop_drop_odds[8]={
    "1/128","1/64","1/32","1/16","1/8","1/4","1/2","100%"
};
static COLD void mom_fav_heal(void){
    party_full_heal();autosave=1;
    binit(item_buf,sizeof(item_buf));
    bput("Mom served ");bput(setup_name(5));bput("!\nParty HP & PP restored!");
    say(item_buf);
}
static COLD void king_talk_say(void){
    binit(item_buf,sizeof(item_buf));
    bput(setup_name(4));bput(": Woof! Woof!\n");bput(setup_name(4));
    bput(" wags his tail for ");bput(setup_name(0));bput("!");
    say(item_buf);
}
static COLD void fmt_heal_hp(int who){
    bput("HP ");bnum(*hero_hp_ptr(who));bput("/");bnum(hero_maxhp(who));bput("!");
}
static COLD void field_heal_action(void){
    binit(item_buf,sizeof(item_buf));
    if(goods){
        int who=heal_first_hurt(24);
        if(who<0){say("Everyone is already healthy.");return;}
        goods--;autosave=1;
        bput(setup_name(who));bput(" ate a snack.\n");fmt_heal_hp(who);
        say(item_buf);return;
    }
    if(pp>=4){
        int who=heal_first_hurt(36);
        if(who>=0){
            pp-=4;last_service=6;autosave=1;
            bput(setup_name(0));bput(" cast PSI Lifeup!\n");
            bput(setup_name(who));bput(" ");fmt_heal_hp(who);
            say(item_buf);return;
        }
    }
    if(poo_in_party()&&poo_pp>=5&&heal_first_hurt(0)>=0){
        poo_pp-=5;
        for(int w=0;w<4;w++)if(hero_active(w)){int *q=hero_hp_ptr(w),m=hero_maxhp(w);*q+=36;if(*q>m)*q=m;}
        last_service=6;autosave=1;
        bput(setup_name(3));bput(" cast PSI Lifeup!\nParty healed +36 HP!");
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
        binit(battle_msg_buf,sizeof(battle_msg_buf));
        bput("Spy: ");bput(setup_name(1));bput("! Pray for help!");
        return battle_msg_buf;
    }
    if((unsigned)id<SHOP_FOE_COUNT&&SHOP_FOE_SPY[id]){
        *is_hint=1;
        return SHOP_STRINGS+SHOP_FOE_SPY[id];
    }
    *is_hint=0;
    binit(battle_msg_buf,sizeof(battle_msg_buf));
    bput("Spy: Off ");bnum(b->offense);bput(" Def ");bnum(b->defense);bput("!");
    return battle_msg_buf;
}
static COLD const char *battle_fmt_psi(int courage){
    binit(battle_msg_buf,sizeof(battle_msg_buf));
    if(courage)bput("Courage! ");
    bput("PSI ");bput(setup_name(6));bput("!");
    return battle_msg_buf;
}
static COLD const char *battle_fmt_act(int who,const char *suf){
    binit(battle_msg_buf,sizeof(battle_msg_buf));
    bput(setup_name(who));bput(suf);
    return battle_msg_buf;
}
static COLD const char *battle_fmt_prompt(int who){
    binit(battle_msg_buf,sizeof(battle_msg_buf));
    bput("What will ");bput(setup_name(who));bput(" do?");
    return battle_msg_buf;
}
static COLD const char *battle_fmt_lvl(int who,int lv,int mhp){
    binit(battle_msg_buf,sizeof(battle_msg_buf));
    bput(setup_name(who));bput(" LV ");bnum(lv);bput("! MaxHP ");bnum(mhp);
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
    binit(battle_msg_buf,sizeof(battle_msg_buf));
    bput(setup_name(0));bput(" and ");bput(setup_name(partner));bput(" fell.");
    return battle_msg_buf;
}
static COLD const char *battle_fmt_extra_lvl(int mask){
    binit(battle_msg_buf,sizeof(battle_msg_buf));
    int first=1;
    bput("+");
    for(int w=0;w<4;w++){
        if(!(mask&(1<<w)))continue;
        if(!first)bput(",");
        bput(setup_name(w));
        first=0;
    }
    bput(" LV up!");
    return battle_msg_buf;
}
static COLD void status_draw(void){
    clear();
    box(1,1,30,4);
    text(3,2,"Status");txtnum(11,2,"Cash $",17,cash);
    if(skip_timer)txtnum(23,2,"Skp",27,(skip_timer+29)/30);
    else if(bike_riding)text(23,2,"Bike!");
    else if(teddy_hp)txtnum(23,2,"Ted",27,teddy_hp);
    else txtnum(23,2,"Gft",27,present_count());
    txtnum(3,3,"Bank $",9,bank_cash);
    int lv0=level();
    if(lv0<20&&(unsigned)xp<xp_table[lv0])txtnum(17,3,"Next ",22,xp_table[lv0]-(unsigned)xp);
    else text(17,3,"Max LV!");
    box(1,5,30,18);
    int row=6;
    for(int w=0;w<4;w++){
        if(!hero_active(w))continue;
        int lv=hero_level(w);
        int chp=*hero_hp_ptr(w);
        int mhp=hero_maxhp(w);
        int res=w==0?pp:w==1?paula_pp:w==2?jeff_rockets:poo_pp;
        text(3,row,setup_name(w));
        txtnum(9,row,"L",10,lv);
        txtnum(13,row,"HP",16,chp);txtnum(19,row,"/",20,mhp);
        txtnum(24,row,w==2?"Rk":"PP",27,res);
        const char *wn=eq_weapon[w]?shop_item_name(eq_weapon[w]):(w==0&&bat?"Cracked bat":"Hands");
        const char *an=eq_armor[w]?shop_item_name(eq_armor[w]):"None";
        txtnum(3,row+1,"Off+",7,hero_off(w));text(11,row+1,wn);
        txtnum(3,row+2,"Def+",7,hero_def(w));text(11,row+2,an);
        row+=4;
    }
    text(3,21,"Pet ");text(7,21,setup_name(4));
    txtnum(14,21,"Snk",18,goods);
    txtnum(22,21,"Win",26,victories);
    box(1,23,30,4);
    text(3,24,"L/R ");text(7,24,shop_flavor_names[(unsigned)ui_flavor<5?ui_flavor:0]);
    txtnum(20,24,"Stone ",26,melody_count());text(27,24,"/8");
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

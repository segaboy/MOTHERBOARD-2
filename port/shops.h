/* ROM-backed shops, town hotels, real presents, per-hero equipment and
 * authentic EarthBound window flavors (Plain, Mint, Strawberry, Banana, Peanut).
 * Persistent state occupies 9 previously unused save bytes at 0x5f0030..38,
 * preserving all existing 256-byte chapter saves and 2048-byte opening slots. */
#pragma once
#include "shops_data.h"

enum { HOTEL_ASK=290 };
static u8 eq_weapon[4], eq_armor[4];
static int shop_cur_id, shop_cur_sell, shop_sel;
static u16 hotel_price;
static char shop_msg[40], item_buf[160];

static COLD void shops_reset(void){
    for(int i=0;i<4;i++){eq_weapon[i]=0;eq_armor[i]=0;}
    int sf=B(0x5f0123);
    ui_flavor=sf<5?sf:0;
}
static COLD void shops_load(void){
    for(int i=0;i<4;i++){
        u8 w=B(0x5f0030+i), a=B(0x5f0034+i);
        eq_weapon[i]=w<SHOP_ITEM_COUNT?w:0;
        eq_armor[i]=a<SHOP_ITEM_COUNT?a:0;
    }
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
}
static inline const ShopItem *shop_item(unsigned id){
    return id<SHOP_ITEM_COUNT?&SHOP_ITEMS[id]:&SHOP_ITEMS[0];
}
static inline const char *shop_item_name(unsigned id){
    return SHOP_STRINGS+shop_item(id)->name_off;
}
static int hero_off(int who){
    if((unsigned)who<4&&eq_weapon[who]){
        const ShopItem *it=shop_item(eq_weapon[who]);
        if(it->kind==ITEM_WEAPON)return it->power;
    }
    return who==0?bat*4:0;
}
static int hero_def(int who){
    if((unsigned)who<4&&eq_armor[who]){
        const ShopItem *it=shop_item(eq_armor[who]);
        if(it->kind==ITEM_ARMOR)return it->power;
    }
    return 0;
}
static int hero_active(int who){
    if(who==0)return 1;
    if(who==1)return paula_in_party();
    if(who==2)return jeff_in_party();
    return poo_in_party();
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
            str_put(p,end,"Already equipped better!");
            return 0;
        }
        if(goods<99)++goods;
        str_put(p,end,"Packed as spare (+1 snack).");
        return 1;
    }
    if(it->kind==ITEM_ROCKET){
        if(jeff_in_party()){
            int add=it->param?it->param:1;
            jeff_rockets+=add;if(jeff_rockets>99)jeff_rockets=99;
            p=str_put(p,end,"Jeff packed +");
            p=str_num(p,end,add);
            str_put(p,end," rocket!");
            return 1;
        }
        if(goods<99)++goods;
        str_put(p,end,"Packed as snack (+1).");
        return 1;
    }
    if(it->kind==ITEM_PP){
        int gain=it->power?it->power:10;
        pp+=gain;if(pp>10)pp=10;
        if(paula_in_party()){paula_pp+=gain;if(paula_pp>paula_maxpp())paula_pp=paula_maxpp();}
        if(poo_in_party()){poo_pp+=gain;if(poo_pp>poo_maxpp())poo_pp=poo_maxpp();}
        if(goods<99)++goods;
        str_put(p,end,"PP restored & snack +1!");
        return 1;
    }
    int add=it->param?it->param:1;
    if(from_shop&&goods>=99){str_put(p,end,"Your snack bag is full.");return 0;}
    goods+=add;if(goods>99)goods=99;
    if(it->kind==ITEM_CURE){
        if(hp<maxhp()){hp+=it->power;if(hp>maxhp())hp=maxhp();}
        str_put(p,end,"Refreshed & snack +1!");
    }else{
        p=str_put(p,end,"Packed in bag (+");
        p=str_num(p,end,add);
        str_put(p,end," snack).");
    }
    return 1;
}
static COLD void open_present(const CastNPC *n){
    opened[n->npc>>3]|=1<<(n->npc&7);
    if(n->npc==1418){autosave=1;say("Ness found a Broken machine!");return;}
    if(n->npc==1412){
        bat=1;if(!eq_weapon[0])eq_weapon[0]=17;
        autosave=1;say("Ness found the Cracked bat! Offense went up by 4.");return;
    }
    char *p=item_buf,*end=item_buf+sizeof(item_buf)-1;
    *p=0;
    if(n->argument>=256){
        unsigned amt=n->argument-256;
        if(amt){
            cash+=amt;autosave=1;
            p=str_put(p,end,"Ness opened the present!\nFound $");
            p=str_num(p,end,amt);
            str_put(p,end,"!");
            say(item_buf);return;
        }
    }
    if(n->argument>=1&&n->argument<SHOP_ITEM_COUNT){
        char note[48];
        apply_item(n->argument,0,note,sizeof(note));
        autosave=1;
        p=str_put(p,end,"Ness opened the present!\nFound ");
        p=str_put(p,end,shop_item_name(n->argument));
        p=str_put(p,end,"!\n");
        str_put(p,end,note);
        say(item_buf);return;
    }
    if(goods<99)goods++;
    autosave=1;say("Ness opened the present! A snack was inside.");
}
static COLD int shop_stock_count(void){
    const u8 *st=SHOP_STOCKS+(shop_cur_id-1)*7;
    int n=0;
    while(n<7&&st[n])++n;
    return n;
}
static COLD void shop_draw(void){
    clear();
    box(1,1,30,4);
    text(3,2,"Shop");text(10,2,"Cash $");number(16,2,cash);
    text(23,2,"Snk");number(27,2,goods);
    text(3,3,"Off+");number(7,3,hero_off(0));
    text(12,3,"Def+");number(16,3,hero_def(0));
    text(21,3,"Spc Exit");

    int count=shop_stock_count();
    int total=count+(shop_cur_sell&&goods>0?1:0);
    if(shop_sel>=total)shop_sel=total?total-1:0;
    const u8 *st=SHOP_STOCKS+(shop_cur_id-1)*7;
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
            p=str_put(p,end,it->kind==ITEM_WEAPON?"Weapon Off +":"Armor  Def +");
            p=str_num(p,end,it->power);
            if(t>=0){p=str_put(p,end," -> ");str_put(p,end,setup_name(t));}
            else str_put(p,end," (Owned)");
        }else if(it->kind==ITEM_ROCKET){
            p=str_put(p,end,"Jeff Rocket (+");p=str_num(p,end,it->param);str_put(p,end,")");
        }else if(it->kind==ITEM_PP){
            p=str_put(p,end,"Restores ");p=str_num(p,end,it->power);str_put(p,end," PP + Snack");
        }else{
            p=str_put(p,end,"Supply (+");p=str_num(p,end,it->param?it->param:1);str_put(p,end," Snack)");
        }
        text(3,23,info);
    }else{
        text(3,23,"Sell a spare snack for $10");
    }
    text(3,25,shop_msg[0]?shop_msg:"F Buy          Space Leave");
}
static COLD void shop_control(unsigned pressed){
    int count=shop_stock_count();
    int total=count+(shop_cur_sell&&goods>0?1:0);
    if(pressed&(BACK|MENU_KEY)){sub=0;clear();mode=WALK;return;}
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
static COLD int shop_talk(int npc){
    if(night_time())return 0;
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
static COLD int hotel_talk(int npc){
    if(night_time())return 0;
    for(unsigned i=0;i<SHOP_HOTEL_COUNT;i++){
        if(SHOP_HOTELS[i].npc==npc){
            hotel_price=SHOP_HOTELS[i].price;
            pending=HOTEL_ASK;
            const char *line=dialogue(npc);
            say(line?line:"Would you like to stay the night?");
            return 1;
        }
    }
    return 0;
}
static COLD int hotel_asks(int event){return event==HOTEL_ASK;}
static COLD void hotel_event(int event){
    if(event!=HOTEL_ASK)return;
    if(answer){say("Please come again!");return;}
    if((unsigned)cash<hotel_price){say("You don't have enough money.");return;}
    scene_change();
    cash-=hotel_price;
    party_full_heal();
    autosave=1;
    say("Good morning! You look refreshed!");
}

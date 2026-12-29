/* The hotel, Apple Kid and guide are independent visits. Keep only
 * completed transactions in the save, so an interrupted yes/no prompt
 * never consumes the same snack, night or investment twice. */
#pragma once
enum {
    TW_TOUR=100, TW_STAY, TW_SLEEP, TW_WAKE, TW_FEED, TW_INVEST,
    TW_PAY, TW_PHONE, TW_ZIP, TW_BANANA, TW_EGG
};
enum { TW_GUIDE=1, TW_DESK=2, TW_SHOP=4 };
static int twoson_seen,twoson_nights,twoson_apple,twoson_phone;
static int twoson_dream,twoson_flee;

static COLD void twoson_load(void){
    /* Byte 231 sits between the rental and the first character name. */
    unsigned data=B(0x5f00e7);
    twoson_seen=data&7;
    twoson_nights=(data>>3)&3;
    twoson_apple=(data>>5)&3;
    twoson_phone=(data>>7)&1;
    if(twoson_nights>2)twoson_nights=2;
    if(twoson_phone||twoson_apple>2)twoson_apple=2;
}
static COLD void twoson_save(void){
    B(0x5f00e7)=twoson_seen|(twoson_nights<<3)|(twoson_apple<<5)|(twoson_phone<<7);
}
static COLD int twoson_asks(int event){
    return event==TW_TOUR||event==TW_STAY||event==TW_FEED||
           event==TW_INVEST||event==TW_PAY||event==TW_BANANA||event==TW_EGG;
}
static COLD void twoson_line(int next,const char *line){
    pending=next;say(line);
}
static int twoson_gift(void){
    return story>=TWOSON&&twoson_apple==2&&!twoson_phone;
}
static void twoson_mouse(int *rx,int *ry){
    /* Move the same actor to the door for the gift, and use that
       position for interaction too. Then zip back to the home spot. */
    if(twoson_gift()||twoson_flee){
        int distance=twoson_flee?twoson_flee--:12;
        *rx+=8*distance;
        *ry-=distance>8?8:distance;
    }
}
static COLD int twoson_depart(void){
    if(!twoson_gift())return 0;
    twoson_line(TW_PHONE,ROAD_GIFT);
    return 1;
}
static COLD int twoson_talk(int n){
    if(story<TWOSON)return 0;
    switch(n){
    case 303:twoson_line(TW_TOUR,ROAD_TOUR);break;
    case 256:twoson_line(TW_STAY,ROAD_HOTEL);break;
    case 212:
        twoson_seen|=TW_SHOP;autosave=1;
        return 0; /* Leave rental and return questions to the shop. */
    case 314:twoson_line(TW_EGG,ROAD_EGG);break;
    case 318:twoson_line(TW_BANANA,ROAD_BANANA);break;
    case 221:
        if(!twoson_apple)twoson_line(TW_FEED,ROAD_APPLE);
        else if(twoson_apple==1)twoson_line(TW_INVEST,ROAD_INVEST_AGAIN);
        else say(twoson_phone?ROAD_APPLE_DONE:ROAD_THANKS);
        break;
    case 222:
        if(!twoson_depart())say(ROAD_MOUSE);
        break;
    default:return 0;
    }
    return 1;
}
static COLD void twoson_rest(void){
    /* While the VDC is dark the VDP can still display Paula's message.
       Reveal the restored desk with its original area palette on wake. */
    scene_change();
    if(twoson_nights<2){
        static const u16 dark[96]={0};
        palette(32,dark,96);
        twoson_dream=1;
        twoson_line(TW_WAKE,twoson_nights?ROAD_DREAM2:ROAD_DREAM1);
    }else{
        cash-=50;hp=maxhp();pp=10;paula_heal();autosave=1;
        say(ROAD_WAKE);
    }
}
static COLD void twoson_event(int event){
    switch(event){
    case TW_TOUR:
        twoson_seen|=TW_GUIDE;autosave=1;
        say(answer?ROAD_TOUR_NO:ROAD_TOUR_YES);break;
    case TW_STAY:
        twoson_seen|=TW_DESK;autosave=1;
        if(answer)say(ROAD_HOTEL_NO);
        else if(cash<50)say(ROAD_HOTEL_SHORT);
        else twoson_line(TW_SLEEP,ROAD_SLEEP);
        break;
    case TW_SLEEP:twoson_rest();break;
    case TW_WAKE:
        scene_change();twoson_dream=0;restore=1;
        ++twoson_nights;
        cash-=50;hp=maxhp();pp=10;paula_heal();autosave=1;say(ROAD_WAKE);
        break;
    case TW_EGG:
    case TW_BANANA:{
        int price=event==TW_EGG?ROAD_EGG_PRICE:ROAD_BANANA_PRICE;
        if(answer)say("Maybe next time!");
        else if(cash<price)say("You don't have enough money.");
        else if(goods>=99)say("Your snack bag is full.");
        else{
            ++goods;cash-=price;autosave=1;
            say(event==TW_EGG?"Ness bought a Fresh Egg.":"Ness bought a Banana.");
        }
        break;
    }
    case TW_FEED:
        if(answer)say(ROAD_APPLE_NO);
        else if(!goods)say(ROAD_APPLE_EMPTY);
        else{
            --goods;twoson_apple=1;autosave=1;
            twoson_line(TW_INVEST,ROAD_INVEST);
        }
        break;
    case TW_INVEST:
        if(answer)say(ROAD_APPLE_NO);
        else twoson_line(TW_PAY,ROAD_PRICE);
        break;
    case TW_PAY:
        if(answer)say(ROAD_APPLE_NO);
        else if(cash<200)say(ROAD_SHORT);
        else{cash-=200;twoson_apple=2;autosave=1;say(ROAD_THANKS);}
        break;
    case TW_PHONE:
        twoson_phone=1;autosave=1;twoson_flee=12;
        twoson_line(TW_ZIP,ROAD_RECEIPT);break;
    case TW_ZIP:say(ROAD_ZIP);break;
    }
}

/* These optional landings use clear floor cells facing the same NPCs
 * that a player can reach on foot. The shortcut awards nothing. */
enum { TW_VISIT_GUIDE,TW_VISIT_HOTEL,TW_VISIT_SHOP,TW_VISIT_MARKET,
       TW_VISIT_APPLE,TW_VISIT_MOUSE,TW_VISIT_CENTER };
static int twoson_stop(void){
    if(twoson_gift())return TW_VISIT_MOUSE;
    if(!(twoson_seen&TW_GUIDE))return TW_VISIT_GUIDE;
    if(!(twoson_seen&TW_DESK)&&!twoson_nights)return TW_VISIT_HOTEL;
    if(!(twoson_seen&TW_SHOP)&&!bike_rented)return TW_VISIT_SHOP;
    if(!twoson_apple&&!goods)return TW_VISIT_MARKET;
    if(!twoson_phone)return TW_VISIT_APPLE;
    if(twoson_nights<2&&cash>=50&&!(group==17&&x>7480&&y>7150&&y<7320))
        return TW_VISIT_HOTEL;
    return TW_VISIT_CENTER;
}
static const char *twoson_goal_text(void){
    switch(twoson_stop()){
    case TW_VISIT_GUIDE:return "Meet the Twoson guide";
    case TW_VISIT_HOTEL:return "Stay at Hotel Twoson";
    case TW_VISIT_SHOP:return "Visit the bicycle shop";
    case TW_VISIT_MARKET:return cash<ROAD_BANANA_PRICE?"Earn $5 in battles":"Buy a banana at the park";
    case TW_VISIT_APPLE:
        if(twoson_apple)return cash<200?"Earn $200 in battles":"Invest with Apple Kid";
        return "Meet Apple Kid";
    case TW_VISIT_MOUSE:return "Talk to the mouse";
    default:return "Explore Twoson";
    }
}
static COLD int twoson_goal(void){
    static const u16 visits[][3]={
        {1248,6456,0},{7576,7256,0},{7072,7648,0},{1456,7040,6},
        {7800,7912,0},{7840,7912,2},{1408,6560,4}
    };
    if(story!=TWOSON)return 0;
    if(twoson_stop()==TW_VISIT_CENTER&&twoson_phone&&mag(x-1408)<24&&mag(y-6560)<24){
        story=PARK_CALL;dir=6;location=LAND_TWOSON;land(7816,8136);return 1;
    }
    const u16 *point=visits[twoson_stop()];
    dir=point[2];location=LAND_TWOSON;land(point[0],point[1]);return 1;
}

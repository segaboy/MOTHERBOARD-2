/* Adapted opening event sequence. NPC numbers are ROM placement IDs.
 * The branch used here accepts the first-night quest. Script effects are
 * explicit 68000 transitions. This is not a general bytecode interpreter. */
static int pending,king,bat,wake,boss;
static int trailx[80],traily[80],traildir[80],head;
static int mobx,moby,mob,spawntime,lastzone;
static const char *const goals[]={
    "", "Find Mom downstairs","Talk to Pokey on the hill","Find Mom by your door",
    "Answer the knocking","Talk to Mom downstairs","Use the telephone",
    "Find Picky on the hill","Check the meteor","Head back down the hill",
    "Take the boys home","Talk to Buzz Buzz","Leave the Minch house",
    "Visit home for a picture","Borrow the Town Map","Go to the hilltop shack",
    "Climb the cave ropes","Cross the upper ledge","Face the guardian",
    "Find the giant footprint","Visit the police station",
    "Speak to Captain Strong","Meet the first officer","Meet the second officer",
    "Meet the third officer","Meet the fourth officer","Face Captain Strong",
    "Wait for the radio call","Take the road south","Continue to Twoson","Explore Twoson",
    "Face Everdred in Twoson","Meet Apple Kid in Twoson",
    "Erase Iron Pencil Statue","Find Paula in Happy-Happy",
    "Face Carpainter at Cult HQ","Unlock Paula's cabin",
    "Bring Paula to Polestar","Visit Everdred or explore",
    "Enter Lilliput Steps cave","Record Lilliput melody",
    "Pay off Chaos Theater debt","Ride the Runaway Five bus",
    "Face Boogey Tent in Threed","Check the tent trash can",
    "Meet Jeff at Sky Runner","Ask Mr. Saturn password",
    "Wait at Grapefruit Falls","Face Master Belch",
    "Enter Milky Well cave","Record Milky Well melody",
    "Explore Saturn Valley",
    "Clear the Dusty Dunes mine","Meet George in Dusty Dunes",
    "Pay Topolla Theater debt","Enter Fourside Dept. Store",
    "Check behind Jackie's Cafe","Enter Monotoli Building",
    "Rescue Paula on 48th floor","Explore Fourside",
    "Enter Rainy Circle cave","Record Rainy Circle melody",
    "Eat Magic Cake in Summers","Complete Mu and meet Poo",
    "Enter the Fourside Sewers","Record Magnet Hill melody",
    "Sail Summers to Scaraba",
    "Speak to Summers Sailor","Explore Scaraba Pyramid",
    "Cross the Deep Darkness","Cure Tenda tribe shyness",
    "Enter Pink Cloud cave","Record Pink Cloud melody",
    "Descend toward Lumine Hall",
    "Enter Lumine Hall cave","Record Lumine Hall melody",
    "Cross the Lost Underworld","Record Fire Spring melody",
    "Enter Magicant (8/8!)",
    "Explore Magicant & Eden","Meet Andonuts at cliff",
    "Board Phase Distorter","Return home to Mom",
    "Giygas defeated! THE END!"};
static void bike_event(int event);
static void bike_park(void);
static int twoson_goal(void);
static int twoson_asks(int event);
static void twoson_event(int event);
static void twoson_load(void);
static void twoson_save(void);
static int twoson_depart(void);
static int paula_goal(void);
static int paula_asks(int event);
static void paula_event(int event);
static void paula_load(void);
static void paula_save(void);
static void paula_reset(void);
static void paula_start(void);
static int paula_visible(int n);
static void paula_events(void);
static void paula_follower(void);
static int paula_in_party(void);
static void paula_result(void);
static int paula_maxhp(void);
static int paula_maxpp(void);
static void paula_heal(void);
static int threed_goal(void);
static int threed_asks(int event);
static void threed_event(int event);
static void threed_load(void);
static void threed_save(void);
static void threed_reset(void);
static void threed_start(void);
static int threed_visible(int n);
static void threed_events(void);
static void threed_result(void);
static void threed_step(void);
static int threed_door(const AtlasDoor *d);
static int saturn_goal(void);
static int saturn_asks(int event);
static void saturn_event(int event);
static void saturn_load(void);
static void saturn_save(void);
static void saturn_reset(void);
static void saturn_start(void);
static int saturn_visible(int n);
static void saturn_events(void);
static void saturn_result(void);
static int saturn_door(const AtlasDoor *d);
static void saturn_follower(void);
static int jeff_in_party(void);
static int jeff_level(void);
static int jeff_maxhp(void);
static int jeff_max_rockets(void);
static void jeff_heal(void);
static void party_full_heal(void);
static int fourside_goal(void);
static int fourside_asks(int event);
static void fourside_event(int event);
static void fourside_load(void);
static void fourside_save(void);
static void fourside_reset(void);
static void fourside_start(void);
static int fourside_visible(int n);
static void fourside_events(void);
static void fourside_result(void);
static int fourside_door(const AtlasDoor *d);
static int dalaam_goal(void);
static int dalaam_asks(int event);
static void dalaam_event(int event);
static void dalaam_load(void);
static void dalaam_save(void);
static void dalaam_reset(void);
static void dalaam_start(void);
static int dalaam_visible(int n);
static void dalaam_events(void);
static void dalaam_result(void);
static int dalaam_door(const AtlasDoor *d);
static void dalaam_follower(void);
static int poo_in_party(void);
static int poo_level(void);
static int poo_maxhp(void);
static int poo_maxpp(void);
static void poo_heal(void);
static int scaraba_goal(void);
static int scaraba_asks(int event);
static void scaraba_event(int event);
static void scaraba_load(void);
static void scaraba_save(void);
static void scaraba_reset(void);
static void scaraba_start(void);
static int scaraba_visible(int n);
static void scaraba_events(void);
static void scaraba_result(void);
static int scaraba_door(const AtlasDoor *d);
static int lumine_goal(void);
static void lumine_event(int event);
static void lumine_load(void);
static void lumine_save(void);
static void lumine_reset(void);
static void lumine_start(void);
static int lumine_visible(int n);
static void lumine_events(void);
static void lumine_result(void);
static int lumine_door(const AtlasDoor *d);
static int finale_goal(void);
static int finale_asks(int event);
static void finale_event(int event);
static void finale_load(void);
static void finale_save(void);
static void finale_reset(void);
static void finale_start(void);
static void finale_result(void);
static int sharks_goal(void);
static int sharks_asks(int event);
static void sharks_event(int event);
static void sharks_load(void);
static void sharks_save(void);
static void sharks_reset(void);
static void sharks_start(void);
static void sharks_result(void);
static int sharks_door(const AtlasDoor *d);
static void sharks_activate(void);
static int campaign_exit(const AtlasDoor *d);
static int sharks_talk(int n);
static const char *sharks_goal_text(void);
static void shops_load(void);
static void shops_save(void);
static void shops_reset(void);
static int service_asks(int event);
static void service_fee_box(int row);
static void service_event(int event);
static void mom_fav_heal(void);
static void king_talk_say(void);
static int hero_off(int who);
static int hero_def(int who);
static void road_goal(void);
static void road_events(void);
static void road_event(int event);
static int road_door(const AtlasDoor *d);
static int road_asks(int event);
static int road_visible(int n);
static void giant_goal(void);
static void giant_events(void);
static void fight(int i);
static void say(const char *line);
static void land(int a,int b);
static void daylight_exit(void);
static void chapter_event(int event);
static int chapter_trigger(void);
static void chapter_line(int n);
static void chapter_cast(void);
static int has_map, take_pan, performance, action_tick, answer, question;
static void trail_reset(void){
    for(int i=0;i<80;i++){trailx[i]=x;traily[i]=y;traildir[i]=dir;}
    head=0;mob=-1;lastzone=-1;spawntime=50;
}
static void trail_step(void){
    head=(head+1)%80;trailx[head]=x;traily[head]=y;traildir[head]=dir;
}
static COLD void goal(void){
    /* Optional test shortcut. Ordinary doors and walking remain available. */
    static const u16 target[][2]={{0,0},{7640,376},{2136,264},{2656,360},{7792,352},
        {7584,360},{7664,328},{2008,128},{2088,168},{2552,524},
        {7056,868},{7096,872},{7368,872},{2640,392},{7984,472},{1592,1616}};
    if(!story)return;
    if(story>=MAGICANT_REALM&&finale_goal())return;
    if(story>=LUMINE_TALK&&lumine_goal())return;
    if(story>=SCARABA_SAIL&&scaraba_goal())return;
    if(story>=WINTERS_LAB&&dalaam_goal())return;
    if(story>=DESERT_MINE&&fourside_goal())return;
    if(story>=JEFF_CRASH&&saturn_goal())return;
    if(story>=LILLIPUT_CAVE&&threed_goal())return;
    if(story>=PARK_CALL&&paula_goal())return;
    if(story==TWOSON&&twoson_goal())return;
    if(story>=GIANT_SONG){road_goal();return;}
    if(story==TOWN_MAP&&sharks_goal())return;
    if(story>=TOWN_MAP){giant_goal();return;}
    int s=story;dir=0;wake=0;
    if(s==STONE){daylight_exit();return;}
    if(s==FAREWELL)dir=2;
    if(s==PICTURE)location=LAND_LIBRARY;
    if(s>=MORNING&&s!=PICTURE)location=LAND_ONETT;
    land(target[s][0],target[s][1]);
}
static int visible(int n){
    if(story>=TOWN_MAP&&(n==209||n==147))return 0;
    if(!night_time())return road_visible(n)&&paula_visible(n)&&threed_visible(n)&&saturn_visible(n)&&fourside_visible(n)&&dalaam_visible(n)&&scaraba_visible(n)&&lumine_visible(n);
    if(n==47&&story>=PICKY)return 0;
    if(n==44||n==45)return !performance&&story>=RETURN_SONS;
    if(n==46)return story==FAREWELL;
    if(n==148)return story==HOME;
    if(n==14)return story>=KNOCK;
    if(n==15||n==16||n==30)return story<KNOCK;
    if(n==25||n==22)return story==KNOCK;
    if(n==17)return story==CHANGE;
    if(n==18)return story>=KNOCK&&!king&&story<=PICKY;
    if(n==124)return story==PICKY;
    if((n>=157&&n<=165)||n==187||n==188||n==201)return story<KNOCK;
    return !NIGHT_OPTIONAL(n);
}
static void party(void){
    if(paula_in_party()||jeff_in_party()||poo_in_party()){
        paula_follower();saturn_follower();dalaam_follower();return;
    }
    if(!story||story>=FAREWELL||performance)return;
    int dist=0;
    for(int who=0;who<3;who++){
        if(who==0&&(!king||story>PICKY))continue;
        if(who==1&&story<CALL)continue;
        if(who==2&&story<BUZZ)continue;
        dist+=17;
        int k=(head+80-dist)%80,d=traildir[k],s=motion>>3;
        if(trailx[k]==x&&traily[k]==y)continue;
        unsigned pic=who==0?NIGHT_KING(d,s):who==1?NIGHT_POKEY(d,s):NIGHT_PICKY(d,s);
        actor(pic,128+trailx[k]-x,112+traily[k]-y);
    }
}
static COLD void story_line(int n){
    if(story>=RETURN_SONS){chapter_line(n);return;}
    const char *line=night_dialogue(n);
    if((n==15&&story> MOM)||(n==161&&story>=HOME)){
        const char *repeat=night_repeat(n);
        if(repeat)line=repeat;
    }
    if(n==15&&story==MOM)pending=HILL;
    if(n==161&&story<=HILL)pending=HOME;
    if(n==148&&story==HOME)pending=KNOCK;
    if(n==22&&story==KNOCK)pending=CHANGE;
    if(n==14&&story==CHANGE)pending=CALL;
    if(n==21&&story==CALL)pending=PICKY;
    if(n==124&&story==PICKY)pending=BUZZ;
    if(n==18&&story>=CHANGE&&story<=PICKY){king=1;autosave=1;line="King joined you.";}
    if(n==198&&story==BUZZ){pending=21;line=night_event(1);}
    say(line?line:"No problem here.");
}
static COLD void next_event(void){
    int a=pending;pending=0;
    if(!a)return;
    if(a==21){pending=22;say(night_event(2));return;}
    if(a==22){pending=23;say(night_event(3));return;}
    if(a==23){pending=VISITOR;say(night_event(4));return;}
    if(a==24){boss=1;hp=maxhp();pp=10;fight(3);return;}
    if(a>=290){service_event(a);return;}
    if(a>=280){sharks_event(a);return;}
    if(a>=270){finale_event(a);return;}
    if(a>=260){lumine_event(a);return;}
    if(a>=250){scaraba_event(a);return;}
    if(a>=240){dalaam_event(a);return;}
    if(a>=210){fourside_event(a);return;}
    if(a>=180){saturn_event(a);return;}
    if(a>=150){threed_event(a);return;}
    if(a>=120){paula_event(a);return;}
    if(a>=100){twoson_event(a);return;}
    if(a>=90){bike_event(a);return;}
    if(a>=60){road_event(a);return;}
    if(a>=30){chapter_event(a);return;}
    story=a;autosave=1;cool=14;
    if(story==HILL||story==KNOCK||story==CALL){
        style=story==KNOCK;dir=4;location=LAND_BEDROOM;land(8120,1104);
        if(story==KNOCK){wake=62;style=1;}
    }
    if(story==PICKY){cash+=30;hp=maxhp();pp=10;}
    if(story==BUZZ&&king){king=0;say(night_event(0));}
    trail_reset();
}
static COLD void events(void){
    if(!story||mode!=WALK||wake||cool||performance)return;
    if(story>=TWOSON){road_events();paula_events();threed_events();saturn_events();fourside_events();dalaam_events();scaraba_events();lumine_events();return;}
    if(story>=GIANT_SONG){road_events();return;}
    if(story>=TOWN_MAP){giant_events();return;}
    if(story>=RETURN_SONS){chapter_trigger();return;}
    if(group!=1)return;
    if(story==BUZZ&&x>2072&&x<2104&&y>80&&y<184){
        pending=21;say(night_event(1));return;
    }
    if(story==VISITOR&&x>2488&&x<2624&&y>520&&y<528){
        pending=24;say(night_event(5));return;
    }
    if(story!=PICKY&&story!=VISITOR)return;
    if(spawntime>0){spawntime--;return;}
    int zone=(y>>6)*128+(x>>6);
    if(mob<0&&zone!=lastzone){
        lastzone=zone;
        unsigned id=B(0x62b000+zone);
        if(id>0&&id<7&&(id==5||(random8()&3)==0)){
            static const u8 weights[6][2]={{2,5},{2,5},{3,6},{0,2},{3,6},{3,7}};
            unsigned k=random8()&7;
            for(int i=0;i<8;i++){
                int dx,dy;point((dir+i)&7,56,&dx,&dy);
                if(atlas_group(x+dx,y+dy)==1&&!(atlas_collision(x+dx,y+dy)&0xc0)){
                    mob=k<weights[id-1][0]?1:k<weights[id-1][1]?0:2;
                    mobx=x+dx;moby=y+dy;break;
                }
            }
        }
    }
    if(mob>=0){
        int dx=(x>mobx)-(x<mobx),dy=(y>moby)-(y<moby);
        if(!(atlas_collision(mobx+dx,moby)&0xc0))mobx+=dx;
        if(!(atlas_collision(mobx,moby+dy)&0xc0))moby+=dy;
        int dist=mag(mobx-x)+mag(moby-y);
        if(dist>220)mob=-1;
        if(dist<13){int id=mob;mob=-1;fight(id);}
    }
}


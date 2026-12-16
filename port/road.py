"""Import the roadside cast and verify the stations used by the 68000 script."""
from struct import pack
from actors import Actors
import cast
import sprites
from world import World


def export(rom, stage):
    world = World(rom, cast.DAY_FLAGS | {517})
    art = bytearray()
    actors = Actors(rom)
    people = {p.npc:p for p in actors.placements(0,0,8192,10240,None)}
    doors = {(x,y):(tx,ty) for x,y,tx,ty in world.doors()}
    for source,target in [((2016,1704),(7208,392)), ((6920,392),(8168,104)),
                          ((7944,104),(7632,208)), ((1216,3200),(1120,5936))]:
        if doors.get(source) != target:
            raise ValueError('Unexpected road entrance at '+str(source))
    lines = ['/* Cell positions and facing pairs from the US actor tables. */',
             'static const CastPose road_poses[] = {']
    used = {}
    for who in (people[73].sprite, people[71].sprite,
                world._word(0x159589+94*7+30), world._word(0x159589+94*32+30)):
        for direction in (0,2,4,6):
            for step in range(2):
                image = actors.walk(who,direction,step)
                box = image.getbbox()
                slot,rows = cast.original(image,box)
                w,h = (box[2]-box[0]+7)//8, (box[3]-box[1]+7)//8
                if max(w,h)>4:raise ValueError('Large roadside actor')
                tiles = cast._tiles(rows,0,0,w,h)
                key = (slot,tiles,w,h)
                if key not in used:
                    used[key] = len(art)
                    art.extend(tiles)
                    art.extend(sprites.packed_tones(tiles,w,h,actors.base_palettes[cast.BANKS[slot]]))
                dx,dy = image.info['offset']
                lines.append('    {%d,%d,%d,%d,%d,%d,0,0},' % (
                    used[key],dx+box[0],dy+box[1],w,h,slot))
    lines.append('};')
    lines.append('static const u16 road_start[5][2] = {')
    for npc in range(73,78):
        lines.append('    {%d,%d},' % (people[npc].x, people[npc].y))
    lines.append('};')
    for name,npc in [('OFFICER',126), ('CHIEF',71), ('DEPUTY',70)]:
        lines.extend([f'#define {name}_X {people[npc].x}',f'#define {name}_Y {people[npc].y}'])
    (stage/'road_data.h').write_text('\n'.join(lines)+'\n',encoding='ascii')
    (stage/'road.bin').write_bytes(art)

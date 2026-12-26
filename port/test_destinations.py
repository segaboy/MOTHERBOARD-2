"""Check every numbered landing via the actual teleport menu in the game."""
from verify import Path, sys, controls, run, home, struct, Image, check_field_palette
from world import LANDINGS

def main():
    root=Path(sys.argv[1]).resolve()
    target=Path(sys.argv[2]).resolve()
    sheet=Image.new('RGB',(320*5,240*5))
    for i,(name,(x,y)) in enumerate(LANDINGS.items()):
        if i==0:x,y=1648,1392
        if i in (3,9):y+=8
        # Start with desired cursor, then go through E, F, F to load the map.
        data=bytearray.fromhex(home(1648,1392,4))
        struct.pack_into('>H',data,20,i)
        key=f'place-{i:02d}'
        mode,gx,gy,save,res=run(root,root/'boothush.exe',target,key,1850,
            controls((480,64),(760,128),(1020,128)),overlay=data.hex(),dashboard=False)
        assert (mode,gx,gy)==(1,x,y), (name,gx,gy,x,y)
        check_field_palette(target/key/'field.png')
        image=Image.open(target/key/'field.png')
        assert len(image.getcolors(4096))>5,name
        sheet.paste(image,(i%5*320,i//5*240))
    sheet.save(target/'places.png')
    print('PASS - menu opened and landed at all 25 destinations.')
if __name__=='__main__':main()

"""5 x 7 character cells and 8 x 8 window tiles for the Genesis overlay."""
from pathlib import Path
from struct import pack
def generate(path):
    # Uppercase, lower case, digits. Column bits run top to bottom.
    shapes = '''
7e1111117e 7f49494936 3e41414122 7f4141221c 7f49494941 7f09090901
3e4149497a 7f0808087f 00417f4100 2040413f01 7f08142241 7f40404040
7f020c027f 7f0408107f 3e4141413e 7f09090906 3e4151215e 7f09192946
2649494932 01017f0101 3f4040403f 1f2040201f 7f2018207f 6314081463
0304780403 6151494543
2054545478 7f44444438 3844444420 384444447f 3854545418 087e090102
0c5252523e 7f04040478 00447d4000 2040443d00 7f10284400 00417f4000
7c04180478 7c08040478 3844444438 7c14141408 081414147c 7c08040408
4854545420 043f444020 3c4040207c 1c2040201c 3c4030403c 4428102844
0c5050503c 4464544c44
3e4549513e 00427f4000 4261514946 2141454b31 1814127f10 2745454539
3c4a494930 0171090503 3649494936 064949291e'''.split()
    letters=dict(zip('ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789',shapes,strict=True))
    letters.update({'!':'00005f0000','?':'0201510906','.':'0060600000',',':'0080600000',
      ':':'0036360000',';':'0086660000','-':'0808080808','+':'08083e0808','/':'6010080403',
      '>':'0041221408','<':'0814224100','(':'001c224100',')':'0041221c00',"'":'0005030000',
      '"':'0003000300','*':'14083e0814','#':'147f147f14','$':'244a7f5224','%':'2313086462',
      '&':'3649552250','=':'1414141414','~':'0804081008','[':'007f414100',']':'0041417f00',
      '_':'4040404040','@':'3e415d551e','^':'0402010204','|':'00007f0000',' ':'0000000000'})
    tiles=[]
    for i in range(128):
        # 1 dark, 2 ivory, 3 ochre, 4 cream, 5 rich blue
        if 1<=i<=9:
            row,col=divmod(i-1,3)
            def pen(x,y):
                dx,dy=(x,9,7-x)[col],(y,9,7-y)[row]
                d=min(dx,dy,dx+dy-3)
                if d<0:return 0
                return [1,4,3,5][d] if d<4 else 1
        elif i==127:
            def pen(x,y): return 4
        elif i==0:
            def pen(x,y): return 0
        else:
            shape=bytes.fromhex(letters.get(chr(i),letters['?']))
            def pen(x,y): return 2 if 1<=x<6 and shape[x-1]&(1<<y) else 1
        tiles.extend(sum(pen(x,y) << (28-4*x) for x in range(8)) for y in range(8))
    p=Path(path)
    p.with_name('font.bin').write_bytes(pack('>1024I',*tiles))
    p.write_text('#pragma once\n#define font ((const uint32_t *)0x7e4000UL)\n',encoding='ascii')


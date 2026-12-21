"""Plan and record controller input against the actual guest, without save injection."""
from collections import deque
import ctypes as C
import json
from pathlib import Path
import re
import struct

import numpy as np

UP, DOWN, LEFT, RIGHT, OK, RUN = 1, 2, 4, 8, 128, 512
DIRECTIONS = {-1024: UP, 1024: DOWN, -1: LEFT, 1: RIGHT}


def tile(x, y):
    return y // 8 * 1024 + x // 8


def xy(index):
    return index % 1024 * 8, index // 1024 * 8


class Atlas:
    """Route through the generated 8px collision cells and normal door links."""

    def __init__(self, game):
        buf = (game / 'field.bin').read_bytes()
        header = (game / 'atlas.h').read_text()
        offset = {k: int(v, 16) for k, v in re.findall(r'#define ATLAS_(\w+)_OFF 0x(\w+)UL', header)}

        def values(k, n, dtype='u1'):
            return np.frombuffer(buf, dtype, n, offset[k])

        self.blocks = values('MAP', 320 * 256, '>u2').reshape(320, 256).astype(int)
        self.sectors = values('SECTORS', 2560).reshape(80, 32)
        self.groups = (self.sectors >> 3).repeat(4, axis=0).repeat(8, axis=1)
        self.group_cells = self.groups.repeat(4, axis=0).repeat(4, axis=1).ravel().tolist()
        self.tilesets = values('GROUPS', 32).astype(int)[self.groups]
        self.selectors = values('COLLISION_OFFSETS', 20 * 1024, '>u2').astype(int)
        self.collisions = values('COLLISIONS', offset['FLIPS'] - offset['COLLISIONS'])
        count = int(re.search(r'#define ATLAS_DOOR_COUNT (\d+)', header)[1])
        links = values('DOORS', 4 * count, '>u2').reshape(-1, 4).tolist()
        self.doors = {tile(x, y): tile(tx, ty) for x, y, tx, ty in links}
        self._phase = None
        self.configure(1)

    def configure(self, story):
        # Match the four terrain changes in field_block and field_collision.
        phase = story >= 13, story >= 28, story >= 34, story >= 44
        if phase == self._phase:
            return
        self._phase = phase
        day, road, pencil, tent = phase
        blocks = self.blocks.copy()
        if day:
            barrier = blocks[19, 85:88]
            barrier[(barrier >= 1) & (barrier <= 3)] += 3
        if tent:
            grass = np.array([25,25,25,26,27,28,26,25,29,28,28,29,25,26,26,27,30,26,25,28,26,25,25,25])
            changed = (self.groups == 3) & (blocks >= 1) & (blocks <= 24)
            blocks[changed] = grass[blocks[changed] - 1]
        positions = self.selectors[1024 * self.tilesets + blocks]
        tiles = self.collisions[positions[:, :, None] + np.arange(16)]
        cells = tiles.reshape(320, 256, 4, 4).transpose(0, 2, 1, 3).reshape(1280, 1024)
        if not road:
            cells[250, 206:221] = 192
        if not pencil:
            cells[174:176, 578:584] = 192
        self.solid = (cells & 192).astype(bool).ravel().tolist()
        self.links = self.doors.copy()
        if day:
            for x in range(2728, 2809, 8):
                self.links.pop(tile(x, 608), None)

    def path(self, start, end, story, near=1, door=False):
        self.configure(story)
        first, target = tile(*start), tile(*end)
        queue = deque([first])
        prev = {first: None}
        best = first
        error = 100000
        while queue:
            p = queue.popleft()
            distance = abs(p % 1024 - target % 1024) + abs(p // 1024 - target // 1024)
            if distance < error:
                best, error = p, distance
                if not error:
                    break
            if p <= 1024 or p >= len(self.solid) - 1024:
                continue
            for step in DIRECTIONS:
                q = p + step
                if self.group_cells[p] != self.group_cells[q]:
                    continue
                # The guest also checks a point seven pixels ahead, except when moving up.
                if q not in self.links and step != -1024 and q + step in self.links and not self.solid[q]:
                    q += step
                if q in self.links:
                    if door and q == target:
                        prev[q] = p
                        best, error = q, 0
                        queue.clear()
                        break
                    landing = self.links[q]
                    if landing not in prev:
                        prev[q] = p
                        prev[landing] = q
                        queue.append(landing)
                    continue
                if q in prev or self.solid[q]:
                    continue
                prev[q] = p
                queue.append(q)
        if error > near:
            raise AssertionError(f'Story {story}, no walk from {start} to {end}, nearest {xy(best)}')
        out = [best]
        while out[-1] != first:
            out.append(prev[out[-1]])
        out.reverse()
        return out


WARP_IDLE, SKIP_AUDIO, SKIP_VIDEO = 1, 2, 4
WORK = b'genesis.work_ram_64k'
SAVE = b'pce.cd_work_ram_64k'


class Walker:
    """Controller-only drive of a newly opened board, observing the game's public status."""
    def __init__(self, game, dll):
        self.game = Path(game)
        self.atlas = Atlas(self.game)
        self.lib = C.CDLL(str(dll))
        self.lib.bh_board_close.restype = None
        self.handle = C.c_void_p()
        error = C.create_string_buffer(1024)
        result = self.lib.bh_board_open(bytes(self.game / 'Phase-Distorter.bhm'), bytes(self.game / 'images.json'),
                                        C.byref(self.handle), error, len(error))
        if result:
            raise RuntimeError(error.value.decode())
        self.call('set_run_flags', WARP_IDLE | SKIP_AUDIO | SKIP_VIDEO)
        for cpu, probe in json.loads((self.game / 'dashboard.json').read_text()).items():
            if 'idle_begin' in probe:
                self.call('set_idle_range', cpu.encode(), C.c_uint64(probe['idle_begin']), C.c_uint64(probe['idle_end']))
        self.us = self.buttons = 0
        self.events = []
        self.milestones = []
        self.story = 0

    def close(self):
        if self.handle:
            self.lib.bh_board_close(self.handle)
            self.handle = None

    def call(self, name, *args):
        rc = getattr(self.lib, 'bh_board_' + name)(self.handle, *args)
        if rc:
            raise RuntimeError(f'bh_board_{name} failed with {rc}')

    def read(self, bank, n):
        buf = C.create_string_buffer(n)
        self.call('read_bank', bank, C.c_uint64(0), buf, C.c_size_t(n))
        return buf.raw

    @property
    def save(self):
        return self.read(SAVE, 256)

    def advance(self, buttons=0, us=33333):
        if self.buttons != buttons:
            self.call('set_buttons', buttons)
            self.buttons = buttons
            self.events.append((self.us, buttons))
        until = self.us + us
        if until > 3300000000:
            raise AssertionError('Exceeded session time budget')
        while self.us < until:
            self.us = min(self.us + 1000000, until)
            self.call('run_until', C.c_uint64(self.us), C.c_uint64(50000000), 30000)
        self.info = self.read(WORK, 55)
        self.mode, _, self.x, self.y = struct.unpack_from('>BBHH', self.info, 4)
        stage = self.info[12]
        if stage != self.story and 1 <= stage <= 83:
            self.story = stage
            self.milestones.append((stage, self.us))
            print(f'{self.us/1e6:.3f} guest seconds, story {self.story}, at {self.x},{self.y}', flush=True)

    def boot(self):
        from intro_inputs import script
        # Play.cmd's reduced-flash startup switch is the sole pre-boot overlay.
        self.call('write_bank', WORK, C.c_uint64(49), b'\x01', C.c_size_t(1))
        inputs, release = script(quick=True, shortcuts=False)
        last = 0
        for ms, key in inputs:
            if ms > release:
                break
            self.advance(last, int(ms * 1000) - self.us)
            last = key
        self.advance(last, int((release + 1000) * 1000) - self.us)
        self.expect(1)

    def status(self):
        return f'{self.us/1e6:.3f} s, story {self.story}, mode {self.mode}, ({self.x},{self.y}), info {self.info.hex()}'

    def expect(self, story):
        if self.story != story:
            raise AssertionError(f'Expected story {story}, got {self.status()}')

    def tap(self, key, us=45000):
        self.advance(key, us)
        self.advance(0, us)

    def settle(self):
        """Advance scripted scenes, accept default answers and fight turn by turn."""
        hits = 0
        for _ in range(500):
            if self.mode == 1:
                if self.info[14]:
                    self.advance(0, 225000)
                    continue
                if self.info[13] or self.info[45]:
                    self.advance(0, 100000)
                    continue
                break
            if self.mode == 2:
                self.tap(OK if self.info[15] else RUN, 55000)
            elif self.mode == 4:
                # Wait for the first raster step (the battle can be mid-fade).
                if not hits:
                    self.advance(0, 280000)
                foe, actor, current = self.info[19], self.info[42], self.info[43]
                want = 0
                if foe == 54:
                    want = 2 if actor == 1 else 0
                elif foe == 28 and actor == 0 and not self.info[33]:
                    want = 2
                else:
                    # Ness, Paula, Jeff and Poo spend PP or rockets for action 1.
                    resource = self.info[(46, 47, 51, 52)[actor]]
                    if resource >= (4, 4, 1, 8)[actor]:
                        want = 1
                change = want ^ current
                self.tap(OK | (RIGHT if change & 1 else 0) | (DOWN if change & 2 else 0), 25000)
                hits += 1
                if hits > 80:
                    raise AssertionError(f'Battle stalled {self.status()}')
            elif self.mode == 5:
                self.tap(OK)
                self.advance(0, 825000)
                hits = 0
            else:
                raise AssertionError(self.status())
        else:
            raise AssertionError(f'Interaction stalled {self.status()}')

    def check(self, story=None):
        self.advance(0, 500000)
        if self.mode == 1 and not self.info[13]:
            self.tap(OK)
        self.settle()
        if story is not None:
            self.expect(story)

    def talk(self, x, y, face=UP, near=1):
        self.go(x, y, near)
        self.advance(face, 40000)
        self.check()

    def door(self, x, y):
        self.go(x, y, near=0, transfer=True, door=True)

    def go(self, x, y, near=1, transfer=False, door=False):
        """Follow cardinal runs and normal exits, replanning around events."""
        self.settle()
        stalls = 0
        path = []
        visits = {}
        for _ in range(12000):
            p = tile(self.x, self.y)
            if not path or p != path[0]:
                visits[p] = visits.get(p, 0) + 1
                if visits[p] > 6:
                    raise AssertionError(f'Navigation loop on route to {(x,y)}, {self.status()}')
                path = self.atlas.path((self.x, self.y), (x, y), self.story, near, door)
            if len(path) == 1:
                self.advance(0, 50000)
                self.settle()
                return
            nxt = path[1]
            delta = nxt - p
            if delta not in DIRECTIONS:
                delta //= 2
            direction = DIRECTIONS[delta]
            old = self.x, self.y
            # Place pad changes near the end of a 60 Hz tick, after publication.
            stop = (self.us * 60 // 1000000 + 3) * 1000000 // 60 - 1500
            self.advance(direction | (RUN if visits.get(p, 0) < 2 else 0), stop - self.us)
            if self.mode != 1 or self.info[13]:
                self.advance(0, 200000)
                self.settle()
                path = []
                stalls = 0
            if abs(self.x - old[0]) + abs(self.y - old[1]) > 64:
                self.advance(0, 675000)
                self.settle()
                if transfer:
                    return
                path = []
                stalls = 0
                continue
            if old == (self.x, self.y):
                stalls += 1
                if stalls > 35:
                    raise AssertionError(f'Stuck heading to {(x,y)} via {xy(nxt)}, {self.status()}')
            else:
                stalls = 0
            if path and tile(self.x, self.y) == nxt:
                path.pop(0)
        raise AssertionError(f'Long walk to {(x,y)}: {self.status()}')

def early(b):
    """From New Game through the third recorded sanctuary, using only the pad."""
    b.boot()
    for x, y, stage in (
        (7640, 376, 2),    # Mom
        (2136, 264, 3),    # Pokey
        (2656, 360, 4),    # return home
        (7792, 352, 5),    # answer knocking
        (7584, 360, 6),    # get dressed
        (7664, 328, 7),    # answer telephone
        (2008, 128, 8),    # Picky
    ):
        b.talk(x, y)
        b.expect(stage)
    b.go(2088, 168)        # meteor
    b.expect(9)
    b.go(2552, 524)        # Starman Junior
    b.expect(10)
    b.talk(7056, 868)
    b.expect(11)
    b.talk(7096, 872, RIGHT)
    b.expect(12)
    b.go(2640, 392)        # sunrise and photograph
    b.expect(14)
    b.talk(7984, 472)
    b.expect(15)
    assert b.save[45] & 32, 'Sharks quest did not activate'
    b.talk(1568, 1824)     # Pogo Punk
    b.talk(1616, 1640)     # Frank and Frankystein Mark II
    b.check()              # rest
    b.talk(7872, 224)      # Mayor Pirkle
    assert b.save[45] == 47, ('Missing Shack key', b.status())
    b.go(1456, 592)
    b.talk(1088, 2152)     # all four ropes and Titanic Ant
    b.expect(19)
    assert b.save[45] == 63, 'Shack was not unlocked'
    b.go(1192, 368)        # Giant Step
    b.expect(20)
    b.go(1456, 504)        # return down the same ropes
    b.expect(21)
    b.talk(7072, 408)      # police station and Captain Strong
    b.expect(28)
    b.go(1704, 1970)
    b.talk(7800, 7920)     # invest with Apple Kid
    b.go(1408, 6560)       # collect receiver at exit
    b.expect(31)
    assert b.save[231] & 128, 'Receiver Phone'
    b.talk(7816, 8136, LEFT)
    b.expect(32)
    b.talk(1312, 7096)     # pencil eraser
    b.expect(33)
    b.talk(4640, 1416)
    b.expect(34)
    b.talk(7000, 9816)     # Franklin badge
    b.expect(35)
    b.talk(7552, 1936)     # Carpainter
    b.expect(36)
    b.talk(7000, 9816)     # free Paula
    b.expect(37)
    b.talk(6808, 7768, LEFT)
    b.expect(38)
    b.talk(7816, 8136, LEFT)
    assert b.save[232] == 255, ('Wad of Bills', b.status())
    b.go(4184, 7712)
    b.talk(3984, 1144)     # Mondo Mole
    b.expect(40)
    b.go(3096, 8168)
    b.expect(41)
    b.talk(8080, 7528)
    b.talk(7584, 7648)
    b.expect(42)
    b.talk(2224, 6600)     # bus
    b.expect(43)
    b.talk(5408, 9680)
    b.expect(44)
    b.talk(5408, 9624)
    assert b.save[238] & 64, ('Fly Honey', b.status())
    b.talk(5960, 8600)
    b.expect(46)
    b.talk(3216, 5240)
    b.expect(47)
    b.talk(6376, 264)
    b.expect(48)
    b.talk(4464, 4768)
    b.expect(49)
    b.talk(7344, 2328)
    b.expect(50)
    b.go(680, 5312)
    b.expect(51)


def fourside(b):
    b.expect(52)
    b.go(3664, 9648)                 # Gold Mine
    b.talk(6528, 6608)               # Guardian Digger
    b.expect(53)
    b.go(7808, 8672)                 # Clear the diagonal tunnel exits before turning north
    b.talk(5000, 10024)              # George, on the road through the tunnel
    b.expect(54)
    b.go(5856, 3424)
    b.talk(4448, 4960)               # Topolla Theater's Miss Fake
    b.expect(55)
    b.go(3080, 4592)
    b.talk(5000, 6824)               # Department store lift
    b.advance(0, 825000)             # Lift travels immediately, without a dialogue box
    b.door(4368, 6240)               # Blackout and Paula's abduction
    b.go(6000, 5088)
    if b.story == 55:
        b.check()
    b.expect(56)
    b.door(6128, 5096)
    b.talk(5456, 6608)               # Jackie's Café
    b.go(7624, 4720, transfer=True)  # Breaking the illusion returns us to Fourside
    if b.story == 56:
        b.check()
    b.expect(57)
    b.talk(5184, 5072)               # Monotoli lift operator
    b.advance(0, 825000)
    b.talk(6000, 5992)               # Clumsy Robot
    b.expect(58)
    b.talk(5560, 6032)               # Rescue Paula
    b.expect(59)
    assert b.info[34] == 0xff, b.status()
    b.door(5648, 5976)


def dalaam(b):
    b.expect(60)
    b.talk(8000, 2856)               # Revitalizer in the lab
    b.talk(5128, 192)                # Shrooom!
    b.expect(61)
    b.go(272, 3864)                  # Rainy Circle
    b.expect(62)
    b.talk(7984, 2920)               # Sky Runner to Summers
    b.talk(4504, 2792)               # Magic Cake
    b.expect(63)
    b.talk(4968, 4152)               # Mu training
    b.talk(6848, 8328)               # Prince Poo
    b.expect(64)
    b.go(8104, 8328)                 # Exit the palace after returning through the hall
    b.door(8144, 8328)
    b.talk(3552, 3176, DOWN)         # Plague Rat of Doom
    b.expect(65)
    b.go(3880, 4136)                 # Magnet Hill
    if b.story == 65:
        b.check()
    b.expect(66)
    assert b.info[37] == 0xff, b.status()
    b.door(3944, 4112)


def scaraba(b):
    b.expect(67)
    b.talk(6944, 2872, RIGHT)        # Accept the crossing and fight Kraken
    b.expect(68)
    b.talk(4272, 8944, RIGHT)        # Guardian General
    b.talk(896, 3728)                # Check casket from below, clear of the door tile
    b.expect(69)
    b.talk(5336, 7168, RIGHT)        # Master Barf from the west bank
    b.expect(70)
    b.talk(464, 360)                 # Tenda chief
    b.expect(71)
    b.door(688, 112)
    b.talk(2080, 5536)               # Thunder and Storm
    b.expect(72)
    b.go(3576, 6192)                 # Pink Cloud
    b.expect(73)
    assert b.info[38] & 0x7f == 0x7f, b.status()
    b.door(3624, 6184)


def lumine(b):
    b.expect(74)
    b.talk(1176, 2696, DOWN)         # Talking Rock
    b.talk(3504, 224)                # Electro Specter
    b.expect(75)
    b.go(7280, 4792)                 # Lumine Hall
    b.expect(76)
    b.door(6448, 4808)
    b.talk(2296, 2600)               # World-Wise Tenda
    b.talk(3344, 6392)               # Carbon Dog
    b.expect(77)
    b.go(6304, 9896)                 # Fire Spring
    if b.story == 77:
        b.check()
    b.expect(78)
    assert b.info[39] == 0x3f, b.status()
    b.door(6352, 9872)


def finale(b):
    b.expect(79)
    b.talk(8040, 8152)               # Flying Man
    assert b.info[40] & 1, b.status()
    b.talk(5544, 4280)               # Ness's Nightmare
    b.expect(80)
    b.door(1976, 2624)
    b.talk(5800, 176, LEFT)          # Dr. Andonuts
    b.expect(81)
    b.talk(6032, 272, RIGHT)         # Phase Distorter and four prayers
    b.expect(82)
    assert b.info[41] == 4, b.status()
    # Read each page. BACK would skip the credits, leaving only the story flag.
    b.go(7584, 360)
    b.advance(UP, 40000)
    b.advance(0, 500000)
    for _ in range(12):
        b.tap(OK, 80000)
        if b.info[54]:
            break
    assert b.mode == 2 and b.info[54] == 1, b.status()
    b.expect(83)
    assert b.info[40] == 0x1f, b.status()


def late(b):
    b.expect(51)
    b.door(624, 5280)
    fourside(b)
    dalaam(b)
    scaraba(b)
    lumine(b)
    finale(b)

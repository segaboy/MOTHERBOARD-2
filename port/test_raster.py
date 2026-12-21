"""Compare 180 contiguous, fully lit 60 Hz samples to independent reference data.

The source-palette diagnostic preserves the original steps for these frozen
digests. test_battle_motion.py checks the interpolated default separately.
The reference uses the US cartridge and TheRunaway5/Phase-Distorter's native
BattleBackground::advance at d6b5802b4e6fec5c1f3c6781e31037d299870e24.
It starts from cold layer state with the first advance on even parity. The
full-rate path refreshes both distortion tables on every tick. The original
path alternates the two layers, starting with the primary. The two paths
share original artwork, scrolling and palette clocks. Samples use the
encounter window, RGB555 half addition, 5-to-8-bit replication and
nearest-neighbor output at 320 by 240.
Digests cover RGB payloads before the optional display filter. No game
images or reference emulator are needed to check a finished build.
"""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import json
from verify import run

TICKS = 180
HEADER = b'P6\n320 240\n255\n'
# US encounter number, opening frame digest, digest of the entire sequence.
REFERENCES = [
    (  2, 'e55bc1fc1d2686b576067920187c63c109d9a2041b73a710aa362543253ab88d',
          '4319c1f5cf73b1a433d5021f95ca5d4dfbde26aa6f76a8ac3d588f405fcb0af4'),
    (  1, 'c7949f1e65f2715857bad20949026a0e179f7ca015735c1cf0827a7f5728ccd9',
          '30f0ea9882ea2b779e28f7f10dbe80e207fc7a7fb012088fa11c365738a3fa7b'),
    (  3, '043f3a3a4ccc596a273e018fc28a5a737620bd2a676bdf8c9a0b398ee3f108f3',
          '0a46e984af3786b5d3b68700b5b5491cd8ce9285670ead85ddacf0cb8eee14b6'),
    (474, '6ece1c752aa9f3053c5a7ea3470665f75cfba47d098f0f9cc21d8d215f8d3fa7',
          '19221aad06f49ccf45da3201bc8356bc5a4f11032dab86eef6f27cd198e81801'),
    (202, '61b43ecd9200fb89c896afc00ebbfb09dd1c4291e0c7bddd74ddff1687f10b18',
          '65d16fe79782fb1aefd29bd17d60395f6f48a8e9ba8400973ba47b536d1e3cc0'),
    (199, 'ed86f8624d65e36510c50ceb1adf20f8dae6791240897470382332cb542a514b',
          'bcfbb1ffa8cdc1fc3496a32e4dd73b92ad658b445100797a43582ffe0aaf2b16'),
    (450, '946446ecd932f312237a691630bedc555c3c86e6b093cb6b46081df212742b71',
          '0296b689e686a5b2584fdda63edb149f4555e172061019986b74b1a2914a3e7c'),
    (448, '6da3edf75b02283a484d6c473fc6fd8b0b2bd187ff5a5fdefabb7ad713cad29d',
          'ac6f6bf51d35cbd1e3d41d1b1b8cc48006e1cd37ffbf2fe4a182c93f15aa826d'),
    (449, '8ed24d994e61dd6ccd4428d4fb1711e01174f010f5a854855e4b535be9fabe25',
          '333733977e2a7d49800a8e00dcdce0be642194071f8b4006353c3f086b3a297a'),
    (432, '05e3e34f21f7a247d739c1cf8eaf7852c8ba38ece667a4f0cc12b244d7340d72',
          '054fce4dbf4263712e3eb1625d22c2ede2e1fdbf32edc11832aeca126f1dd102'),
]
# Original alternating distortion publication applies to dual-layer pairs only.
ALTERNATING = {
    3: (474, 'e2721f36dd45a782b5b57cf2042c1f73144331fb3cd8009869fa221f0af84be9',
              '20e89cf3eb31a0179e690d72a354ec9ca5db608b23281057734e2a2f1325df02'),
    6: (450, 'a48958813e2f75929ad9a656f21e060595013f103f714b46e554342bd1adb94c',
              '522ba870dc86171b5dce1358c0bac8139dce0f05fe04a75b9123c6f536614909'),
    7: (448, 'e52f88ed20aa0d2aab4af2d9cc768b8fd6cb24dfbd35bc6a7e972ba40e9bae01',
              'b117cd5bd1c824b144398f3fefdce20c4533efcad9af927fd7b56202de801e4d'),
    8: (449, '2f748b574763b3f6697f20570b8200283ff8302f42a01c9c2b6d7b19bbc0386d',
              'f9a0371926940171b7907e4f66bb6302ea8c7c0b5468cdf63cc6c1f1dc035300'),
}


def check(folder, reference):
    group, first, expected = reference
    manifest = json.loads((folder / 'run_manifest.json').read_bytes())
    video = manifest['video']
    assert video['capture_fps'] == 60 and not video['dropped_frames']
    samples = video['samples']
    assert len(samples) >= TICKS

    def pixels(sample):
        data = (folder / 'frames' / sample['file']).read_bytes()
        assert data.startswith(HEADER) and len(data) == len(HEADER) + 320*240*3
        return memoryview(data)[len(HEADER):]

    start = next((i for i, sample in enumerate(samples[:len(samples)-TICKS+1])
                  if sha256(pixels(sample)).hexdigest() == first), None)
    assert start is not None, f'Group {group} never displayed the first reference frame'
    digest = sha256()
    for i in range(TICKS):
        current = samples[start+i]
        assert current['publication'] == samples[start]['publication']+i, (group, i)
        digest.update(pixels(current))
    assert digest.hexdigest() == expected, (group, digest.hexdigest(), expected)
    print(f'PASS group {group}, {TICKS} frames from sample {start}', flush=True)


if __name__ == '__main__':
    cli = ArgumentParser(description=__doc__)
    cli.add_argument('game', type=Path)
    cli.add_argument('output', type=Path)
    args = cli.parse_args()
    game = args.game.resolve()
    target = args.output.resolve()
    for key, base, refs in [('full', 10, enumerate(REFERENCES)),
                            ('stock', 20, ALTERNATING.items())]:
        for index, ref in refs:
            name = f'{index:02d}-group-{ref[0]}'
            run(game, game/'boothush.exe', target/key, name, 4200, [],
                video=60, dashboard=False, start_night=base+index, source_palette=True)
            check(target / key / name / 'run', ref)

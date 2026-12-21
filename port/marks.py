"""Publisher art for the enhanced opening, independent of the US media."""
from pathlib import Path
import numpy as np


def load(name):
    """Read a 1-character-per-pixel XPM2 source and center it on the native field."""
    src = Path(__file__).with_name('marks') / (name + '.xpm')
    magic, spec, *lines = src.read_text(encoding='ascii').splitlines()
    w, h, colors, width = map(int, spec.split())
    if (magic != '! XPM2' or width != 1 or not 1 < colors <= 16 or
            not 0 < w <= 256 or not 0 < h <= 224 or len(lines) != colors+h):
        raise ValueError('Invalid publisher sprite: ' + name)
    pens = {}
    palette = np.zeros((16, 3), dtype=np.int32)
    for i, line in enumerate(lines[:colors]):
        symbol, kind, value = line.split()
        if symbol in pens or kind != 'c' or (i == 0) != (value == 'None'):
            raise ValueError('Bad publisher palette: ' + name)
        pens[symbol] = i
        if i:
            palette[i] = list(bytes.fromhex(value.removeprefix('#')))
    page = np.zeros((224, 256), dtype=np.uint8)
    x, y = (256-w)//2, (224-h)//2
    for row, line in enumerate(lines[colors:]):
        if len(line) != w:
            raise ValueError('Wrong publisher row length: ' + name)
        page[y+row, x:x+w] = [pens[c] for c in line]
    return page, palette


def layers(colors):
    """Fit two 3-bit DAC levels per channel to the brand colors.

    Both maps use the same nonzero pen for a visible pixel. The VCE
    supplies the coarse level and the VDP fills the gap to the next one.
    Pen zero on both chips stays black throughout the fade.
    """
    a, b = 227, 28
    vce = np.arange(8)*255//7
    vdp = np.arange(8)*36
    steps = (vce[:, None]*a+127)//255 + (vdp*b+127)//255
    fitted = np.abs(colors[..., None] - steps.ravel()).argmin(axis=2)
    base = np.zeros(256, dtype='>u2')
    base[:16] = (fitted//8) @ [8, 64, 1]
    detail = ((fitted % 8) @ [2, 32, 512]).astype('>u2')
    return base.tobytes()+detail.tobytes(), a, b


def card(tick, cards):
    """Five holds on the existing music cue, with five dark ticks for each load."""
    index = max(0, (tick-58)//120)
    first = 63+120*index
    last = first+115
    scene, (record, a, b) = cards[index]
    # A small linear component leaves a visible step at either end of
    # the smoothstep. Quantize once, directly to the two gain registers.
    x = max(0., min(1., (tick-first+1)/28, (last-tick)/29))
    light = x*(0.25+0.75*x*(3-2*x))
    return scene, record, round(a*light), round(b*light)

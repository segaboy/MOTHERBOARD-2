"""Round the title's light falloff while building the TG16 background."""
import numpy as np


def soften(layer):
    """Return 4-bit aura pens, with pen 1 reserved for the backdrop."""
    # The brightest ring traces the lettering even where sprites cover the
    # background. Find squared distances to it in two separable passes.
    radius = 14
    squared = np.where(layer == 127, 0, radius * radius).astype(np.int16)
    for rows in (squared, squared.T):
        source = np.pad(rows, ((radius, radius), (0, 0)), constant_values=radius * radius)
        for offset in range(-radius, radius + 1):
            start = radius + offset
            np.minimum(rows, source[start:start + len(rows)] + offset * offset, out=rows)

    # Keep some of the original diamond-shaped falloff. Limit the lift to
    # two shades at corners and keep the original outer contour and counters.
    ring = (layer >= 113) & (layer <= 127)
    original = np.where(ring, layer.astype(np.int16) - 112, 1)
    radial = 15 - np.sqrt(squared.astype(np.float64))
    blended = np.rint((3 * radial + original) / 4)
    return np.where(ring, np.clip(blended, original, original + 2), 1).astype(np.uint8)

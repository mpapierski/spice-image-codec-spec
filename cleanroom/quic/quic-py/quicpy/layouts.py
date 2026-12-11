"""Output layouts: spec 6.4 and the raw layouts of spec 8.1.

Spec 6.4 leaves the memory layout to the API. Implementation choice IC17: offer exactly the raw
layouts of spec 8.1, for exactly the type and layout pairs that spec 6.4 (informative) says the
reference library offers. These are also the pairs whose hashes the manifest lists (spec 8.1).
"""

from .arith import pow2, shr
from .errors import RequestError

# Implementation choice IC10: the layout names of spec 8.1 and of the command-line contract.
LAYOUT_NAMES = ["gray", "rgb16", "rgb24", "rgb32", "rgba"]

# Spec 6.4 (informative): the layouts offered for each type.
OFFERED = {
    "gray": ["gray"],             # Spec 6.4: GRAY as GRAY only.
    "rgb16": ["rgb16", "rgb32"],  # Spec 6.4: RGB16 as RGB16, or as RGB32 expanded.
    "rgb24": ["rgb24", "rgb32"],  # Spec 6.4: RGB24 and RGB32 streams as either RGB24 or RGB32.
    "rgb32": ["rgb24", "rgb32"],
    "rgba": ["rgba"],             # Spec 6.4: RGBA as RGBA only.
}


def expand5(v):
    """Spec 2.2 and spec 6.4 (informative): a 5-bit value v expanded to (v << 3) | (v >> 2).
    v << 3 is written as v x 2^3 (IC1); its low three bits are zero and v >> 2 < 8, so | is +."""
    return v * pow2(3) + shr(v, 2)


def to_layout(image, layout):
    """Spec 8.1: the image in a raw layout, rows tightly packed, top row first.

    Raises RequestError when the layout is not offered for the image's type: spec 6.4, an error in
    the request, not a rejection of the stream.
    """
    if layout not in OFFERED[image.type_name]:
        raise RequestError("a " + image.type_name + " stream cannot be written as " + layout)
    out = bytearray()
    channels = image.channels
    y = 0
    while y < image.height:
        x = 0
        while x < image.width:
            if layout == "gray":
                # Spec 8.1: GRAY: Y.
                out.append(channels[0][y][x])
            elif layout == "rgb16":
                # Spec 2.2: R in bits 14...10, G in bits 9...5, B in bits 4...0; bit 15 = 0
                # (spec 8.1). Spec 8.1: little-endian 16-bit.
                value = (channels[0][y][x] * pow2(10) + channels[1][y][x] * pow2(5)
                         + channels[2][y][x])
                out.append(value % 256)
                out.append(value // 256)
            else:
                red = channels[0][y][x]
                green = channels[1][y][x]
                blue = channels[2][y][x]
                if image.type_name == "rgb16":
                    # Spec 6.4: RGB16 as RGB32 expands each 5-bit value.
                    red = expand5(red)
                    green = expand5(green)
                    blue = expand5(blue)
                # Spec 8.1: RGB24: B, G, R; RGB32: B, G, R, X; RGBA: B, G, R, A.
                out.append(blue)
                out.append(green)
                out.append(red)
                if layout == "rgb32":
                    # Spec 8.1: decoded RGB32 has X = 0.
                    out.append(0)
                elif layout == "rgba":
                    out.append(channels[3][y][x])
            x = x + 1
        y = y + 1
    return bytes(out)

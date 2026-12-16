"""Clean-room decoder for SPICE QUIC lossless image streams.

Written from "SPICE QUIC image streams: decoder specification", draft 0.5, and brought up to
draft 0.8 (cleanroom/spec/quic-decoder-spec.md), which changes no decoding rule (IC23); and,
where that specification names it as the origin of a technique, the SFALIC paper [SFALIC]
(cleanroom/paper/sfalic-preprint.txt). Both are pinned by SHA-256 in the Sources table of
PROVENANCE.md. Every item cites its source; PROVENANCE.md maps every normative statement of the
specification to the code.

Implementation choice IC1: deliberately naive, as requested. One bit is read at a time, the code
family of spec 3.2 is recomputed from its formulas on every use, 2^n is built by repeated doubling
and the logarithms by counting, there are no derived tables (only J of spec 3.5 and K of Annex A,
which are normative), and the run limit of spec 6.3 is found by scanning columns.

Spec 7.2 SHOULD: a rejected stream is reported by raising Rejected, and no image is returned for
it; callers must not use any output of a rejected stream.

Implementation choice IC2: Python 3, standard library only, one package with a module per part of
the specification.
"""

from .errors import Rejected, ResourceLimit, RequestError
from .decoder import DecodeOptions, Image, decode, decode_stream
from .layouts import LAYOUT_NAMES, to_layout

__all__ = [
    "Rejected",
    "ResourceLimit",
    "RequestError",
    "DecodeOptions",
    "Image",
    "decode",
    "decode_stream",
    "LAYOUT_NAMES",
    "to_layout",
]

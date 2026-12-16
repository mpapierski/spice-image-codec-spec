# Questions on the specifications

Raised by the implementer of `enc-py/` (the encoders), under rule 6 of this package's
`README.md`. Each question says what the specification leaves open, what was observed by running
the black boxes or reading the package's data, and what the encoder does meanwhile, as an
implementation choice of `enc-py/PROVENANCE.md`.

None of the questions stops an encoder from writing valid streams: each is about a choice the
specifications leave to the encoder, or about informative text that the package's data seems to
contradict. The specifications cited are QUIC draft 0.14, LZ draft 0.9 and GLZ draft 0.6.

**Status, 2026-12-15.** After the package README's update of 2026-12-15, `glzenc.py` copies only
within the image being coded and writes no copy from another image (`enc-py/PROVENANCE.md`,
IC22). That makes EQ1 and EQ2 moot for the encoder: each says so below. Both are kept, unchanged
otherwise, because they are still open questions about the specification, and their observations
still describe the package's data. EQ3 is unchanged.

**Status, 2026-12-16.** LZ draft 0.10 and GLZ draft 0.7 answer all three questions: EQ1 in GLZ
§6.2 and the note of §4.4, EQ2 in GLZ §8.1, EQ3 in LZ §7.1. Each question below ends with how it
was answered and whether the answer agrees with what enc-py does. No answer changes what enc-py
writes. One small point is left open, under EQ1: how an XXXA or A8 image counts against the
window.

## EQ1. GLZ: how the window is counted (GLZ §6.2, §4.4)

The package's README defines the encoder's `<window>` argument as "the window in pixels, as GLZ
spec §6.2 uses the term". §6.2 is informative and says only that "before coding an image, the
dictionary drops its oldest images until the window holds the new one", and the note of §4.4 that
$h_j$ is "$j$ minus the id of the oldest image in the window, or 0 if the window had to be
emptied". It leaves open:

1. What an image counts against the window: $W \cdot H$ pixels for every type, or something else
   for palette types (whose units pack $p$ pixels, GLZ §2.2) or for RGBA (two passes)?
2. Whether "holds the new one" means that the retained earlier images and the new image together
   are at most the window ($\le$), or less than it.
3. What happens to an image larger than the window, which §6.2 says the SPICE server does not
   GLZ-encode: is the window emptied and $h = 0$, and does the image then join the window?
4. Whether $h_j$ for the session's first image is 0 because the window is empty, as for an
   emptied window.

None of this affects validity: any $h$ with copies only from ids $\ge j - h_j$, and $j - h_j$
never decreasing, gives valid streams (§3.5, §4.3, §4.4).

Observed: the manifest's `head` values, which describe the reference encoder's streams, agree
with the reading below for all 754 images of the 207 sessions. Only the six `window_*` sessions
(window 3 001 pixels, ten images of 1 200 pixels each) drop images, and there the heads are 0, 1,
1, …, 1; in the other sessions every image fits, and the head of image $j$ is $j$. The package's
sessions do not test questions 1, 3 and 4 beyond that.

Meanwhile (IC13): an image counts $W \cdot H$ pixels; before image $j$ is coded, the oldest
images are dropped while the retained images and image $j$ together exceed the window; $h_j$ is
$j$ minus the oldest retained id, or 0 when none is retained; image $j$ then joins the window
whatever its size, so an image larger than the window is dropped again before the next image.

**Update 2026-12-15: moot for the encoder.** `glzenc.py` no longer keeps a window: it copies only
within the image being coded, writes $h = 0$ in every header (IC23), and checks `<window>` but
otherwise does not use it (IC24). IC13 is superseded. How the window is counted no longer changes
any stream enc-py writes. The question stays open for the specification: §6.2 and the note of
§4.4 still leave it to the reader, and an encoder that copies from earlier images would need the
answer.

**Answered 2026-12-16, in GLZ draft 0.7 §6.2 and the note of §4.4.**

1. An RGB16, RGB24, RGB32 or RGBA image counts $W \cdot H$ pixels, once, not once a pass. A
   palette image counts $\lceil W/p \rceil \cdot p \cdot H$. IC13 (2026-12-12) agreed for the
   four RGB types, and differed for a palette image whose width is not a multiple of $p$: it
   counted $W \cdot H$. GLZ §8.5 notes this difference.
2. The dictionary drops its oldest images, one at a time, while the images it keeps and the new
   one together count more pixels than the window: so they may count exactly the window. IC13
   agreed.
3. An image that counts more than the window is an error in the reference encoder. IC13 differed:
   it emptied the window, coded the image with $h = 0$, and let it join the window. No image of
   the corpus counts more than its session's window, so the difference never showed. GLZ §8.5's
   comparison names only the palette difference; this one may be worth adding there.
4. If no image is left in the window, $h$ is 0, as for the first image of a session. IC13 agreed.

Draft 0.7 also says how the reference counts an image given in segments of rows; enc-py takes
whole images only.

Agreement with enc-py now: none of this applies to `glzenc.py`, which keeps no window and writes
$h = 0$ in every header (IC23, IC24). That is valid: GLZ §2.3 lets $h$ take any value, and GLZ
§8.5 records it.

Left open, and moot for enc-py: §6.2 does not say how an XXXA or A8 image (types 10 and 11)
counts. The SPICE server never GLZ-encodes either type (§6.2, "Types"), but GLZ defines both, and
an encoder that keeps a window and codes them would need the count. A reading consistent with the
rest would be $W \cdot H$, one unit a pixel; this file does not assume it.

## EQ2. GLZ: what the `<encoder>` of a list line changes (GLZ §6.2, §8.1)

The README's list gives each image the number of the session's encoder that codes it, and says
the encoders share one dictionary, "as GLZ spec §6.2 describes and §8.1 tests". No rule of GLZ
§2–§5 depends on which encoder coded an image: a stream names its image by id, and copies by
image distance. §6.2 explains that the images of one dictionary come on several display channels
and may arrive out of order, and §4.5 makes a decoder wait for an image that has not arrived.

Is an encoder expected to do anything with the number: for example, to copy only from images that
the same encoder coded, or that another encoder has finished, so that a client need not wait? Or
is it there only so that sessions can be made to arrive out of order?

Observed: every package session decodes to the manifest's outputs with copies from any earlier
image of the same type in the window, whichever encoder coded it (`enc-py/logs/check-glz.log`).
The checker decodes in coding order, so it cannot show waiting.

Meanwhile (IC18): the number is checked to be a decimal number and otherwise unused. Any image
may copy from any earlier image of its type in the window.

**Update 2026-12-15: moot for the encoder.** No image copies from another image now (IC22), so
which encoder coded an earlier image cannot change what an image copies. The number is still
checked and otherwise unused (IC25). The observation above was made with the encoder of
2026-12-12, which did copy from earlier images; the checks of 2026-12-15 make none. The question
stays open for the specification, for an encoder that copies from earlier images.

**Answered 2026-12-16, in GLZ draft 0.7 §8.1.** The number stands for the display channel an
image came on (§6.2). No rule of §2–§5 depends on it; it matters only to the order in which a
session's streams can arrive; and an encoder under test may ignore it. The six sessions with three
encoders hold 140 copies from an image that another encoder coded.

Agreement with enc-py: full. enc-py has always ignored the number beyond checking it (IC18, then
IC25), and the encoder of 2026-12-12 copied from any earlier image of the same type whichever
encoder coded it, which is what §8.1 says the corpus's own streams do. The question is closed.

## EQ3. LZ and GLZ: RGB16 bit 15, the informative notes and the manifests (LZ §4.1, §7.1; GLZ §3.1)

LZ §4.1 (informative) says the reference encoder ignores bit 15 when it compares RGB16 pixels, so
that "decoded RGB16 images can differ from the encoder's input in bit 15". GLZ §3.1 says the same
of copies. The package README asks for streams that decode "to the input image".

Observed in `corpus/lz/manifest.json`: for every one of the 26 RGB16 cases, the RGB16 output's
SHA-256 equals the SHA-256 of the case's `.raw` input, bit 15 included. Four of those inputs
(`rgb16_noise_64x64`, `rgb16_mixed_64x64`, `rgb16_far_256x96`, `rgb16_mixed_256x96_bu`) hold
pixels that are equal in their low 15 bits but differ in bit 15, where an encoder that ignores
bit 15 could copy the wrong bit 15. LZ §7.1 says the manifest holds "the SHA-256 of the
reference's output". So either the reference made no such copy in these four cases, or the RGB16
hashes were computed from the input. For GLZ, §8.1 says the hashes are computed from the input,
and the one case with bit 15 set at random (`rgb16_bit15`) lists only the RGB32 output; that is
consistent.

Is an encoder whose RGB16 streams decode to the input except in bit 15 conforming, for the
purposes of the LZ corpus? And does LZ §7.1 describe how the RGB16 hashes were made?

Meanwhile (IC6): both encoders compare and carry all 16 bits of an RGB16 unit, so the RGB16
output equals the input exactly; the checker's results do not depend on the answer.

**Answered 2026-12-16, in LZ draft 0.10 §7.1.** Every RGB16 output in the LZ manifest equals its
case's input, bit 15 included, and the four inputs named above are those whose pixels differ only
in bit 15. In them the reference encoder made no copy that changed bit 15, so the manifest's
hashes are the reference's outputs and also equal the inputs: they check that an encoder keeps
bit 15. An encoder that ignores bit 15, as the reference does, still writes valid streams, but on
those four inputs they may decode to RGB16 output that differs from the manifest, in bit 15 only.
So the answer to the first question is: valid, but not a match for the corpus on those four cases.
GLZ is unchanged: §8.1 computes the expected outputs from the input.

Agreement with enc-py: full. Both encoders keep all 16 bits (IC6), so their RGB16 output equals
the input and matches the manifest on every case, as the checks show. The question is closed.

#!/bin/sh
# Build the reference GLZ driver from the pinned copies in harness/spice-server, harness/spice-gtk
# and harness/spice-common.
#
#   harness/glz/build.sh [<build-dir>] [asan]
#
# Produces <build-dir>/glzref (or glzref-asan, built with AddressSanitizer). Needs a C compiler,
# glib-2.0 and pixman-1 (via pkg-config) and spice-protocol headers. The binary links
# LGPL-2.1-or-later code from the SPICE server, spice-gtk and spice-common.
# SPDX-License-Identifier: MIT OR Apache-2.0
set -eu

here=$(cd "$(dirname "$0")" && pwd)
h=$(cd "$here/.." && pwd)
build=${1:-"$h/../build"}
mkdir -p "$build"
build=$(cd "$build" && pwd)
variant=${2:-}

if [ -z "${SPICE_PROTOCOL_CFLAGS:-}" ]; then
    for d in /opt/homebrew/include/spice-1 /usr/local/include/spice-1 /usr/include/spice-1; do
        if [ -f "$d/spice/macros.h" ]; then SPICE_PROTOCOL_CFLAGS="-I$d"; break; fi
    done
fi
: "${SPICE_PROTOCOL_CFLAGS:?spice-protocol headers not found; set SPICE_PROTOCOL_CFLAGS}"
DEPS_CFLAGS=$(pkg-config --cflags glib-2.0 pixman-1)
DEPS_LIBS=$(pkg-config --libs glib-2.0 pixman-1)
CC=${CC:-cc}

# SPICE server commit 3c863c1ebdedd02959e35d34312347d78276d0c5, spice-gtk commit
# 3d626aa11f47cc62740a83fc3310dbb88e296189, spice-common commit
# 242a9d5148380758d613139873ab69d8a238166e. Set GLZ_ALLOW_UNPINNED=1 to build from other files.
pinned='0a48e42f4ae3a2c5f7c44f9dbd03f0f3a99bdd3ac4909af74f6f19937d05a38f  spice-server/server/glz-encoder.c
b218bb0c0cb2b350fdffb44e57d97ec6fd85b2e56baad068ef514d5f0e85729e  spice-server/server/glz-encoder.h
f7825283ca5119e5bf0614af01ae3bae744070b7c2b73f78db6836d97e0db360  spice-server/server/glz-encoder-priv.h
0e08410e819d49d028598ef4a5c8e41d30e8091a7bf10637118730c073f2c5b8  spice-server/server/glz-encoder-dict.c
ad69006eb87b163dbe603b60b1cc1f9e9b5760e9f9acc822e477c49a51b4d4c1  spice-server/server/glz-encoder-dict.h
dd869d9f60483312465046af4f4eb31e2c5648f0b88058ce78e481a81ab20e16  spice-server/server/glz-encode.tmpl.c
c0104430fe3516307ff871beb8131260200c858c2dad051bce5b0c14c0209a3d  spice-server/server/glz-encode-match.tmpl.c
17a62e69632ef2d91d337f93f8f1f70905491484680e6c990831dbdccc157d82  spice-gtk/src/decode-glz.c
8e791bc340d838b0af7c8c687e23a9032bc5d8b23cd73facc7fd2ed82964becd  spice-gtk/src/decode-glz-tmpl.c
4c5553cc4487e798953ec10761b1574e3d3bdceb2636cbf66b6a43ff12cdccfb  spice-common/common/canvas_utils.c
e3c43b8d28de83774f74111281d55e28b9fa34119c7a4f0c412461c01d4c3c0a  spice-common/common/canvas_utils.h
a09b539bd395fbba07f95146b091c59e7e430f05a88a97181bffe2a3b0363633  spice-common/common/pixman_utils.h
7bb84e112a4ce59e982f0869653375a5886855983559591c1004ee8e8ee40a5b  spice-common/common/draw.h
387d97c32811355964370e2b374aaf1d885b566b0ae78c422e457e507c07068f  spice-common/common/mem.c
98410ad146d7cf1452c4ade46f168e3cca6601852a854a6f7aa27d02d9bd8156  spice-common/common/mem.h
5c73056e76de152c37a1717382d923450bed1f93cbab94bf9616be42d127b3ee  spice-common/common/lz_common.h'
if command -v sha256sum >/dev/null 2>&1; then sha256="sha256sum"; else sha256="shasum -a 256"; fi
if ! (cd "$h" && printf '%s\n' "$pinned" | $sha256 -c - >/dev/null 2>&1); then
    (cd "$h" && printf '%s\n' "$pinned" | $sha256 -c - 2>&1 | grep -v ': OK$') >&2 || true
    if [ "${GLZ_ALLOW_UNPINNED:-0}" != 1 ]; then
        echo "GLZ source files differ from the pinned ones; set GLZ_ALLOW_UNPINNED=1 to build anyway" >&2
        exit 1
    fi
fi

out="$build/glzref"
flags="-O2"
if [ "$variant" = asan ]; then
    out="$build/glzref-asan"
    flags="-O1 -fsanitize=address,undefined -fno-omit-frame-pointer -fno-sanitize-recover=undefined"
fi

# The stub folder comes first: it stands in for config.h, the SPICE server's red-common.h and
# spice-gtk's decode.h, gio-coroutine.h, spice-util.h and spice-version.h.
# shellcheck disable=SC2086
$CC -std=gnu11 -g $flags -Wall -Wno-unused-function -Wno-unused-variable -pthread \
    -I"$here/stub" -I"$h/spice-server/server" -I"$h/spice-common" -I"$h/spice-common/common" \
    $SPICE_PROTOCOL_CFLAGS $DEPS_CFLAGS \
    -o "$out" "$here/glzref.c" \
    "$h/spice-server/server/glz-encoder.c" "$h/spice-server/server/glz-encoder-dict.c" \
    "$h/spice-gtk/src/decode-glz.c" \
    "$h/spice-common/common/canvas_utils.c" "$h/spice-common/common/mem.c" \
    "$h/spice_log_stub.c" $DEPS_LIBS
echo "built $out"

#!/bin/sh
# Build the reference LZ driver from the spice-common files in harness/spice-common (or a checkout).
#
#   harness/lz/build.sh [<path-to-spice-common>] [<build-dir>]
#
# Produces <build-dir>/lzref. Needs a C compiler, glib-2.0 headers (via pkg-config) and
# spice-protocol headers. The binary links spice-common's LGPL-2.1-or-later lz.c.
# SPDX-License-Identifier: MIT OR Apache-2.0
set -eu

here=$(cd "$(dirname "$0")" && pwd)
spice_common=$(cd "${1:-$here/../spice-common}" && pwd)
build=${2:-"$here/../../build"}
mkdir -p "$build"
build=$(cd "$build" && pwd)

if [ -z "${SPICE_PROTOCOL_CFLAGS:-}" ]; then
    for d in /opt/homebrew/include/spice-1 /usr/local/include/spice-1 /usr/include/spice-1; do
        if [ -f "$d/spice/macros.h" ]; then SPICE_PROTOCOL_CFLAGS="-I$d"; break; fi
    done
fi
: "${SPICE_PROTOCOL_CFLAGS:?spice-protocol headers not found; set SPICE_PROTOCOL_CFLAGS}"
GLIB_CFLAGS=$(pkg-config --cflags glib-2.0)
CC=${CC:-cc}

# spice-common commit 242a9d5148380758d613139873ab69d8a238166e. Set LZ_ALLOW_UNPINNED=1 to build
# from other files.
pinned='81f4d8499b043f007c7a547eedb730eaf0e0a6beab5eace2bb258e1b39b6a39f  common/lz.c
456c8bd4b24a7d7893556d446cd51bacfabf20c61919f5d9ea96406017d17ce4  common/lz.h
5c73056e76de152c37a1717382d923450bed1f93cbab94bf9616be42d127b3ee  common/lz_common.h
742a5556575704d591818da24409e180f061c55392435779677f2a0792f0c223  common/lz_config.h
2d95f31ca34cddab6af90d9b99a73f808c6b82787eddc2c1b3bc44e759d58958  common/lz_compress_tmpl.c
06cdf3cdd53717d641408b8d2936910eed88e44aba260c861147ef52f12e7b3e  common/lz_decompress_tmpl.c'
if command -v sha256sum >/dev/null 2>&1; then sha256="sha256sum"; else sha256="shasum -a 256"; fi
if ! (cd "$spice_common" && printf '%s\n' "$pinned" | $sha256 -c - >/dev/null 2>&1); then
    (cd "$spice_common" && printf '%s\n' "$pinned" | $sha256 -c - 2>&1 | grep -v ': OK$') >&2 || true
    if [ "${LZ_ALLOW_UNPINNED:-0}" != 1 ]; then
        echo "spice-common LZ files differ from the pinned ones; set LZ_ALLOW_UNPINNED=1 to build anyway" >&2
        exit 1
    fi
fi

# lz.c includes <config.h>; the spice-common files must come after the stub draw.h, so they are
# copied to a separate folder (quoted includes search the including file's folder first).
src="$build/lz-src"
rm -rf "$src" && mkdir -p "$src/cfg"
: > "$src/cfg/config.h"
for f in lz.c lz.h lz_common.h lz_config.h lz_compress_tmpl.c lz_decompress_tmpl.c log.h macros.h verify.h; do
    cp "$spice_common/common/$f" "$src/"
done
# shellcheck disable=SC2086
$CC -std=gnu11 -O2 -g -Wall -Wno-unused-function \
    -I"$here/stub" -I"$src/cfg" -I"$src" $SPICE_PROTOCOL_CFLAGS $GLIB_CFLAGS \
    -o "$build/lzref" "$here/lzref.c" "$here/../spice_log_stub.c" "$src/lz.c"
echo "built $build/lzref"

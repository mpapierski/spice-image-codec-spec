#!/bin/sh
# Build the reference QUIC driver from a spice-common checkout.
#
#   harness/build.sh <path-to-spice-common> [<build-dir>]
#
# Produces <build-dir>/quicref (pristine upstream sources) and
# <build-dir>/quicref-trace (same sources plus trace hooks, see instrument.py).
# Needs a C compiler, glib-2.0 headers (via pkg-config) and spice-protocol
# headers (spice/macros.h). Set SPICE_PROTOCOL_CFLAGS if they are not under
# $(brew --prefix)/include/spice-1.
set -eu

here=$(cd "$(dirname "$0")" && pwd)
spice_common=$(cd "$1" && pwd)
build=${2:-"$here/../build"}
mkdir -p "$build"
build=$(cd "$build" && pwd)

if [ -z "${SPICE_PROTOCOL_CFLAGS:-}" ]; then
    for d in /opt/homebrew/include/spice-1 /usr/local/include/spice-1 /usr/include/spice-1; do
        if [ -f "$d/spice/macros.h" ]; then
            SPICE_PROTOCOL_CFLAGS="-I$d"
            break
        fi
    done
fi
: "${SPICE_PROTOCOL_CFLAGS:?spice-protocol headers not found; set SPICE_PROTOCOL_CFLAGS}"
GLIB_CFLAGS=$(pkg-config --cflags glib-2.0)
CC=${CC:-cc}

# The corpus, the traces and the binaries in cleanroom/quic/bin were made from spice-common commit
# 242a9d5148380758d613139873ab69d8a238166e. These are the SHA-256 of the files the build uses;
# spec Annex C lists the same values. Set QUIC_ALLOW_UNPINNED=1 to build from other files.
pinned='61b90583d40e02f2ab292fbcadebf29f4f4798aff5c284c3dc6cced26c2a23a6  common/quic.c
a33c0dcb480d2b0dfefc07caab516b81dd568e40b8024beccf5d800cd4748e78  common/quic.h
6791ef209289cc120894ff17aa4633990ca15e14b63d1a6dc36e521e4b97f00c  common/quic_config.h
64dc286c9ad53e366478e504ba976a2b9bc086d6fac508e735b59aa8a512ad8a  common/quic_family_tmpl.c
44e3eb7e588684f0a85afeb4eacf3c75d271bda645566e084a8ae7990c42c107  common/quic_tmpl.c'
if command -v sha256sum >/dev/null 2>&1; then sha256="sha256sum"; else sha256="shasum -a 256"; fi
if ! (cd "$spice_common" && printf '%s\n' "$pinned" | $sha256 -c - >/dev/null 2>&1); then
    (cd "$spice_common" && printf '%s\n' "$pinned" | $sha256 -c - 2>&1 | grep -v ': OK$') >&2 || true
    if [ "${QUIC_ALLOW_UNPINNED:-0}" != 1 ]; then
        echo "spice-common files differ from the pinned ones; set QUIC_ALLOW_UNPINNED=1 to build anyway" >&2
        exit 1
    fi
    echo "warning: building from unpinned spice-common files" >&2
fi

mkdir -p "$build/cfg"
: > "$build/cfg/config.h"

for variant in pristine trace; do
    flag=""
    out="$build/quicref"
    if [ "$variant" = trace ]; then
        flag="--trace"
        out="$build/quicref-trace"
    fi
    python3 -I "$here/instrument.py" "$spice_common/common" "$build/src-$variant" $flag
    # shellcheck disable=SC2086
    $CC -std=gnu11 -O2 -g -Wall -Wno-unused-function \
        -I"$build/cfg" -I"$build/src-$variant" $SPICE_PROTOCOL_CFLAGS $GLIB_CFLAGS \
        -o "$out" "$here/quicref.c" "$here/spice_log_stub.c" "$build/src-$variant/quic.c"
    echo "built $out"
done

( cd "$spice_common" && { git rev-parse HEAD 2>/dev/null || cat REVISION 2>/dev/null || echo unknown; } ) > "$build/spice-common.rev"

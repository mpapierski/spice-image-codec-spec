# spice-common files used by the reference build

These are unmodified copies of the eight spice-common files that `../build.sh` compiles for QUIC,
the six LZ files that `../lz/build.sh` compiles, and the project's licence file, `COPYING`. They are licensed under LGPL-2.1-or-later, as their own headers
say: copyright Red Hat, Inc. and the SPICE project contributors, and for `verify.h` the Free
Software Foundation, Inc. (it comes from Gnulib). They are here so that the
source of the reference binaries in `cleanroom/quic/bin/` stays available with them.

- Repository: `https://gitlab.freedesktop.org/spice/spice-common`
- Commit: `242a9d5148380758d613139873ab69d8a238166e` (2026-11-27)
- Copied on 2026-12-09 from a clone checked out at that commit.

| File | Git blob | SHA-256 |
|---|---|---|
| `COPYING` | `e5ab03e1238af66de157fae2e6270d7e8f967f93` | `592987e8510228d546540b84a22444bde98e48d03078d3b2eefcd889bec5ce8c` |
| `common/quic.c` | `681531677fbd6c3bca5e482c77bb709d4465ef8e` | `61b90583d40e02f2ab292fbcadebf29f4f4798aff5c284c3dc6cced26c2a23a6` |
| `common/quic.h` | `4bfe927aaedfe9348c72fdf2b47b83c900d1c5dc` | `a33c0dcb480d2b0dfefc07caab516b81dd568e40b8024beccf5d800cd4748e78` |
| `common/quic_config.h` | `df92f520698574f3894c7dfbd1345d65d0fbb21c` | `6791ef209289cc120894ff17aa4633990ca15e14b63d1a6dc36e521e4b97f00c` |
| `common/quic_family_tmpl.c` | `6cc051b36889f773fe5401e204db6245d99e27df` | `64dc286c9ad53e366478e504ba976a2b9bc086d6fac508e735b59aa8a512ad8a` |
| `common/quic_tmpl.c` | `ebae992d642a657a7505b3ca0e8145310805f32f` | `44e3eb7e588684f0a85afeb4eacf3c75d271bda645566e084a8ae7990c42c107` |
| `common/log.h` | `714e9161278037fff8668b1a45093c5f40854b37` | `447a0d89ebfb38bb3a4436f3df6c02b976f3501aaa26b9b1776791ea700011a6` |
| `common/macros.h` | `01765abad7e0a39b331f38f47fd81da9d1bbbded` | `28d053f6e078cf152644a1cf152c74696bfcb1d040b01d8c840631d016bdc853` |
| `common/verify.h` | `ecd8cdb096b2a0b48057c92c35f9683a3aabdee0` | `810b533bb887911ff5c4420b2f4fe643e1b541eacc26704f86373069e8175dc7` |

`build.sh` checks the first five against its pinned hashes before building. The last three are
helper headers; it does not check them.

The LZ files, which `../lz/build.sh` checks against the same hashes:

| File | Git blob | SHA-256 |
|---|---|---|
| `common/lz.c` | `5d4fbd917b7602563ae5de064915d8a10516af25` | `81f4d8499b043f007c7a547eedb730eaf0e0a6beab5eace2bb258e1b39b6a39f` |
| `common/lz.h` | `388eda05f9735d111bf47b23c235e9acb7722c07` | `456c8bd4b24a7d7893556d446cd51bacfabf20c61919f5d9ea96406017d17ce4` |
| `common/lz_common.h` | `9b3905f109e579be57065442acc6ca12b421c9ad` | `5c73056e76de152c37a1717382d923450bed1f93cbab94bf9616be42d127b3ee` |
| `common/lz_config.h` | `b44fede8d49a4ba28739a4e95779315c7be8ff4e` | `742a5556575704d591818da24409e180f061c55392435779677f2a0792f0c223` |
| `common/lz_compress_tmpl.c` | `961976f36e1ac7eb490169d0aebf4a1988b59714` | `2d95f31ca34cddab6af90d9b99a73f808c6b82787eddc2c1b3bc44e759d58958` |
| `common/lz_decompress_tmpl.c` | `902039635a9950a7c7096008e0e7b2aa495b9c0a` | `06cdf3cdd53717d641408b8d2936910eed88e44aba260c861147ef52f12e7b3e` |

`make reference` builds from this folder by default. To build from a full checkout instead, pass
`SPICE_COMMON=<path>`.

**Clean-room implementers must not read this folder.**

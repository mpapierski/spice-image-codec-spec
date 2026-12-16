# Common tasks for the SPICE QUIC, LZ and GLZ specifications. Run `make` for the list.
#
# Run make from this folder: every path below is relative to it, and its own path may contain
# spaces. Requirements: python3 for the checks; pandoc and xelatex for `pdf`; a C compiler for
# `tabrand` and `reference`. The default PDF fonts are macOS system fonts. Elsewhere, name others:
#
#   make pdf MAINFONT='DejaVu Serif' MONOFONT='DejaVu Sans Mono'
#
# Outputs go to build/, which no hash list covers. The Python checks remove the __pycache__
# folders they create, so the frozen clean-room packages stay as they were handed over.

SHELL := /bin/sh
PYTHON ?= python3
CC ?= cc
SHA256 ?= shasum -a 256

BUILD := build
TMP := $(CURDIR)/$(BUILD)/tmp
# -B writes no bytecode. Programs the tools start themselves still may, hence RM_PYCACHE.
PY := $(PYTHON) -B -I
RM_PYCACHE := find cleanroom tools -name __pycache__ -type d -prune -exec rm -rf {} +

# Spec PDF.
SPECS := quic-decoder-spec lz-decoder-spec glz-decoder-spec
PDF_FILTER := spec/pdf/gfm-pdf.lua
PDF_ENGINE ?= xelatex
MAINFONT ?= STIXGeneral
MONOFONT ?= Menlo
PANDOC_FLAGS = -f gfm --lua-filter=$(PDF_FILTER) --shift-heading-level-by=-1 \
	--toc --toc-depth=2 --no-highlight --fail-if-warnings \
	-V papersize=a4 -V geometry:margin=2cm -V fontsize=10pt -V colorlinks=true \
	-V 'mainfont=$(MAINFONT)' -V 'monofont=$(MONOFONT)' -V monofontoptions=Scale=0.88

# Checks. QUICREF and DECODER are relative to cleanroom/quic/, where the QUIC checks run.
TRACES := cleanroom/quic/traces
# The text of R. Starosolski's SFALIC preprint is part of the clean-room package, but this project
# may not redistribute it. `make paper` recreates it byte for byte from the author's PDF.
PAPER := cleanroom/quic/paper/sfalic-preprint.txt
PAPER_URL := https://sun.aei.polsl.pl/~rstaros/papers/s2006-spe-sfalic.pdf
PAPER_PDF_SHA256 := 55319cb5ac82699df2a632e180f0805c4db00ba6687736bb1defd76b10fcbc0c
PAPER_TXT_SHA256 := cc9db0cf3e52fba3e5f7f88137e239dfe33e77016f61839dda3f2a3d21d0954a
SPICE_COMMON ?= harness/spice-common
QUICREF ?= bin/quicref
DECODER ?= python3 -B -I quic-py/quicdec.py decode
ITERATIONS ?= 200000
SEED ?= 1

# The clean-room packages are frozen: each decoder pins the hash of its package's list (README.md).
CLEANROOM_PINS := quic:581567c4c3f1d42e6428264f9fbd6466d4ecefa9cf56c65ed93a3fc3cf2c126d \
	lz:48791500607997710f9a8f3d0f549dec6a8ee7782eedd84169ac843362653bd9 \
	glz:033821844cd795d318ff4586e45c5dd2caedc370ec0401fa5c0ba531e9b89ca4 \
	encoders:87b138762d83170869b5dfadf0bb773f47e6ea8c8645878b5a7a9f76db28ad98
HASHED := Makefile .gitignore .gitattributes .github README.md REUSE.toml CITATION.cff LICENSES spice-quic-notes.md spice-lz-notes.md spice-glz-notes.md spec corpus tools \
	harness research cleanroom/quic/SHA256SUMS cleanroom/quic/SPEC-QUESTIONS.md cleanroom/quic/quic-py \
	cleanroom/lz/SHA256SUMS cleanroom/lz/SPEC-QUESTIONS.md cleanroom/lz/lz-py \
	cleanroom/glz/SHA256SUMS cleanroom/glz/SPEC-QUESTIONS.md cleanroom/glz/glz-py \
	cleanroom/encoders/SHA256SUMS cleanroom/encoders/SPEC-QUESTIONS.md cleanroom/encoders/enc-py

# research/tabrand search programs (research/tabrand/README.md, step 4).
TABRAND_PROGS := lcg_hidden seedscan walkscan walkseed seedextra py23scan whscan
TABRAND_CFLAGS ?= -O3 -pthread

# The encoder clean-room package, its encoders, and the spec-side decoder of each format.
ENC := cleanroom/encoders
ENC_FORMATS := quic lz glz
ENC_SPEC_DECODER_quic := tools/quic_decode.py decode
ENC_SPEC_DECODER_lz := tools/lz_decode.py
ENC_SPEC_DECODER_glz := tools/glz_decode.py

.DEFAULT_GOAL := help
.PHONY: help all pdf tex test check verify sums enc-test enc-check paper probes fuzz lz-probes lz-fuzz lz-codes tabrand reference lzref glzref glz-probes glz-fuzz glz-codes clean

help:
	@echo 'make pdf        build/quic-, lz- and glz-decoder-spec.pdf (pandoc, xelatex)'
	@echo 'make tex        the LaTeX source of that PDF, for debugging the layout'
	@echo 'make test       quic-py unit tests (about 10 s)'
	@echo 'make check      spec §8.1-§8.4 checks: entropy layer, model and traces, quic-py on'
	@echo '                the corpus and traces (about 30 s)'
	@echo "make verify     check SHA256SUMS and the clean-room packages' SHA256SUMS"
	@echo 'make paper      download the SFALIC preprint and recreate cleanroom/quic/paper/sfalic-preprint.txt'
	@echo 'make sums       regenerate SHA256SUMS after editing project files'
	@echo 'make all        verify, test, check and pdf'
	@echo 'make probes     spec §8.5 malformed-stream probes, quic-py against quicref (about 1 h)'
	@echo 'make fuzz       spec §8.5 differential fuzzing, ITERATIONS=$(ITERATIONS) SEED=$(SEED)'
	@echo '                (about 45 min)'
	@echo 'make tabrand    build the research/tabrand search programs into build/tabrand/'
	@echo 'make reference  build quicref into build/, from harness/spice-common or SPICE_COMMON=<checkout>'
	@echo 'make lzref      build the LZ reference driver into build/, from harness/spice-common'
	@echo 'make glzref     build the GLZ reference driver (glzref, glzref-asan) into build/; needs pixman'
	@echo 'make glz-probes, make glz-fuzz GLZREF=<glzref>   GLZ spec §8.3 checks against the reference'
	@echo 'make glz-codes  GLZ spec §8.5: tools/glz_decode.py against glz-py, ITERATIONS=$(ITERATIONS) SEED=$(SEED)'
	@echo 'make lz-probes, make lz-fuzz LZREF=<lzref>   LZ spec §7.3 checks against the reference'
	@echo 'make lz-codes   LZ spec §7.4: rejection codes, tools/lz_decode.py against cleanroom/lz/lz-py'
	@echo 'make enc-test   enc-py unit tests (cleanroom/encoders/enc-py; about 30 s)'
	@echo 'make enc-check  enc-py on every corpus: each stream decoded by the package decoder, the'
	@echo '                reference driver and the spec-side decoder, and compared with the'
	@echo '                reference encoder'"'"'s streams (a few minutes; faster on a big machine)'
	@echo 'make clean      remove build/ and every __pycache__'

all: verify test check pdf

# --- Spec PDF ---------------------------------------------------------------------------------

pdf: $(SPECS:%=$(BUILD)/%.pdf)

$(BUILD)/%.pdf: spec/%.md $(PDF_FILTER)
	@mkdir -p $(@D)
	pandoc $< $(PANDOC_FLAGS) --pdf-engine=$(PDF_ENGINE) -o $@
	@echo 'wrote $@'

tex: $(SPECS:%=$(BUILD)/%.tex)

$(BUILD)/%.tex: spec/%.md $(PDF_FILTER)
	@mkdir -p $(@D)
	pandoc $< $(PANDOC_FLAGS) --standalone -t latex -o $@
	@echo 'wrote $@'

# --- Checks -----------------------------------------------------------------------------------

test:
	@mkdir -p "$(TMP)"
	cd cleanroom/quic/quic-py && TMPDIR="$(TMP)" $(PYTHON) -B -m unittest discover -s tests
	@$(RM_PYCACHE)

check:
	@mkdir -p "$(TMP)"
	TMPDIR="$(TMP)" $(PY) tools/entropy_check.py corpus/quic $(TRACES)
	TMPDIR="$(TMP)" $(PY) tools/quic_decode.py check corpus/quic $(TRACES)
	cd cleanroom/quic && TMPDIR="$(TMP)" $(PY) quic-py/check_traces.py
	cd cleanroom/quic && TMPDIR="$(TMP)" $(PY) tools/quic_fuzz.py corpus corpus \
		--decoder "$(DECODER)"
	TMPDIR="$(TMP)" $(PY) tools/lz_decode.py check corpus/lz
	TMPDIR="$(TMP)" $(PY) tools/glz_decode.py check corpus/glz
	@$(RM_PYCACHE)

# The encoders written in the encoder clean room (cleanroom/encoders/README.md, "Checking the
# encoders"). enc-check runs each encoder on its whole corpus twice: decoded by the package's
# clean-room decoder and the reference driver, then by the spec-side decoder. Then it compares
# the streams of the first run with the reference encoder's (informative). Each run rewrites
# every kept stream, and a stream not written fails the run before the comparison.
enc-test:
	@mkdir -p "$(TMP)"
	cd $(ENC)/enc-py && TMPDIR="$(TMP)" $(PYTHON) -B -m unittest discover -s tests
	@$(RM_PYCACHE)

enc-check:
	@mkdir -p "$(TMP)"
	@set -e; for f in $(ENC_FORMATS); do \
		echo "== $$f: enc-py, decoded by the package decoder and the reference driver"; \
		(cd $(ENC) && TMPDIR="$(TMP)" $(PY) tools/enc_check.py $$f \
			--encoder "$(PY) enc-py/$${f}enc.py" --keep "$(TMP)/enc-keep-$$f"); \
	done
	@set -e; $(foreach f,$(ENC_FORMATS),echo "== $(f): enc-py, decoded by the spec-side decoder"; \
		(cd $(ENC) && TMPDIR="$(TMP)" $(PY) tools/enc_check.py $(f) --reference none \
			--encoder "$(PY) enc-py/$(f)enc.py" --decoder "$(PY) $(CURDIR)/$(ENC_SPEC_DECODER_$(f))");)
	@echo "== enc-py against the reference encoder's streams (informative)"
	@for f in $(ENC_FORMATS); do $(PY) tools/enc_compare.py $$f "$(TMP)/enc-keep-$$f" corpus/$$f; done
	@$(RM_PYCACHE)

lz-probes:
	@test -n "$(LZREF)" || { echo 'usage: make lz-probes LZREF=<lzref> (spec-lz §7.3; run it on a big machine)'; exit 2; }
	$(PY) tools/lz_fuzz.py probes corpus/lz "$(LZREF)"
	@$(RM_PYCACHE)

lz-fuzz:
	@test -n "$(LZREF)" || { echo 'usage: make lz-fuzz LZREF=<lzref> [ITERATIONS=] [SEED=]'; exit 2; }
	$(PY) tools/lz_fuzz.py fuzz corpus/lz "$(LZREF)" --iterations $(ITERATIONS) --seed $(SEED)
	@$(RM_PYCACHE)

# Spec-lz §7.4: no reference needed, but it decodes 351 013 streams twice; run it on a big machine.
lz-codes:
	$(PY) tools/lz_fuzz.py codes corpus/lz --decoder "$(PY) cleanroom/lz/lz-py/lzdec.py" --iterations $(ITERATIONS) --seed $(SEED)
	@$(RM_PYCACHE)

probes:
	@mkdir -p "$(TMP)" "$(CURDIR)/$(BUILD)/fuzz-out"
	cd cleanroom/quic && TMPDIR="$(TMP)" $(PY) tools/quic_fuzz.py probes corpus $(QUICREF) \
		--decoder "$(DECODER)" --save "$(CURDIR)/$(BUILD)/fuzz-out"
	@$(RM_PYCACHE)

fuzz:
	@mkdir -p "$(TMP)" "$(CURDIR)/$(BUILD)/fuzz-out"
	cd cleanroom/quic && TMPDIR="$(TMP)" $(PY) tools/quic_fuzz.py fuzz corpus $(QUICREF) \
		--iterations $(ITERATIONS) --seed $(SEED) --decoder "$(DECODER)" \
		--save "$(CURDIR)/$(BUILD)/fuzz-out"
	@$(RM_PYCACHE)

# --- Hashes -----------------------------------------------------------------------------------

paper: $(PAPER)

$(PAPER):
	@mkdir -p $(BUILD)/paper
	curl -fsSL -o $(BUILD)/paper/sfalic.pdf '$(PAPER_URL)'
	echo '$(PAPER_PDF_SHA256)  $(BUILD)/paper/sfalic.pdf' | $(SHA256) -c --quiet
	pdftotext -layout $(BUILD)/paper/sfalic.pdf $(BUILD)/paper/sfalic.txt
	@echo '$(PAPER_TXT_SHA256)  $(BUILD)/paper/sfalic.txt' | $(SHA256) -c --quiet || \
		{ echo 'the text differs from the pinned one: use pdftotext from Poppler 26.08.0'; exit 1; }
	@mkdir -p $(@D)
	cp $(BUILD)/paper/sfalic.txt $@

verify:
	@test -f $(PAPER) || { echo '$(PAPER) is not in the repository: run make paper first'; exit 1; }
	$(SHA256) -c --quiet SHA256SUMS
	cd cleanroom/quic && $(SHA256) -c --quiet SHA256SUMS
	cd cleanroom/lz && $(SHA256) -c --quiet SHA256SUMS
	cd cleanroom/glz && $(SHA256) -c --quiet SHA256SUMS
	cd cleanroom/encoders && $(SHA256) -c --quiet SHA256SUMS
	@echo "all files match SHA256SUMS and the clean-room packages' SHA256SUMS"

sums:
	@for pin in $(CLEANROOM_PINS); do p=$${pin%%:*}; h=$${pin#*:}; \
		(cd cleanroom/$$p && $(SHA256) -c --quiet SHA256SUMS) || \
			{ echo "cleanroom/$$p/ has changed: see README.md before regenerating"; exit 1; }; \
		test "$$($(SHA256) cleanroom/$$p/SHA256SUMS | cut -d ' ' -f 1)" = "$$h" || \
			{ echo "cleanroom/$$p/SHA256SUMS is not the list its decoder pins: see README.md"; exit 1; }; \
	done
	find $(HASHED) -type f ! -name .DS_Store ! -path '*/__pycache__/*' | LC_ALL=C sort \
		| xargs $(SHA256) > SHA256SUMS
	$(SHA256) -c --quiet SHA256SUMS
	@echo "SHA256SUMS lists $$(wc -l < SHA256SUMS | tr -d ' ') files"

# --- Builds -----------------------------------------------------------------------------------

tabrand: $(addprefix $(BUILD)/tabrand/,$(TABRAND_PROGS))

$(BUILD)/tabrand/%: research/tabrand/%.c
	@mkdir -p $(@D)
	$(CC) $(TABRAND_CFLAGS) -o $@ $<

# whscan must round floating point as Python does (research/tabrand/README.md).
$(BUILD)/tabrand/whscan: TABRAND_CFLAGS += -ffp-contract=off

reference:
	sh harness/build.sh "$(SPICE_COMMON)" $(BUILD)

lzref:
	sh harness/lz/build.sh "$(SPICE_COMMON)" $(BUILD)

glzref:
	sh harness/glz/build.sh $(BUILD)
	sh harness/glz/build.sh $(BUILD) asan

# Spec-glz §8.3: tools/glz_decode.py against glzref. Run them on a big machine.
glz-probes:
	@test -n "$(GLZREF)" || { echo 'usage: make glz-probes GLZREF=<glzref>'; exit 2; }
	$(PY) tools/glz_fuzz.py probes "$(GLZREF)" corpus/glz
	@$(RM_PYCACHE)

glz-fuzz:
	@test -n "$(GLZREF)" || { echo 'usage: make glz-fuzz GLZREF=<glzref> [ITERATIONS=] [SEED=]'; exit 2; }
	$(PY) tools/glz_fuzz.py fuzz "$(GLZREF)" corpus/glz $(ITERATIONS) --seed $(SEED)
	@$(RM_PYCACHE)

# Spec-glz §8.5: tools/glz_decode.py against glz-py on reordered sessions. Run it on a big machine.
glz-codes:
	$(PY) tools/glz_fuzz.py codes corpus/glz $(ITERATIONS) --seed $(SEED) \
		--decoder "$(PY) cleanroom/glz/glz-py/glzdec.py"
	@$(RM_PYCACHE)

clean:
	rm -rf $(BUILD)
	find . -name __pycache__ -type d -prune -exec rm -rf {} +

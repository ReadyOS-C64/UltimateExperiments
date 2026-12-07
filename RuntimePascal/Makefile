ACME ?= acme
PYTHON ?= python3
READYOS_BASE ?=
READYOS_STOCK_CACHE ?= 1
STANDALONE_STOCK_CACHE ?= 1
PUBLIC_ORDINAL_ABI ?= 0
PUBLIC_ORDINAL_NAMES ?= 0
RECORD_VALUE_SELECTORS ?= 0
SIGNED_RUNTIME_ORDINAL_LOCALS ?= 1
SIGNED_RUNTIME_ORDINAL_LOOPS ?= 0
SIGNED_RUNTIME_ORDINAL_NOMINAL ?= $(PUBLIC_ORDINAL_NAMES)
SIGNED_RUNTIME_ORDINAL_VAR ?= 0
export SIGNED_RUNTIME_ORDINAL_LOCALS
export SIGNED_RUNTIME_ORDINAL_LOOPS
export SIGNED_RUNTIME_ORDINAL_NOMINAL
export SIGNED_RUNTIME_ORDINAL_VAR

SOURCE := $(wildcard src/*.asm)
CODECS := tools/pack_boot.py tools/bootstrap_codec.py tools/phase_codec.py
STOCK := build_support/stock
RELEASE_BUILDER := $(STOCK)/public-record-abi/implicit-assembly-handoff
ORDINAL_STOCK := $(STOCK)/ordinal-types
RELEASE_PATH := tests:tools:$(STOCK)/routine-local-strings:$(STOCK)/public-record-abi:$(STOCK)/indexed-pointers:$(STOCK)/saved-function-result:$(ORDINAL_STOCK):$(RELEASE_BUILDER)
RELEASE_DIR := build/release
RELEASE_FLAGS := --graph-stock --graph-cache --graph-qualify --transient-run-providers \
	--indexed-run-checkout --indexed-native-binding --indexed-pointer-results --scalar-promotion \
	--named-string-constants --frame-record-spans --assembly-record-value-forwarding --record-result-abi \
	--string-value-run-loan --string-signature-preview --fixed-array-values --record-aggregate-stock \
	--ordinal-parse-stock --ordinal-guard-abi --fixed-array-run-stock --public-record-values
PUBLIC_ORDINAL_BUILD := $(filter 1,$(PUBLIC_ORDINAL_ABI) $(PUBLIC_ORDINAL_NAMES))
RELEASE_FLAGS += $(if $(PUBLIC_ORDINAL_BUILD),--public-ordinal-stock --public-ordinal-abi)
RELEASE_FLAGS += $(if $(filter 1,$(PUBLIC_ORDINAL_NAMES)),--public-ordinal-names)
RELEASE_FLAGS += $(if $(filter 1,$(RECORD_VALUE_SELECTORS)),--record-value-selectors)

.PHONY: all clean combined combined-disk release release-standalone release-readyos test-codec test-stock-cache test-release

all: build/runtimepascal.prg build/runtimepascal-readyos.prg

build/runtimepascal.prg: $(SOURCE) $(CODECS)
	mkdir -p build
	$(ACME) -f cbm --strict-segments -l build/runtimepascal.sym -o build/runtimepascal.raw.prg src/main.asm
	$(PYTHON) tools/pack_boot.py build/runtimepascal.raw.prg build/runtimepascal.sym $@

build/runtimepascal-readyos.prg: $(SOURCE) $(CODECS)
	mkdir -p build
	$(ACME) -Dhosted=1 -f cbm --strict-segments -l build/runtimepascal-readyos.sym -o build/runtimepascal-readyos.raw.prg src/main.asm
	$(PYTHON) tools/pack_boot.py build/runtimepascal-readyos.raw.prg build/runtimepascal-readyos.sym $@

combined:
	ACME="$(ACME)" $(PYTHON) tools/build_combined.py

combined-disk:
	ACME="$(ACME)" $(PYTHON) tools/build_combined.py --disk $(if $(READYOS_BASE),--readyos-base "$(READYOS_BASE)")

.PHONY: desktop-disk test-desktop test-editor
desktop-disk:
	ACME="$(ACME)" $(PYTHON) tools/build_combined.py --desktop --disk $(if $(READYOS_BASE),--readyos-base "$(READYOS_BASE)")

test-desktop: desktop-disk
	$(PYTHON) tests/desktop_vice.py
	$(PYTHON) tests/desktop_app_vice.py $(if $(READYOS_BASE),--readyos-base "$(READYOS_BASE)")
	$(PYTHON) tests/desktop_project_vice.py
	$(PYTHON) tests/desktop_pascal_project_vice.py $(if $(READYOS_BASE),--readyos-base "$(READYOS_BASE)")
	$(PYTHON) tests/desktop_reu_project_vice.py $(if $(READYOS_BASE),--readyos-base "$(READYOS_BASE)")
	$(PYTHON) tests/desktop_starloom_vice.py

test-editor: desktop-disk
	$(PYTHON) tests/editor_ide_vice.py
	$(PYTHON) tests/editor_ide_vice.py --host readyos
	$(PYTHON) tests/editor_ide_vice.py --host readyos --reu 1024

.PHONY: test-app-io test-app-export test-app-wide
test-app-io:
	$(PYTHON) tests/applib_vice.py $(if $(READYOS_BASE),--readyos-base "$(READYOS_BASE)")
	$(PYTHON) tests/appimage_export_vice.py
	$(PYTHON) tests/appimage_modules_vice.py
	$(PYTHON) tests/appimage_install_vice.py $(if $(READYOS_BASE),--readyos-base "$(READYOS_BASE)")

test-app-export: combined
	$(PYTHON) tests/appimage_pascal_vice.py $(if $(READYOS_BASE),--readyos-base "$(READYOS_BASE)")

test-app-wide: combined
	$(PYTHON) tests/wide_asm_vice.py $(if $(READYOS_BASE),--readyos-base "$(READYOS_BASE)")
	$(PYTHON) tests/wide_pascal_vice.py $(if $(READYOS_BASE),--readyos-base "$(READYOS_BASE)")

release-standalone: combined-disk
	PYTHONPATH="$(RELEASE_PATH)" ACME="$(ACME)" $(PYTHON) $(ORDINAL_STOCK)/ordinal_callable_qualifier_build.py \
		--native-callable-parse $(if $(PUBLIC_ORDINAL_BUILD),--public-ordinal-headers) \
		$(RELEASE_BUILDER)/build_experiment.py $(RELEASE_FLAGS) \
		--standalone --indexed-boot-mount --indexed-parse-mount --indexed-catalog-mount --indexed-emit-mount \
		--standalone-case-label-ranges --standalone-private-ordinals --standalone-private-record-values \
		--standalone-saved-results --standalone-named-index \
		$(if $(filter 1,$(STANDALONE_STOCK_CACHE)),--standalone-stock-cache) "$(RELEASE_DIR)/standalone"

release-readyos: combined-disk
	PYTHONPATH="$(RELEASE_PATH)" ACME="$(ACME)" $(PYTHON) $(ORDINAL_STOCK)/ordinal_callable_readyos_stock.py \
		--native-callable-parse --qualifier-refill $(if $(PUBLIC_ORDINAL_BUILD),--public-ordinal-headers) \
		$(RELEASE_BUILDER)/build_experiment.py $(RELEASE_FLAGS) \
		--indexed-owned-mount --indexed-bankless-mount --indexed-bankless-build --indexed-readyos-catalog \
		--indexed-readyos-emit --indexed-readyos-parse-cache --readyos-provider-prefix-return \
		--readyos-case-label-ranges --readyos-saved-results --readyos-private-ordinals --readyos-bankless-named-index \
		--readyos-private-record-values --readyos-macro-graph-spill \
		$(if $(filter 1,$(READYOS_STOCK_CACHE)),--readyos-stock-cache) "$(RELEASE_DIR)/readyos"

release: release-standalone release-readyos
	PYTHONPATH="$(RELEASE_PATH)" ACME="$(ACME)" $(PYTHON) $(RELEASE_BUILDER)/pack_signed_disk.py --fixed-array-run-stock \
		--record-aggregate-stock "$(RELEASE_DIR)/standalone" "$(RELEASE_DIR)/readyos" "$(RELEASE_DIR)/runtimepascal.d81"

test-codec:
	PYTHONPATH=tools $(PYTHON) tests/boot_codec.py

test-stock-cache:
	PYTHONPATH=tools ACME="$(ACME)" $(PYTHON) tests/stock_cache_vice.py

test-release:
	$(PYTHON) tests/editor_session_vice.py "$(RELEASE_DIR)" --profile standalone --profile backed --reu-kib 256
	$(PYTHON) tests/runtime_session_vice.py "$(RELEASE_DIR)" --profile standalone --profile backed --reu-kib 256

clean:
	rm -rf build

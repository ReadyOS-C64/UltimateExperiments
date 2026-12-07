PYTHON ?= python3
ACME ?= acme
C1541 ?= c1541
VICE ?= x64sc

.PHONY: all disk release test test-native run disk-run clean
all: disk
disk: build/cow64.d64
release: build/cow64-workshop.zip

build/target-%.bin: native/target.asm tape.asm console.asm native/c64_io.asm Makefile
	mkdir -p build
	$(ACME) -DDEVICE=$* -l build/target-$*.sym -o $@ $<

build/cow64.prg: native/compiler.asm build/target-0.bin build/target-1.bin Makefile
	$(ACME) -f cbm -l build/cow64.sym -o $@ $<

DISK_EXAMPLES = examples/one.moo examples/count.moo examples/echo.moo examples/border.moo \
	examples/key.moo examples/joy.moo examples/memory.moo examples/pasture.moo

build/cow64.d64: build/cow64.prg native/disk-readme.txt $(DISK_EXAMPLES) tools/workshop_disk.py Makefile
	tr '\n' '\r' < native/disk-readme.txt > build/start-here.seq
	$(C1541) -format 'cow64 workshop,mo' d64 $@.tmp.d64 \
		-write build/cow64.prg cow64 -write build/start-here.seq 'start here,s' \
		-write examples/one.moo one.moo,s -write examples/count.moo count.moo,s \
		-write examples/echo.moo echo.moo,s -write examples/border.moo border.moo,s \
		-write examples/key.moo key.moo,s -write examples/joy.moo joy.moo,s \
		-write examples/memory.moo memory.moo,s -write examples/pasture.moo pasture.moo,s
	VICE="$(VICE)" $(PYTHON) tools/workshop_disk.py $@.tmp.d64
	mv $@.tmp.d64 $@

build/pasture.prg: build/cow64.d64
	$(C1541) -attach $< -read pasture $@.tmp
	mv $@.tmp $@

build/cow64-workshop.zip: build/cow64.d64 build/cow64.prg build/pasture.prg examples/pasture.moo \
		release/README.txt release/pasture-hop.png Makefile
	mkdir -p build/package
	cp release/README.txt build/package/README.txt
	cp release/pasture-hop.png build/package/Pasture-Hop.png
	cp examples/pasture.moo build/package/Pasture-Hop.txt
	cp build/pasture.prg build/package/Pasture-Hop.prg
	cp build/cow64.prg build/package/Cow64.prg
	cp build/cow64.d64 build/package/Cow64.d64
	$(PYTHON) -m zipfile -c $@.tmp build/package/README.txt build/package/Pasture-Hop.txt \
		build/package/Pasture-Hop.prg build/package/Cow64.prg build/package/Cow64.d64 \
		build/package/Pasture-Hop.png
	mv $@.tmp $@

test: test-native

test-native: build/cow64.d64
	VICE="$(VICE)" C1541="$(C1541)" $(PYTHON) tests/native_vice_test.py

run: build/pasture.prg
	$(VICE) -autostartprgmode 1 -autostart $<

disk-run: build/cow64.d64
	$(VICE) -drive8type 1541 -autostart $<

clean:
	rm -rf build

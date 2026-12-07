# Build and release

[Runtime Pascal overview](index.md) · [Developer tour](guide.md)

## Pick a build

| Command | Outputs | Use |
| --- | --- | --- |
| `make` | `build/runtimepascal.prg` and `build/runtimepascal-readyos.prg` | Base assembly and boot packer development |
| `make combined` | Both combined PRGs and their symbols under `build/combined/` | Develop the common Pascal and native assembly features |
| `make -j2 release` | Signed PRGs, checked companion files and `build/release/runtimepascal.d81` | Reproduce the full feature set documented in the book |

Build on a host with GNU Make, ACME, Python 3.10 or newer, `patch`, and VICE's `c1541`. The packaged smoke tests also use VICE's `x64sc`. Build on the host to regenerate the compiler and its checked support programs. Edit, compile and run *user units* inside the C64 application.

The signed build applies assembler and packing changes to disposable host-specific source trees. The reviewed production build inputs live in `build_support/`. Each profile generates the canonical program and companions for that host, then the D81 packer assembles one disk. Here signed refers to checked stock seals and the typed object ABI. SHA-256 identifies the published downloads independently.

## Rebuild the signed disk

Supply the [ReadyOS Precog 0.5 D81](https://github.com/ReadyOS-C64/ReadyOs/blob/4902239d63f5713163ba990d8327b7450178eb92/Releases/0.5/precog-d81/readyos-v0.5-d81.d81) for the four launcher boot files. Pass its path explicitly, or place the disk at `local/readyos-v0.5-d81.d81` in the Runtime Pascal folder.

```sh
make -j2 release READYOS_BASE=/path/to/readyos-v0.5-d81.d81
make test-codec
make test-release
```

`make release` builds the diskless configuration from source. Use a 256 KiB or larger REU. Use at least 512 KiB for ReadyOS to make room for both the compiler work bank and stock mirror. `make test-release` uses copies of the D81 and runs standalone and ReadyOS at 256 KiB in PAL and NTSC. It exercises the editor and the A–D library session. The previously published D81s listed below have their original memory requirements.

```sh
make test-stock-cache
python3 tests/build_timing_vice.py --disk build/release/runtimepascal.d81 \
  --profile standalone --reu-kib 256 \
  --require-diskless --detach-disk --verify-reload
python3 tests/build_timing_vice.py --disk build/release/runtimepascal.d81 \
  --profile backed --reu-kib 512 \
  --require-diskless --detach-disk --verify-reload
```

To record the five live and cold-load screens on a fresh local run, use `python3 tests/runtime_session_vice.py --profile standalone --standard pal --screens build/session-screens`.

Start VICE with a 1581 at device 8 and attach the generated disk. The stable entry points are `LOAD"RPSTAND",8` then `RUN`, or `LOAD"PREBOOT",8` then `RUN` for ReadyOS. See the [setup sheet](guide.md#boot-and-find-your-bearings) for REU profiles.

### Stage two macro libraries

After `make release`, you can use the two built launchers to make a second D81 with different `.mlib` inputs. This example takes `SCAN.MAC` from the signed disk and keeps the original `SAMPLE.MAC` exercise. Supply both names explicitly when using `--macro-library`.

```sh
c1541 -attach build/release/runtimepascal.d81 -read 'scan.mac,s' build/scan.mac
rp_stock=build_support/stock
rp_packer="$rp_stock/public-record-abi/implicit-assembly-handoff"
PYTHONPATH="tests:tools:$rp_stock/routine-local-strings:$rp_stock/public-record-abi:$rp_stock/indexed-pointers:$rp_stock/saved-function-result:$rp_stock/ordinal-types:$rp_packer" \
  python3 "$rp_packer/pack_signed_disk.py" --fixed-array-run-stock --record-aggregate-stock \
    --macro-library 'SAMPLE.MAC=examples/sample.mac' \
    --macro-library 'SCAN.MAC=build/scan.mac' \
    build/release/standalone build/release/readyos build/two-macros.d81
```

Boot `build/two-macros.d81` as a fresh session to admit the two libraries into REU. [Run the `SCAN.MAC` exercise](reference/disk-examples.md#read-the-macro-used-by-the-typed-call-scanner)

### Compile the handbook's listings

Run these checks from the Runtime Pascal project directory after building the signed disk.

```sh
python3 tools/audit_handbook.py
python3 tests/handbook_examples_vice.py build/release --profile standalone
python3 tests/handbook_examples_vice.py build/release --profile backed --reu-kib 256
python3 tests/workshop_vice.py build/release --profile backed --reu-kib 256
```

The first check compares the indexes with the source tables and demo disk directory. It checks provider signatures, follows each filename entry to its example, and verifies the chapter order. The listing replay reads complete Pascal and Assembly units from the handbook itself, transfers them to disposable D81 copies, and uses F2, F1, and Run to check the stated results and errors. It also checks that each complete listing has a replay. The separate workshop replay follows the report through a source-free compact preset load, native replacement, live grid updates, and a Heap transfer between private Buffers.

The emulator picks a disk and symbol map from the same build directory. Use `--disk` to point to a different D81 only when its compiler matches the symbols. The `bankless` profile applies to the original matching ReadyOS build at 128 KiB. Use `--standard ntsc` for an NTSC replay. [Listing replay](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/tests/handbook_examples_vice.py) · [Verification by feature](verification.md)

### Verify qualified Record pointer calls

The signed packer's extended `--verify` workflow compiles `FIELDASM.PAS` after `FIELDOWN.PAS`, calls it from Pascal, and replaces the Assembly provider while the caller stays registered. `FIELDASM.PAS` imports a qualified Record type and defines a pointer alias for its parameter. The corrected source build passed the full sequence on backed ReadyOS, including `CHILDPRE.PAS` returning `$6940` with the field DLLs still registered. A fresh three-unit child session on that build gives `$06` for `CHILDPRE.PAS`. Focused VICE tests also passed qualified lookup, live field replacement, F6 restoration, and ReadyOS resume on the 256 KiB stock-only profile. Build and Run after input staging used the detached drive and IEC checks. The previously published disks reach `ERROR $02 0058` when ReadyOS builds `FIELDASM.PAS`. [Versioned fixture outcomes](reference/disk-examples.md#what-runs-on-the-module-session-disk) · [Extended verifier and fixture entry points](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/build_support/stock/public-record-abi/implicit-assembly-handoff/pack_signed_disk.py)

## Release disks

| Disk | Contents | SHA-256 |
| --- | --- | --- |
| [Clean signed D81](../downloads/runtimepascal.d81) | Both launchers, compiler stock, Pascal and assembly examples | `75ee01091e49c24ee0ac9f7eea68138b68772def8450d8ec39c4d869a4b5b137` |
| [Module session D81](../downloads/runtimepascal-module-session.d81) | Clean signed disk plus five saved DLLs for the live and cold-load lab | `ebb227266c8bfae20ec7c548c8e1de19d75a1d6d8a96bdcdbeac8bbfc145f5da` |

The demo saves `A.RPD`, `B.RPD`, `C.RPD`, `D.RPD`, and `CHECKD.RPD`. In a clean session, Ctrl-L on `CHECKD.RPD` resolves the graph, and F3 displays `$42`. `D.RPD` contains the compatible replacement and `D.PAS` contains the original source. Follow the [live guide](guide.md#build-against-libraries-already-in-memory) to recreate both results yourself.

The releases were exercised in PAL and NTSC VICE on standalone, ReadyOS at 128 KiB, and ReadyOS at 1 MiB. The two hosted profiles ran the standalone-built demo DLLs after a fresh boot. Keep any separate production deployment within the [documented memory and ABI limits](architecture/README.md).

The boot subset is redistributed under the [ReadyOS MIT notice](third_party/ReadyOS.txt). Build output, local disk copies, user configuration, and emulator run output belong under ignored build or local paths. `make clean` removes `build/`.

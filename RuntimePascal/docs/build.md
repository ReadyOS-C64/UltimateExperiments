# Build and release

[Runtime Pascal overview](../README.md) · [Developer tour](guide.md)

## Pick a build

| Command | Outputs | Use |
| --- | --- | --- |
| `make` | `build/runtimepascal.prg` and `build/runtimepascal-readyos.prg` | Base assembly and boot packer development |
| `make combined` | Both combined PRGs and their symbols under `build/combined/` | Develop the common Pascal and native assembly features |
| `make desktop-disk` | `build/desktop/runtimepascal.d81` and its menu, editor, and app exporter overlays | Try the Desktop preview on standalone and ReadyOS |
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

`make test-release` uses copies of the built disk. Its PAL and NTSC runs cover the editor and the A–D library session through standalone and both ReadyOS memory profiles. It expects the `build/release/` outputs from `make release`, including symbol files for the emulator monitor. The two suites are also directly runnable as `python3 tests/editor_session_vice.py build/release` and `python3 tests/runtime_session_vice.py build/release`.

To record the five live and cold-load screens on a fresh local run, use `python3 tests/runtime_session_vice.py --profile standalone --standard pal --screens build/session-screens`.

Start VICE with a 1581 at device 8 and attach the generated disk. The stable entry points are `LOAD"RPSTAND",8` then `RUN`, or `LOAD"PREBOOT",8` then `RUN` for ReadyOS. See the [setup sheet](guide.md#boot-and-find-your-bearings) for REU profiles.

## Build the Desktop preview

Use the same Precog D81 for the preview. The packaged disk keeps the menu,
highlighted editor, application exporter, and project compiler on disk as loadable overlays.

```sh
make desktop-disk READYOS_BASE=/path/to/readyos-v0.5-d81.d81
make test-desktop test-editor READYOS_BASE=/path/to/readyos-v0.5-d81.d81
```

Boot `RPSTAND` or `PREBOOT` from device 8. Press Ctrl-E for the editor and
Ctrl-A for the menu. The pull-down opens over the highlighted code when
invoked from the editor. The preview needs access to the mounted disk to
load its overlays. [Desktop preview D81](../releases/runtimepascal-desktop-preview.d81)

The disk includes `LARGE.RPA`, which builds a 40 KiB main and 4 KiB helper,
and `REUDEMO.RPA`, which shows Assembly and Pascal using `@REU`. File Open
and Save As browse source and project files. From the Build menu, J exports
a BASIC PRG and H exports a ReadyOS PRG. Use S in ReadyOS to create or replace
an in-memory launcher slot. [Project file format](../appimage/README.md#build-a-project-from-the-desktop)

## Release disks

| Disk | Contents | SHA-256 |
| --- | --- | --- |
| [Clean signed D81](../releases/runtimepascal.d81) | Both launchers, compiler stock, Pascal and assembly examples | `75ee01091e49c24ee0ac9f7eea68138b68772def8450d8ec39c4d869a4b5b137` |
| [Module session D81](../releases/module-session.d81) | Clean signed disk plus five saved DLLs for the live and cold-load lab | `ebb227266c8bfae20ec7c548c8e1de19d75a1d6d8a96bdcdbeac8bbfc145f5da` |
| [Desktop preview D81](../releases/runtimepascal-desktop-preview.d81) | Both boot paths, desktop menu, file dialogs, highlighted editor, and project compiler | `f05c71dd7221d644cb4ca66c387ccc15828317f7fef3def25bac450506d35010` |

The demo saves `A.RPD`, `B.RPD`, `C.RPD`, `D.RPD`, and `CHECKD.RPD`. In a clean session, Ctrl-L on `CHECKD.RPD` resolves the graph, and F3 displays `$42`. `D.RPD` contains the compatible replacement and `D.PAS` contains the original source. Follow the [live guide](guide.md#build-against-libraries-already-in-memory) to recreate both results yourself.

The releases were exercised in PAL and NTSC VICE on standalone, ReadyOS at 128 KiB, and ReadyOS at 1 MiB. The two hosted profiles ran the standalone-built demo DLLs after a fresh boot. Keep any separate production deployment within the [documented memory and ABI limits](architecture/README.md).

The boot subset is redistributed under the [ReadyOS MIT notice](../third_party/ReadyOS.txt). Build output, local disk copies, user configuration, and emulator run output belong under ignored build or local paths. `make clean` removes `build/`.

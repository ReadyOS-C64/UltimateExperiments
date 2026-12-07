# COW64

COW64 runs on the Commodore 64 and compiles Sean Heber’s COW language to native 6510 code. It reads `.MOO` source from drive 8 and saves a standalone PRG. The workshop includes **Pasture Hop**, a one-button game written in the original COW instructions, plus small examples for console and hardware I/O. [Original COW language reference](https://bigzaphod.github.io/COW/)

## Downloads

- [Workshop ZIP](../downloads/cow64-workshop.zip) with the D64, both PRGs, the game source, a quick README, and the VICE screenshot.
- [Workshop D64](../downloads/cow64.d64) with the compiler, Pasture Hop, and seven example programs.
- [Compiler PRG](../downloads/cow64.prg) and [Pasture Hop PRG](../downloads/pasture.prg) for direct loading.

## Compile on the C64

Mount `cow64.d64` on drive 8. On the C64 or in VICE, type the following.

```basic
LOAD"COW64",8,1
RUN
```

1. At `SOURCE .MOO`, enter `ONE.MOO`.
2. At `OUTPUT PRG NAME`, enter a new filename such as `MY ONE`.
3. Press **Y** to load and run the saved program. Press **N** or **Return** to keep the PRG and return to the source prompt.

The program prints `1`. The compiler uses drive 8 for both input and output and reports drive, loop, and capacity errors on screen.

## Guides

- [Compiler and COW language reference](compiler.md) explains the twelve instructions, the tape, source file format, and diagnostics.
- [C64 runtime guide](runtime.md) covers console I/O, PETSCII, VIC-II colors, raster timing, keyboard, joystick, memory access, and how Pasture Hop uses these operations.
- [Play or build Pasture Hop](pasture-hop.md) has the screenshot, controls, and source.

## Build and test

From `COW64/`, use Python 3.10+, ACME, and VICE’s `c1541` and `x64sc`.

```sh
make release
make test
```

ACME assembles the native compiler. VICE boots it from a D64 and uses it to compile `PASTURE.MOO` into the disk’s `PASTURE` PRG. The ZIP contains that same PRG. `make disk-run` boots the workshop in VICE. `make run` opens the game PRG directly.

The test runs the compiler through an emulated 1541 and checks compilation, saving, loading, diagnostics, the C64 I/O examples, and gameplay. [Native compiler source](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/COW64/native/compiler.asm)

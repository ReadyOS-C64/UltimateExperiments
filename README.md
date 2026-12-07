# Ultimate Experiments

[GitHub repository](https://github.com/ReadyOS-C64/UltimateExperiments) · [Documentation website](https://readyos-c64.github.io/UltimateExperiments/)

Outside ReadyOS—and sometimes before ReadyOS—we do random experiments for the Commodore 64 Ultimate. Some may grow or pivot into supported projects. Others are one-offs, prototypes, or throwaways. This repository keeps those experiments together without promising a finished product or a ReadyOS integration.

## ReadyFS

ReadyFS aims to provide a full set of command-line tools and a coherent way to work with Ultimate DOS drives, mounted disk images or real C64 drives, SOFTIEC, and SD2IEC. That includes mounting disk images and accessing disk images on the Ultimate **without mounting them**, as if they were folders.

[Project README](ReadyFS/README.md) · [Illustrated user guide](ReadyFS/docs/READYFS_USER_GUIDE.md) · [Online guides and downloads](https://readyos-c64.github.io/UltimateExperiments/readyfs/index.html)

## DOS64 Ultimate

An 8088 PC/XT emulator written in 6502/6510 assembly for a C64 Ultimate at 64 MHz, with 640 KiB of guest RAM backed by REU. It boots genuine DOS 3.3 and demonstrates 40/80-column text, GW-BASIC and original Turbo Pascal. **Development preview:** 2 MiB native installation passes; 20 MiB native creation and final disk-management qualification remain open.

[Project README](8088DOS64ultimate/README.md) · [Install](8088DOS64ultimate/docs/INSTALL.md) · [Build](8088DOS64ultimate/docs/BUILD.md) · [Online guides and downloads](https://readyos-c64.github.io/UltimateExperiments/dos64/index.html)

## ReuSQL64

A SQL-like database engine that keeps its database in a 512 KB–16 MB REU, with transactions, explicit indexes, joins, aggregates and an interactive shell. It explores how much useful database work can fit into a C64 with expanded memory.

[Project README](ReuSQL64/README.md) · [SQL reference](ReuSQL64/docs/sql-language.md) · [Online guides and downloads](https://readyos-c64.github.io/UltimateExperiments/reusql/index.html)

## C77 Cyberpunk 77

A reconstructed dual-bank character ROM, a Cyberpunk palette, and clean/CRT galleries of ReadyOS screens. The experiment compares text rendering and presentation across the loader and applications.

[Project README](C77Cyberpunk77/README.md) · [Clean gallery](C77Cyberpunk77/screenshots/c77-cyberpunk-77-charrom/README.md) · [Online galleries](https://readyos-c64.github.io/UltimateExperiments/c77/index.html)

## Runtime Pascal

A C64-native Pascal and 6510 assembler compiler, source editor, and live DLL runtime. Build and replace a library from the editor while its callers stay registered. REU-backed overlays share CPU RAM across editing, compiling, file operations, and execution. The demo disk boots standalone or ReadyOS and includes a saved five-DLL dependency graph.

[Project README](RuntimePascal/README.md) · [Tutorial book](RuntimePascal/docs/tutorial/README.md) · [Language and editor reference](RuntimePascal/docs/reference/README.md) · [C64 language benchmark](RuntimePascal/benchmarks/moddouble/README.md) · [Online guides and downloads](https://readyos-c64.github.io/UltimateExperiments/runtimepascal/index.html)

## C64 LLM

The Ultimate and REU editions run Tiny 2.1, C64PROGINFO, and English-to-Japanese translation in native 6502/6510 assembly. The BASIC Edition runs the C64PROGINFO model in interpreted Commodore BASIC V2.

- **Ultimate Edition** for a 64 MHz C64 Ultimate with a 16 MB REU. The PRG automatically loads the selected model from USB through Ultimate DOS. [Ultimate ZIP and setup](Tiny21/docs/DOWNLOAD.md#ultimate-edition-setup)
- **REU Edition** for VICE or a C64 with a compatible REU of at least 1 MiB. You attach or restore the supplied model image into REU yourself. [REU ZIP and setup](Tiny21/docs/REU.md)
- **BASIC Edition** for a C64 Ultimate, VICE, or a C64 with at least 4 MiB of compatible REU memory. Load the C64PROGINFO image before running the BASIC console. [BASIC ZIP](Tiny21/releases/Tiny21-v0.8-BASIC.zip) · [Setup](Tiny21/basic/README.md)

[Project README](Tiny21/README.md) · [Technical details](Tiny21/docs/TECHNICAL.md) · [Download and setup](Tiny21/docs/DOWNLOAD.md) · [Japanese translation demo and examples](Tiny21/README.md#try-english-to-japanese)

## COW64

A native C64 compiler for COW on a D64 workshop disk, with Pasture Hop, a one-button jumper with a two-layer cow sprite and a hardware-scrolled PETSCII pasture.

[Project README](COW64/README.md) · [Workshop ZIP](COW64/release/cow64-workshop.zip) · [Compiler and runtime guides](https://readyos-c64.github.io/UltimateExperiments/cow64/index.html)

## Documentation and repository

[DOCS/index.html](DOCS/index.html) is the static documentation site, with Markdown and HTML editions, screenshots, command references, walkthroughs and the main disk downloads on each experiment's child pages. See [publishing instructions](DOCS/README.md) to build or maintain it.

The experiments share this Git repository, while their Makefiles, documentation and build rules remain independent. Firmware references, external demo websites, `.repoql`, internal working records, logs and generated builds remain local and ignored. The main ReadyFS and ReuSQL64 D81s are committed; their project READMEs explain how to use them.

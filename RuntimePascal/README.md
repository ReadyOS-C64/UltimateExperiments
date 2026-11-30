# Runtime Pascal

Runtime Pascal is an editor, native Pascal and 6510 assembler compiler, and live DLL runtime for the Commodore 64. The C64 performs the compile and link. Load both frontends on the same disk and call between them through the same ABI. Build a library, publish a caller, then edit and rebuild the library while the caller stays registered.

**Start with the demo disk.** Attach it as drive 8 and enable a 128 KiB REU for standalone. From BASIC, `LOAD"RPSTAND",8` then `RUN`. Use Ctrl-L to load `CHECKD.RPD` and press F3 for `$42`. The runtime resolves the other four DLLs from disk. Use the editor to rebuild `D.PAS` and see the existing caller return `$40`. The same disk boots ReadyOS via `PREBOOT`.

[Demo D81 with saved DLLs](releases/module-session.d81) · [Clean signed D81](releases/runtimepascal.d81) · [Boot and live DLL guide](docs/guide.md)

## Find your route

| What you want to do | Where to go |
| --- | --- |
| Boot the disk, edit a source, and replace a running library | [Developer overview](docs/guide.md) |
| Learn by building a Pascal application and mixing in 6510 assembly | [Tutorial book](docs/tutorial/README.md) |
| Look up a language rule, directive, key, or error | [Reference](docs/reference/README.md) |
| Trace a call through the ABI, allocator, or REU | [Architecture and ABI](docs/architecture/README.md) |
| Compare first Build, rebuild, and repeated DLL call timings | [Measured performance](docs/architecture/timing.md) |
| See actual edit, build, error, run, and disk-load screens | [Gallery](docs/gallery.md) |
| Build the PRGs and signed D81 from the repository | [Build and release](docs/build.md) |

## What fits

Edit, Parse, Emit, Run, and Disk reuse CPU workspace at command boundaries. The runtime parks source and other live data when an overlay needs their pages. It keeps canonical DLL data in REU and restores linked code into available RAM on demand. The editor keeps its source, caret, and search state across ordinary commands and ReadyOS resume.

| Resource | Standalone or backed ReadyOS | Bankless ReadyOS |
| --- | ---: | ---: |
| Source buffer | 5,375 bytes | 2,303 bytes |
| Eligible Run placement RAM | 11,776 bytes | 6,656 bytes |
| Published DLL slots | 8 | 8 |
| Maximum compiled payload per DLL | 511 bytes | 511 bytes |

The eight-DLL capacity example has 176 source lines across its units. Source limits, native payload sizes, and available REU extension slots are separate constraints. Supported Pascal includes byte and word arithmetic, Boolean control flow, fixed arrays, bounded PETSCII strings, typed pointers, Records, private enums and subranges, and typed routine calls. Public ordinal parameters and results are deferred. The [reference](docs/reference/README.md) gives the exact supported forms.

The packaged editor and library workflows passed in PAL and NTSC VICE on standalone and both ReadyOS backing modes. The demo DLLs built on standalone also loaded on both ReadyOS profiles. Release disks include four ReadyOS Precog boot files. Their copyright and MIT terms are in the [ReadyOS notice](third_party/ReadyOS.txt).

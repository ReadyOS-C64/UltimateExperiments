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

## Desktop preview

Mount the [Desktop preview D81](releases/runtimepascal-desktop-preview.d81)
as drive 8. Boot `RPSTAND` for standalone or `PREBOOT` for ReadyOS.
Ctrl-A opens the top-row menu from the shell or over the highlighted source.
Escape closes it and returns to the same editor view. The pull-downs and file
dialogs use the ReadyOS PETSCII borders. Press **F**, then **O** for Open or
**A** for Save As. Use the filename field or press F1 to browse `.PAS`,
`.ASM`, and `.RPA` files on the active disk. Move with the cursor keys
and press Return to put the selected name into the field. Press Return
again to confirm or RUN/STOP to cancel. The original shell hotkeys remain
available.

Ctrl-E opens the highlighted Pascal and Assembly editor. Cursor keys move
through the 40-column wrapped source. Ctrl-H and Ctrl-J move a page at a
time. Within a page, ordinary movement updates the caret and offset, a
one-row scroll recolors only the new row, and an edit repaints until the
following rows have matching wraps and syntax state again.

Keep the desktop disk mounted so the preview can load its menu and editor
overlays. Run `make test-desktop` for the packaged keyboard and file checks
or `make test-editor` for the editor's refresh and highlighting tests in VICE.

To export an independent app, build a unit with a parameterless `Main`,
open the **Build** menu, and choose **P** for a BASIC PRG or **R** for a
ReadyOS PRG. The exporter uses the selected compiled unit. Optional
`Resume` and `Suspend` exports give a ReadyOS app lifecycle callbacks.
The current menu commands accept self-contained legacy units and work
with the same 128 KiB REU as the desktop.

In ReadyOS, choose **I** in the Build menu to install the selected unit.
Enter a new launcher name or use an existing name to replace that version.
Installation needs a spare snapshot bank and lasts for the current
ReadyOS session. The new version starts at `Main` on its first launch.

For a multi-module app, choose **J** for BASIC, **H** for ReadyOS, or **S**
to install in a ReadyOS slot. Select a `.RPA` project listing Assembly or
Pascal files, then enter the output filename or slot name. The included
`LARGE.RPA` builds a 40 KiB main and a 4 KiB helper. `REUDEMO.RPA` shows
Assembly and Pascal using app-owned REU storage through `@REU`. Projects
need a free 64 KiB REU bank during the build and preserve unsaved editor text.
[Project format and supported Pascal features](appimage/README.md#build-a-project-from-the-desktop)

`STARLOOM.RPA` is a ReadyOS graphics example. Its Pascal entry leases
one 64 KiB REU bank and generates an 8,000-byte, two-colour bitmap in
320-byte strips and draws the counters. The Assembly module animates the
top border through a raster IRQ and supplies the machine-call shims. Its
parameterized macros demonstrate nested calls, assertions and repeats.
Ctrl-B runs the suspend hook,
returns to the launcher in text mode, and keeps the leased bank available.
Select Star Loom again to restore the cached picture and update the counters.
Build on compiler-backed ReadyOS. In the desktop Build menu use **H** to
export or **S** to install as `STARLOOM`.

## Independent C64 applications

The [native application library](applib/README.md) provides assembly
entry and suspend/resume callbacks, standalone REU detection, and
ReadyOS-owned REU allocations. `make test-app-io` exercises the app
library, [16-bit module placement and PRG output](appimage/README.md),
and ReadyOS slot replacement in VICE.
`make test-app-export` builds a self-contained Pascal DLL on the C64
and exports its parameterless `Main` to BASIC and ReadyOS PRGs.
`make test-app-wide` verifies native Assembly emission, linking, BASIC
launch without REU, and ReadyOS launch and resume at both the 44 KiB
and eight-module sizes.

# Native application images

The ACME routines in this directory build PRG files and publish app snapshots
from native C64 code. Their input is a linked image beginning at CPU address
`$1000`, staged at a caller-owned offset in one physical REU bank. The payload
can occupy `$1000–$C5FF` in full, a maximum of 46,592 bytes. Keep the ReadyOS
shim at `$C600` outside the image.

## Place and relocate wide modules

Include [rp_wide_link.asm](rp_wide_link.asm) with the image writer. Pass the
physical bank returned by the ownership API to `rp_wide_reset`. Set the
little-endian `rp_wide_length` for each module and call `rp_wide_add`.
With carry clear, A is its slot and `rp_wide_offset` is its REU destination.
Stage the module bytes at that offset. Its CPU base is
`$1000 + rp_wide_offset`.

Set `rp_wide_operand` to the offset of a two-byte address within the source
module and `rp_wide_symbol` to the destination byte's offset within the target
module. Call `rp_wide_relocate` with the source slot in X and the target slot
in Y. It checks both 16-bit ranges before patching REU. Use the complete
`rp_wide_size` as `rp_image_size`. This linker currently takes staged native
sections from its caller.

## Assemble wide source on the C64

Include [rp_wide_asm.asm](rp_wide_asm.asm) with the linked compiler symbols,
the image writer, and the wide linker. Initialize the owned REU bank with
`rp_wide_reset`. Set the host's source buffer and `edit_length`, then call
`rp_wide_assemble` to add one raw Assembly module. It assembles in two
passes, resolves local labels and branches, and streams output to REU in
256-byte pages. `.byte`, `.word`, and `.fill count,value` are supported.
The regular Runtime Pascal macro prepass handles macro definitions, nested
invocations and control directives in raw project modules. Modules that
use macros share the usual 4,096-byte expanded source limit. See
[Star Loom's raster module](../examples/apps/loombar.asm) for an example.
The image ends below `$C600` and modules are placed on page boundaries.
An error leaves the previous modules registered.

[rp_wide_source.asm](rp_wide_source.asm) provides `rp_wide_load_source`
for reading a module SEQ file from the active IEC drive. Set the filename
and drive fields used by the image writer. A successful read normalizes
line endings and tabs and sets `edit_length`. A read error after opening
the input clears the temporary source buffer. Save the editor source first
if it must remain open after a project build.

Use `.module Name` to identify a module and `.export Label` to make a
local label visible to other modules. Names are case-insensitive and
have up to eight characters. Use `JSR Name.Label` or `.word Name.Label`
for an address. `<Name.Label` and `>Name.Label` select the address bytes.
Each module can export 32 labels and a project can contain 128 external
references. Call `rp_wide_bind_named` after assembling every module. An
unresolved name returns `rp_wide_err_symbol` and leaves staged operands
intact. `rp_wide_query_module` and `rp_wide_query_symbol` hold the missing
name. The symbol tables use the tail of the owned REU bank.

## Link a wide application

Include [rp_wide_app.asm](rp_wide_app.asm) and call `rp_wide_begin_app`
with the owned bank instead of `rp_wide_reset`. This reserves a 256-byte
launch page and leaves all eight module slots available. Export `Main`
from the first module. ReadyOS also recognizes optional `Resume` and
`Suspend` exports in that module. The entry points take no arguments.

After assembling the modules, call `rp_wide_prepare_app` with
`rp_image_standalone` or `rp_image_readyos`. It resolves the named
references, writes the launch page into REU, and sets the image fields
for `rp_image_save`. A ReadyOS application can call `$10F0` to run its
suspend hook and return to the launcher. Under BASIC the same call
returns with carry set. BASIC ROM is banked out during `Main` so code
in `$A000–$BFFF` is accessible. The original memory map is restored on
return to BASIC.

`make test-app-wide` reads the module sources from disk and assembles a
40 KiB main plus a 4 KiB module and an eight-module 32 KiB app on the C64.
It checks the emitted bytes,
writes both PRG formats through IEC, and runs each BASIC build without an
REU. It also checks cold launch, suspend, and warm resume with retained
state in the ReadyOS launcher.

## Build a project from the desktop

A `.RPA` project is a SEQ text file containing one through eight source
filenames, one per line, on the same disk. Empty lines are allowed. Use
`.PAS` for Pascal units and `.ASM` for raw Assembly modules. The first
module supplies a parameterless `Main` and optional `Resume` and `Suspend`
callbacks. An Assembly entry names these with `.export`. A Pascal entry
declares them in the unit interface. [Example project](../examples/apps/large.rpa)

File Open and Save As browse `.PAS`, `.ASM`, and `.RPA` files. To build raw
Assembly modules, list their saved filenames in the manifest and use a
Project build command.

In the Build menu, use **J** to export a BASIC PRG, **H** to export a
ReadyOS PRG, or **S** to install into the ReadyOS launcher. F1 browses `.RPA`
files in the first dialog. Enter the output filename or launcher name in
the second. An existing launcher name selects the same slot. Project builds
read the saved module files and restore the editor buffer, caret, and diagnostics.

Standalone needs at least 256 KiB of REU for the compiler and project
staging. ReadyOS needs a free bank for project staging and another free
bank when installing an app snapshot. Build and installation release the
temporary project bank on return.

Add an `@REU` line to the manifest to include the app-owned REU library.
The library appears as `AppReu` and leaves all eight source slots available.
The export target selects the BASIC or ReadyOS implementation. Programs can
then run independently and keep a ReadyOS lease across suspend and resume.
The library occupies 816 bytes in a BASIC image or 1,275 bytes in a ReadyOS
image. [Mixed Assembly and Pascal example](../examples/apps/reudemo.rpa)

Assembly uses `AppReu.Init`, `Claim`, `Bank`, `Release`, `Fetch`, and `Stash`
with the register and carry conventions in the app library. Set the three
words at `AppReu.Addr`, `AppReu.Offset`, and `AppReu.Length` before a transfer.
`AppReu.TailGet` and `AppReu.TailPut` use the ReadyOS snapshot tail and return
error 2 in a BASIC build. [REU API](../applib/README.md)

Pascal can call the same library through explicit declarations.

```pascal
function Init: byte; external AppReu.Init;
function Acquire(Slot: word): word; external AppReu.Acquire;
function Drop(Slot: word): word; external AppReu.Drop;
function GetByte(Slot, Offset: word): word; external AppReu.GetByte;
function PutByte(Slot, Offset, Value: word): word; external AppReu.PutByte;
```

`Init` returns zero on success or an REU error code. Call it on cold start
and on ReadyOS resume. The other Pascal functions return a physical bank,
a byte, or zero on success, according to the operation. On failure they
return `$0100` plus the REU error code. `PutByte` accepts values through `$FF`.

## Emit a wide Pascal unit

[rp_wide_pascal.asm](rp_wide_pascal.asm) can emit an already parsed Pascal
unit directly into the wide linker. Include `rp_wide_names.asm` with it.
Its first pass computes body entry
addresses. Its second writes code pages, resolves local calls and branches,
and appends private scalar storage with its initial values. Parameterless
byte, word, and procedure exports can serve as app entry points. Linking
requires an owned REU bank. The generated app can run without one.

Pascal can call routines in any module in the project with an explicit
declaration such as `function Plus(A: word; B: byte): word; external Math.Plus;`.
Targets may appear before or after the caller in the manifest. The linker
checks Pascal callers and exports for matching scalar parameter and result
types before patching calls. Raw Assembly can reference Pascal exports by
qualified name. A raw `.export` label has no type information, so an
Assembly routine and its callers must follow the same calling convention.

Runtime multiplication, `div`, `mod`, and scalar routine-local variables
use one shared 212-byte helper block in the first module that needs it.
The block uses eight bytes of the launch page for scratch and error
status. For Assembly callers, `$10F3` records the first runtime error
until cleared. Division by zero records `$10` and returns zero. A stack
guard failure records `$18` and returns from the guarded routine. The
app can read or clear the status byte. Other provider relocations report
`rp_wide_pascal_err_provider` during compilation. The desktop loads the
Pascal worker on demand and restores the ordinary compiler's workspace.

`make test-app-wide` compiles a 6,400-byte Pascal app through the paged
parser on the C64. It checks both PRGs, BASIC execution without REU,
and ReadyOS suspend and resume with retained scalar state. It also runs
an ordinary Pascal DLL build after the wide build.
`make test-desktop` also builds and boots a mixed project on both hosts.
It checks Pascal-to-Pascal and Pascal-to-Assembly calls, rejects a wrong
parameter type and a parameterized `Main`, and rebuilds a DLL after export.
It verifies arithmetic and local variables in independently launched PRGs
and checks that two modules call the same stack guard.

## Save a linked image

Define `rp_image_buffer` as a free 256-byte CPU span visible with KERNAL and
I/O mapped. Include [rp_appimage.asm](rp_appimage.asm), set `rp_image_bank`,
`rp_image_offset`, and `rp_image_size`, then fill `rp_image_name`,
`rp_image_name_length`, and `rp_image_drive`. Select one of the formats in
`rp_image_format` and call `rp_image_save`.

- `rp_image_standalone` adds a BASIC `SYS4096` line at `$0801`.
- `rp_image_readyos` emits a PRG that loads and enters at `$1000`. Use
  [the ReadyOS entry macro](../applib/rp_app.inc) there if the app supports
  launcher suspend and resume.

Carry clear and A zero indicate success. Carry set returns one of the errors
defined beside the routines. A filename already on disk gives
`rp_image_err_exists`. Close other IEC channels before calling this routine,
which uses logical channels 14 and 15 and the caller's default memory map.

## Install a ReadyOS snapshot

Include [rp_install_readyos.asm](rp_install_readyos.asm) alongside
`rp_appimage.asm`. In a running Precog 0.5 app, claim an output staging bank
through the [app-owned REU API](../applib/rp_reu.asm) and stage the linked
hosted image there. Call `rp_image_install` with an existing launcher token
in A and the same image fields used for saving. The installer starts with a
clean spare snapshot bank, copies the staged bytes, and then publishes the
new bank under the token and releases the old bank.

This entry requires a free snapshot bank and a target that belongs to another
launcher app and has no resource records or manifest dependencies. Configure
and load the target in the launcher first. The next launch goes through the
new app's cold entry. Later switches resume that version's saved state.

Use `rp_image_install_named` with a name of up to 12 characters in
`rp_image_name` and its length in `rp_image_name_length`. The same name
fills an unloaded catalog slot or replaces its loaded snapshot. A new name
adds an entry to the active launcher using `rp_image_drive` (drive 8–11).
Returning to ReadyOS shows the new entry. The install lasts for the current
ReadyOS session. Use PRG export to save a copy to disk.

The desktop mounts the installer on demand in RAM under KERNAL. To include
the installer with a linked CPU image, define `rp_image_installer` before
including the writer and give `rp_image_control_buffer` its own page.

## Export a compiled unit

Load the normal Disk phase in Runtime Pascal. Include
[rp_export_legacy.asm](rp_export_legacy.asm) with the running compiler's
symbols and set the disk and REU fields as above. Call
`rp_image_export_named` with `rp_image_standalone` or `rp_image_readyos`
in A. It looks up `Main` in the selected unit and writes an independent
PRG. Call `rp_image_prepare_named` with the same selector to stop after
the REU image is staged for saving or installation.

For ReadyOS, exports named `Resume` and `Suspend` are optional. ReadyOS
calls `Main` on cold start and `Resume` on warm entry. The application
returns to the launcher after the entry returns and calls `Suspend`
before the snapshot is saved. The application's scalar state starts at
zero and stays with the snapshot. `Main` and the callbacks must have
no arguments. The legacy ordinal entry points are also available when
the caller already knows the export indices. For the ReadyOS ordinal
entry points, set `rp_image_legacy_resume` and `rp_image_legacy_suspend`
to a callback ordinal or `$FF` for an absent callback.

The bridge accepts legacy objects with parameterless byte, word, or
procedure entries, local calls and branches, and scalar near variables.
Imports and relocation types that need the compiler session's runtime
providers return `rp_image_err_module`. Larger linked images use the
same writer directly.

The desktop Build menu uses `rp_image_cpu_object` to write the staged
legacy header and code pages directly from RAM. This path keeps the
compiled module's cached object intact and uses no additional REU bank.

## Verification

Run the following from the Runtime Pascal directory after `make combined`.

```sh
python3 tests/appimage_export_vice.py
python3 tests/appimage_modules_vice.py
python3 tests/appimage_pascal_vice.py
python3 tests/appimage_install_vice.py
```

The image tests write and run a 40 KiB main plus a 4 KiB module, a main
calling eight 4 KiB modules, and eight 4 KiB modules linked on the C64 with
checked cross-module fixups. The Pascal test compiles a unit and writes
both PRGs through IEC. It runs the BASIC PRG without REU and checks cold
entry, suspend, and warm resume of the ReadyOS PRG with retained scalar
state. The install test publishes a 44 KiB replacement and launches it
through Precog. Set `--readyos-base` on either test to use a local Precog
0.5 D81.

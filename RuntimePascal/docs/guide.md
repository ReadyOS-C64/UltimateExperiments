# Runtime Pascal in one session

You bring Pascal and C64 experience. The additional ideas are a persistent library directory, a replaceable unit, and phase overlays. A `.PAS` source feeds the C64 compiler. A `.RPD` file carries a compiled, relocatable unit. The runtime can publish either one and connect compatible typed exports to callers already in the session.

[Download the demo disk](../releases/module-session.d81) · [Tutorial book](tutorial/README.md) · [Reference](reference/README.md) · [Architecture and ABI](architecture/README.md)

## Boot and find your bearings

Attach the D81 to IEC drive 8 and enable the REU. The release was exercised under VICE with 128 KiB on standalone and with 128 KiB and 1 MiB for ReadyOS. ReadyOS uses the app's shared workspace reservation at 128 KiB. With an extra compiler bank, it can keep additional phase helpers and larger source available.

```basic
LOAD"RPSTAND",8
RUN
```

For ReadyOS, load `PREBOOT` instead and run it. The disk's launcher catalog starts Runtime Pascal. Ctrl-B returns to the launcher. Choose the Runtime Pascal entry again to resume the session.

| Control | At the shell | In Edit |
| --- | --- | --- |
| F2 | Load a named SEQ source | Dispatch to the shell source command |
| Ctrl-E | Enter Edit | Return to the shell |
| F1 | Build and publish the source buffer | Build and return to the editor |
| F3 | Run the selected unit | Run it and display the result in the footer |
| Ctrl-F | Choose an export and enter scalar arguments | Find text |
| Ctrl-N | | Find Next |
| Ctrl-G | Open the source diagnostic | Move the caret to the diagnostic |
| F8 | Select the next published unit | Dispatch the selection command |
| F6 | Release all linked execution RAM | Dispatch the release command |
| Ctrl-O | Save the selected DLL | Dispatch the save command |
| Ctrl-L | Load a DLL and its missing dependencies | Dispatch the load command |

Shell help names the commands. Hexadecimal offsets in the editor count source bytes after normalization. Successful Build leaves the caret at its prior offset. A source error moves the caret to the reported location. F3 can still run the previous published DLL after a failed Build. The [editor reference](reference/editor.md#cursor-editor) covers source save, safe update, reload and selection.

## Build against libraries already in memory

For a cold example, press Ctrl-L and enter `CHECKD.RPD` on the demo disk. Then press F3. `$42` is hexadecimal 66. `CHECKD` calls `D.Value()` twice. `D` in turn calls the `Value` export of `A`, `B`, and `C`, and `B` also calls `A`.

```text
CHECKD ──► D ──────► C
           ├───────► B ───► A
           └──────────────► A
```

To recreate the graph live, build `A.PAS`, `B.PAS`, `C.PAS`, `D.PAS`, and `CHECKD.PAS` in that order. `CHECKD` returns `$40`. The original `D` adds one to `10 + 12 + 9`. For a change, load `D.PAS` with F2, open Ctrl-E, change the last `+ 1` to `+ 2`, then press F1. Run `D` in Edit for `$21`. Return to the shell and select `CHECKD` with F8. It now returns `$42`. The source edit can stay in memory. The provider's unit name, export names, and typed signatures remain compatible, so the existing caller continues to use its original import.

```pascal
unit D;
interface
function Value: byte;
implementation
function Value: byte;
begin
  Value := A.Value() + B.Value() + C.Value() + 2
end;
end.
```

Try a broken expression and press F1. An editor `ERROR $02` is a syntax error. The last working `D` is still published. Replacing the exported `Value` result from `byte` to `word` while it has dependent callers is an ABI change. The runtime can diagnose incompatible replacements even when the source itself parses. The caller can keep running after either rejection.

F6 reclaims linked CPU pages. Running `CHECKD` again restores the graph from the REU cache. A fresh boot starts with an empty library. Ctrl-L reads the saved `.RPD` graph from disk to populate it again. Ctrl-O saves the selected unit. For a new disk bundle, save each unit in the graph under its unit name with `.RPD`. The demo includes these saved objects.

[Original D source](../examples/d.pas) · [Compatible replacement](../examples/d2.pas) · [Independent caller](../examples/checkd.pas) · [Screen-by-screen walkthrough](gallery.md)

## Separate source types from binary signatures

An interface declares what other units can call. A compiled import contains a unit name, an export name, and information about the expected signature. The linker matches that shape before it can bind the call. Private routine names, statements, locals, and optimizer choices are implementation details. Public capacities and nominal type identities can participate in compatibility checks. Two fixed arrays with matching storage size can still have different declared bounds.

For example, a type declared as `Level = 1..9` works for a private parameter or result. An ordinary public `SetLevel(x: word): word` can check `x` by assigning it to a unit-level `Level` variable. A public `SetLevel(x: Level): Level` would require that ordinal identity and bounds to travel in the DLL signature and be checked on replacement. This release defers public ordinal signatures and reports the declaration as unsupported.

In calls, byte and word values use typed machine representations. Managed forms such as bounded strings, fixed array values, native scalar references, and supported Record values carry additional shape or lifetime information. Source-level calls keep these details implicit. Native Assembly exposes named ABI directives so a routine can use the declared shape without hand-assembling every frame access. See the [calling convention](architecture/calling.md) before mixing raw stack operations with those directives.

## Build a native assembly unit

The `assembly unit` marker selects the native assembler for a whole DLL. The interface still uses familiar type declarations. For instance, the packaged `NATIVE.PAS` exports a byte-valued function.

```asm
assembly unit Native;
interface
function Value: byte;
implementation
function Value: byte;
    lda #$29
    clc
    adc #1
.endroutine
end.
```

Build `NATIVE.PAS` and press F3 for `$2A`. Build `ASMUSE.PAS` and run it for `$2B`. Its Pascal body calls `Native.Value()` and adds one. Change the native immediate to `#$2A`, rebuild it, and run the existing Pascal caller again for `$2C`. You can also build `NATPAS.PAS` as a Pascal replacement for the native provider. The name and export shape still govern whether the caller accepts the replacement.

The reverse direction uses the same binding. Build `ABIMATH.PAS`, `ASMCALL.PAS`, and `ABICALL.PAS`, in that order. `ASMCALL` is a native bridge that invokes a Pascal provider and uses a local stack value, typed arguments, and `.return`. The final Pascal caller returns `$FFED`. Use the [Assembly tutorial](tutorial/07-assembly.md) for the complete lab and the [assembler reference](reference/assembly.md) for operand and directive forms.

[Native provider](../examples/native.pas) · [Pascal caller](../examples/asmuse.pas) · [Assembly bridge](../examples/asmcall.pas) · [Pascal replacement](../examples/natpas.pas)

## What REU space buys

```text
 Edit source ──► Parse ──► Emit ──► validate and publish ──► REU canonical DLLs
      ▲                                                    │
      │                         stable export gate        ▼
      └────────── command returns ◄────────────── Run ◄── placement and relocation
```

The phases reuse common CPU windows at command boundaries. An on-demand phase reads its own code or tables into workspace. Source, mutable module data, allocator records and canonical DLL data each have different storage lifetimes. A runtime pointer to C64 data and a Heap handle for an REU allocation are different kinds of value. REU data moves through explicit DMA. The runtime can lend CPU pages to another phase while retaining a copy of compiled DLLs and applicable live data. It reloads and relocates canonical code when control returns to Run.

`State` and `Far` provide small session counters in CPU memory and REU. Heap exposes opaque handles with checked bounds and Buffer can move blocks. A handle acquired by one DLL can be used by another when the application explicitly shares it. Reachability analysis drops unused private routines and their provider references. The compiler keeps all exports. The runtime resolves the selected unit's reachable dependencies before running it. See [phase ownership](architecture/phases.md) for the exact swap triggers and [measured performance](architecture/timing.md) for Build and hot-call timings.

## Diagnose a session in order

1. **Source.** Use Ctrl-G after a syntax or type error. Read the source offset and check the unit name, declared export, array bounds, or expected string capacity.
2. **Library directory.** Check that the provider is published before building its caller. Ctrl-W lists DLLs. If you already have compiled files, use Ctrl-L to load their graph from the same drive.
3. **Signature.** Compare the complete declaration on both sides. Replace a provider with the same exported shape or update the caller and provider together through an explicit rebuild sequence.
4. **Run.** Use Ctrl-F to choose the intended export and supply word values as hexadecimal. Watch for a runtime range, pointer or resource error after the export starts.
5. **Disk and memory.** Try F6 followed by F3 to isolate linked placement from library publication. Then try a fresh Ctrl-L session with the complete saved closure. Read the [error reference](reference/editor.md#diagnostics) when a reported code identifies a different layer.

Continue with the [tutorial book](tutorial/README.md) to build each layer yourself, or use the [reference](reference/README.md) for a single operation.

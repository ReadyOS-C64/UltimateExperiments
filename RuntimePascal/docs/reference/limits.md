# Build, publication, and Run limits

[Reference home](README.md) · [Phase workspace](../architecture/phases.md) · [Status codes](editor.md#diagnostics)

A short source can generate a large DLL. A long source full of comments can generate a small one. To diagnose `$03`, first check whether it appeared while opening text, building a candidate, loading saved objects, or running the selected library. These commands use different storage.

## Find the budget that filled

| What you were doing | Budget to check first | A way to isolate it |
| --- | --- | --- |
| F2 to open a source | Normalized source buffer | Check the text length after converting line endings and tabs. Ctrl-D identifies the retained buffer after a failed load. |
| F1 at a declaration | Names, owned variables, frame storage or declared type shape | Use Ctrl-G and check the declaration that just became larger. Split large units only where a routine or storage object has a useful independent owner. |
| F1 in an expression or statement | Parse work tables and nesting | Replace one complex expression with simpler stages. In a session with compiler backing, moving a group of statements into its own routine can give that routine its own Parse workspace. |
| F1 while building a macro | Expanded text, macro definitions, control or invocation depth | Reduce a repeat count or expand a small input by hand to see the emitted source. Compare with the macro limits and the supported operand forms. |
| F1 after the source has parsed | Native payload, fixups or import and signature metadata | Remove one retained caller or initialized object from a working copy. Test a scalar wrapper in a separate unit if a managed call generates too much code beside its caller. |
| Ctrl-I or Ctrl-L processing several objects | Registry slots and canonical object capacity | Read the reported `FILE` and count missing units. A compatible provider already registered can satisfy an import without consuming an extra slot. |
| F3 starting a large dependency graph | Linked placement and available providers | Use F6, then run the same graph again. If the required closure cannot fit by itself, test a smaller root or reduce the linked objects it needs. |

Some resource errors have their own codes. `$01` covers startup allocation or missing compiler backing. `$09` covers unavailable Heap space or handles. `$18` covers native stack or frame headroom. `$04` reports a dependency or signature problem and needs its separate reason line.

## Count by the right unit

### Source and Parse

- A source filename can have 16 characters. Source identifiers can have up to eight. Filenames can differ from the unit names used by the linker.
- The normalized source length is at most 5,375 bytes on standalone and on ReadyOS with compiler backing. The smaller ReadyOS workspace holds 2,303. Each normalized line break contributes one byte.
- A unit has room for eight routine bodies, eight owned variable IDs, and a shared table of 16 named types and constants. Some constructs reserve hidden state, such as a saved bound for a counted loop. Scalar frame locals use a table with eight slots. Packed locals can consume more than one slot.
- Parse tracks up to eight nested expression contexts. Calls, grouped expressions, and checked selectors can need another context. Nested blocks, conditionals, loops, and cases share a limit of eight control contexts. Use an intermediate assignment to reduce expression nesting when it makes the order easier to read.
- A Pascal routine can require as many as 176 expression term records or 160 statement records. These count the parser's internal operations. One printed statement can contribute several terms. ReadyOS without a work bank uses the record tables across the whole unit. Backed builds can archive earlier routines and reuse the tables for each routine.
- For Assembly, the unit can retain up to 32 routine-local labels and request up to 40 widening branches. Macro expansion can produce up to 4,096 source bytes and generates the same emitted instructions and data as equivalent handwritten source. A repeat can hit the object limit before the expanded text limit.

[Parse tables and archive](../architecture/phases.md#pascal-overflow-and-the-routine-archive) · [Assembly fixups and macro limits](assembly.md)

### One DLL and the registered library

- Each DLL can have up to four exported entries. An exported scalar uses two entries for its getter and setter. A declaration you append for compatibility still needs space in this table.
- A routine has up to three source-level arguments. A checked reference or managed value may need multiple physical words. The total depends on its type and its ABI's frame rules. A routine with a compact source signature can still require a large emitted call.
- One unit can retain up to 13 distinct typed imports after reachability. Multiple calls to the same entry normally share one typed import. Explicit references and compiler-generated provider operations can add imports even if the source names fewer providers.
- The compiled payload can occupy up to 511 bytes across code, scratch, and aggregate initializers. Relocation counts and typed metadata occupy a separate budget. Early object families have a 32-record maximum. Families with packed fixups can allow up to 64. Imports, extended descriptors, and the available combined metadata space may give a lower ceiling.
- The directory can register eight user DLLs. F6 releases linked execution pages and retains the directory entries. To free a slot, unload a unit with Ctrl-U when no registered caller needs it.

[Calling convention and argument layout](../architecture/calling.md#argument-kinds-and-wire-descriptors) · [Object metadata and fixups](../architecture/objects.md#metadata-families) · [Registered and linked lifetimes](../architecture/library.md#activation-and-library-commands)

### Count aggregate bytes at their destination

| Where the bytes live | Shape limit | Boundary you can try |
| --- | --- | --- |
| One DLL's owned aggregate arena | 512 bytes shared by its arrays, bounded strings, and Records | With no other aggregate, `array[512] of byte` permits index 511 and `array[256] of word` permits index 255. Increasing either count by one gives `$03` at Build. |
| One Pascal routine's packed locals | 128 total bytes for local arrays, bounded strings, and packed Records | One `array[64] of word`, two `array[64] of byte` declarations, or one `string[127]` each use the full allowance. One additional packed byte gives `$03`. |
| A bounded string | Capacity plus one byte for its current length | An owned `string[255]` takes 256 arena bytes. In a frame `string[127]` takes 128 packed bytes. Both can start empty. |
| A Record definition | 32 packed bytes. The Record field table has 16 entries shared across definitions. | A Record with 16 word fields occupies exactly 32 bytes. A seventeenth byte field can exceed the field table even in a Record smaller than 32 bytes. A single `string[31]` field uses all 32 bytes. |
| A Record passed as a value | At most eight eligible scalar leaves in its value layout | A private routine in the signed build accepted an eight-byte-field Record with matching type identity. Adding a ninth byte field still fits owned storage and gave `$03` when the routine took that Record by value. |

An array's declared extent, a String's capacity, and the Record's field layout determine the allocation even when their current values are zero or empty. Normal scalar locals and the call's return address also use the hardware stack. A valid packed-local declaration can still reach `$18` at Run when callers, saved registers, and nested frames use more stack headroom. By-value arrays and strings have a separate temporary value area during calls. Use the exact declared shape at a fixed-array call boundary, and account for both copies when the caller keeps its original. [Aggregate storage and pointer rules](data.md) · [Type and call forms](types-and-calls.md)

## Reproduce specific capacity checks

**Code and initializers.** The [Pascal timing fixture](../architecture/timing.md#compiling-a-500-line-module) keeps the physical source at 500 lines. At 464 initialized byte elements it produced a 507-byte DLL. At 480 elements it gave `$03`. Adding elements and removing blank lines preserved the source line count but increased the useful data that the object had to carry.

**Library slots.** In the [report workshop](../tutorial/13-report-record.md#give-the-reader-a-library-slot), eight DLLs are already registered. Remove `Report` before building `Inspect`; `Session` and its saved reading remain available. Putting the new Record receiver into the old formatter also produced `$03` in a separate probe. Adding a distinct DLL solved the payload problem after the directory had room for it.

**Packed frame.** In [BIGFRAME.PAS](../../examples/bigframe.pas), change both the starting `i` and the upper bound of `values` from 50 to 64. Build and run for `$1234`, then run again. The array uses 128 packed bytes and is freshly initialized on each call. Change both numbers to 65. Build gives `$03`. The previous published unit still runs for `$1234`. [Array and frame tutorial](../tutorial/04-data.md#choose-a-fixed-array-and-track-its-origin)

**Nested frames.** Once you can build the 128-byte frame, call it from another routine with a frame of the same size. The combined Run needs more stack than the 6510 can provide. [Reproduce `$18` with `FrmCheck`](diagnostic-labs.md#see-two-individually-valid-frames-run-out-of-stack)

When a Build gives a source offset, begin with the nearby construct. If the previous publication is still selected, F3 can show that it remains usable while you reduce the candidate. Preserve that working DLL under a separate filename before doing an experiment that needs a fresh session.

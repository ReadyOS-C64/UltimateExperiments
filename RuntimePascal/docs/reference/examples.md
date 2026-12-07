# Find an example by feature

[Reference home](README.md) · [Example files by name](example-files.md) · [Workshop](../tutorial/README.md)

Use the workshop when you want a project to build up over several sessions. Use this page when you have a specific source form to verify. Each row starts with a fresh library unless the row calls for a replacement. Load each `.PAS` file with F2 and build it with F1 in the listed order. A named export requires Ctrl-F at the shell. F3 runs the first export of the selected unit.

The signed [module session disk](../../releases/module-session.d81) supplies most of these sources. The **Host copy** label means you should transfer the linked source into a writable copy as a SEQ file. The [transfer instructions](../tutorial/01-editor.md#transfer-a-source-file-from-your-host) give the `c1541` command. Some examples have a filename different from their declared unit name. The unit name is what F8 displays and what another DLL imports.

The disk also includes 36 companion sources for Assembly projection and pointer checks. Follow the [disk-only reference labs](disk-examples.md) for their build orders and expected results.

## Scalars and control flow

| What to try | Source and observation |
| --- | --- |
| Character literal and arithmetic wrap | Build [CHARS.PAS](../../examples/chars.pas) for `$21`, the byte for `!`. Build [SUBTRACT.PAS](../../examples/subtract.pas) for `$00FF`. See [arithmetic width](pascal.md#scalars-constants-and-arithmetic) for the distinction between literal fit and computed wrap. |
| Boolean state exported by a DLL | Build [PANEL.PAS](../../examples/panel.pas), then [PANELUSE.PAS](../../examples/paneluse.pas). Results `$0010` and `$0001` follow updates through the near and REU getters and setters. |
| Boolean return across unit boundaries | Build [GUARD.PAS](../../examples/guard.pas), then [GATEUSE.PAS](../../examples/gateuse.pas). The caller returns `$0065` and `$0066`. Inspect how the caller combines a Boolean result with its own constant condition. |
| Scalar result saved while a routine continues | Build [SAVERES.PAS](../../examples/saveres.pas) for `$0401`, then [SAVRUSE.PAS](../../examples/savruse.pas) for `$0402` from another DLL. |
| Procedure and function early returns | Build [EXITS.PAS](../../examples/exits.pas) and [EXITUSE.PAS](../../examples/exituse.pas). The caller runs early returns through a word result, a Boolean result, and a procedure. Its first two results are `$2237` and `$223A`. |
| Case lists and ranges | Run [CASEDEMO.PAS](../../examples/casedemo.pas) for `$0016`. For a range-based classifier callable from another unit, build [CASERNG.PAS](../../examples/caserng.pas) and [RNGUSE.PAS](../../examples/rnguse.pas). |
| Byte values compared at word width | Build [ORDLIB.PAS](../../examples/ordlib.pas), [ORDUSE.PAS](../../examples/orduse.pas), and [ORDSWCH.PAS](../../examples/ordswch.pas). Run each caller for `$1234`. Replace the provider with [ORDLIB2.PAS](../../examples/ordlib2.pas) and run both callers for `$00FF`. `OrdUse` tests a comparison and `OrdSwch` uses the promoted expression as a Case selector. |
| Frame scalar initialization, shadowing, and argument names | Build [LOCALS.PAS](../../examples/locals.pas) and run it for `$320B`. Build and run [LOCALUSE.PAS](../../examples/localuse.pas) for `$3416`. The two calls each begin with a fresh frame. |
| Explicit routine alias | **Host copy.** Build [MATH.PAS](../../examples/math.pas) and [SUM.PAS](../../examples/sum.pas) for `$9071`. Read the `external Math...` declaration in the caller and compare it with the provider's published heading. |
| Multiple call sites | Build [CALLMANY.PAS](../../examples/callmany.pas). Its first export is a procedure, so F3 reports `PROCEDURE COMPLETE`. The same private target appears in many distinct calls. |

## Arrays and text

| What to try | Source and observation |
| --- | --- |
| Fixed indices above 255 | Build [INDEXED.PAS](../../examples/indexed.pas) and run it for `$0001`, `$0002`, and `$0003`. Insert F6 between runs. [BYTEIDX.PAS](../../examples/byteidx.pas) adds one to a byte initially holding 255 and uses element 256. Its first two results are `$001F` and `$0020`. |
| Array alias passed to an open view | Build [ARRMATH.PAS](../../examples/arrmath.pas), then [ALIASARR.PAS](../../examples/aliasarr.pas). The two runs give `$000C` and `$000E`. The length of a bounded text alias supplies the increment. |
| Unaligned word at a page boundary | Build [WORDPAGE.PAS](../../examples/wordpage.pas). Use F3, F6, F3 for `$0101` and `$0202`. [PAGEINIT.PAS](../../examples/pageinit.pas) starts from a cross-page initializer and gives `$CAFF`, then `$CB00`. |
| Literal and grouped string length | Build [LENLIT.PAS](../../examples/lenlit.pas) for `$0501` and [GROUPLEN.PAS](../../examples/grouplen.pas) for `$0603`. The literals include an escaped apostrophe, and grouping keeps a concatenation together. |
| Byte operands in a string expression | Build [BYTESEQ.PAS](../../examples/byteseq.pas), then [BYTELEN.PAS](../../examples/bytelen.pas). `$0602` records six characters and two side-effecting calls. Build [CATCMP.PAS](../../examples/catcmp.pas) against the same provider for `$002A`. The comparison also checks that its operand call ran once. |
| Character from an array or call | Build [CHRFMT.PAS](../../examples/chrfmt.pas) and [CHRRUN.PAS](../../examples/chrrun.pas) for `$1234`. The outer concatenation takes a character from a call that constructs another string. |
| Read a named string constant by index | Build [TXTINDEX.PAS](../../examples/txtindex.pas) for `$0127`. Build [IDXCALL.PAS](../../examples/idxcall.pas) and run it for `$0227` in the same session. The low byte is the apostrophe and the high byte counts index evaluations. |
| Concatenate named text constants and inspect their lengths | Build [TXTCONST.PAS](../../examples/txtconst.pas) and [TXTCALL.PAS](../../examples/txtcall.pas). Each gives `$0306`. The high byte is the length of `O'K`. The low byte adds the five-character concatenation length to the scalar helper's result of 1. |
| Independent strings from a named initializer | Build [TXTINIT.PAS](../../examples/txtinit.pas), then [INITCALL.PAS](../../examples/initcall.pas). Both give `$0303`, which records two lengths of 3 after other variables initialized from the same constant were cleared. The low byte comes from the local copy that still has its value. |
| Whole text comparisons | Run [STRCMP.PAS](../../examples/strcmp.pas) twice for `$0103` and `$0004`. For a borrowed operand, build [MATCHSTR.PAS](../../examples/matchstr.pas) and [TRYMATCH.PAS](../../examples/trymatch.pas) for `$0101`, then `$0002`. |
| Forward a writable string | Build [STROPS.PAS](../../examples/strops.pas) and [USESTR.PAS](../../examples/usestr.pas). The caller gives `$0102`, then `$0002` after an edit to the shared character. See [chapter 4](../tutorial/04-data.md#borrow-text-for-a-mutation-lab) for a related checked capacity lab. |
| Pass and return bounded values through a public signature | Follow [chapter 10](../tutorial/10-report-label.md). The live report keeps the same value while the formatter changes its text. Changing the provider's declared capacity gives a useful `$04` check. |

## Records and checked references

| What to try | Source and observation |
| --- | --- |
| Record state and an independent routine-local instance | Build [RECORDS.PAS](../../examples/records.pas) and run twice for `$0110` and `$0210`. Then build and run [RECCALL.PAS](../../examples/reccall.pas) for `$0311`. [LOCREC.PAS](../../examples/locrec.pas) produces `$002A` from local records that initialize on each call. |
| Copy a record across storage locations | [UNITCOPY.PAS](../../examples/unitcopy.pas) copies between unit records. [MIXCOPY.PAS](../../examples/mixcopy.pas) copies between a unit record and an indexed row for `$122B`. [FRMCOPY.PAS](../../examples/frmcopy.pas) crosses a frame and a row for `$122A`. These are independent labs. |
| Copy through record pointers | Build [PTRCOPY.PAS](../../examples/ptrcopy.pas) for `$1229`, then `$0001`. The second run sees the sample's change to the source record. [Chapter 11](../tutorial/11-report-snapshot.md) uses a whole-record copy to retain a captured report. |
| Read, write, alias, and compare scalar pointers | [PTRREAD.PAS](../../examples/ptrread.pas), [PTRALIAS.PAS](../../examples/ptralias.pas), and [PTRCHECK.PAS](../../examples/ptrcheck.pas) each return `$1235`, then `$1236`. Compare the matching pointer type and the condition that guards dereference. [PTRPUT.PAS](../../examples/ptrput.pas) writes through two aliases for `$1336`, then `$1438`. |
| Borrow a packed field or row element | Read [PTRFIELD.PAS](../../examples/ptrfield.pas) and run twice for `$0100` and `$0200`. [PTRROW.PAS](../../examples/ptrrow.pas) gives `$1335` and `$1336`. The saved handle still addresses the selected field if the index used to capture it changes. |
| Pass a checked pointer through another DLL | Build [PTRSINK.PAS](../../examples/ptrsink.pas), [PTRRELAY.PAS](../../examples/ptrrelay.pas), and [PTRARG.PAS](../../examples/ptrarg.pas) for `$0103`. [FRAMEPTR.PAS](../../examples/frameptr.pas) also uses `PtrSink` and returns `$1234` after copying a local pointer. [NESTPTR.PAS](../../examples/nestptr.pas) uses two local frames and returns `$0406`, then `$0203`. |
| Index a captured address or a pointer returned by a call | Build [INDEXLIB.PAS](../../examples/indexlib.pas) and [INDEXUSE.PAS](../../examples/indexuse.pas) for `$246A`. Replace the provider with [INDEXV2.PAS](../../examples/indexv2.pas) and run the existing caller for `$346A`. In another session, build [GRID.PAS](../../examples/grid.pas) and [CALLIDX.PAS](../../examples/callidx.pas) for `$246A` from indexing a pointer result. |
| Edit a live sample through a pointer result | **Host copy.** [GRIDTUNE.PAS](../../examples/gridtune.pas) takes an offset and a new word from the shell. In [chapter 17](../tutorial/17-grid-tune.md), check the live total before and after an update and verify the saved reading separately. |
| Use the retained function result as a pointer | Build [RESPTR.PAS](../../examples/resptr.pas) and [RESPUSE.PAS](../../examples/respuse.pas). Run `ResPUse` twice for `$007B` and `$01C8` as the provider switches from the first cell to the second. Build [RESOPS.PAS](../../examples/resops.pas) as the provider replacement, select `ResPUse`, and run for `$00C9`. The replacement stores 200 through `Result[0]` and adds 1 through a `var` call before returning the pointer. |
| Forward a retained result to another routine | Continue with `ResPUse` registered. Build [PASSLOC.PAS](../../examples/passloc.pas) as `ResPtr` and run `ResPUse` for `$004D`. Then build [PTRTAKE.PAS](../../examples/ptrtake.pas) and [PASSEXT.PAS](../../examples/passext.pas). The existing caller now gives `$0058`. Both `ResPtr` variants set `Result` to the first cell and pass that pointer to `Put`. The private `Put` writes 77. The `external PtrTake.Put` alias writes 88 through the same typed boundary. |
| Keep a nominal Record identity across a DLL boundary | Build [RECOPS.PAS](../../examples/recops.pas) and [RECOPUSE.PAS](../../examples/recopuse.pas) for `$1201`. Replace the provider with [RECVAL.PAS](../../examples/recval.pas) and run the old caller for `$4321`. [RECPCOPY.PAS](../../examples/recpcopy.pas) copies a private result for `$5678`. |
| Forward a public Record pointer and mutate a field | With `RecOps` from `RECVAL.PAS` and `RecOpUse` present, build [RECTAKE.PAS](../../examples/rectake.pas) and [RECPASS.PAS](../../examples/recpass.pas). `RECPASS.PAS` replaces `RecOps`. Run the existing `RecOpUse` for `$6543` after the receiver writes through the pointer. |
| Compare Record pointers from qualified declarations | Build `RECVAL.PAS`, [RECEQ.PAS](../../examples/receq.pas), and [RECQUSE.PAS](../../examples/recquse.pas). The caller passes two handles to the same target and gets `$CAFE`. In a fresh session, build `RECVAL.PAS`, [RECQTWIN.PAS](../../examples/recqtwin.pas), and [RECQCALL.PAS](../../examples/recqcall.pas) for `$D173`. Replace the second provider with [RECQNILP.PAS](../../examples/recqnilp.pas) for `$0123` from the existing caller. |

## Assembly and providers

| What to try | Source and observation |
| --- | --- |
| Fill a buffer or move its contents into Heap | [BULK.PAS](../../examples/bulk.pas) writes, stashes, clears and fetches 512 bytes, returning `$1234`. [ASMBUF.PAS](../../examples/asmbuf.pas) runs the tagged-word version for `$BEEF`. Check the [provider contracts](providers.md) before passing an offset or count. |
| Transfer a reading between two private Buffers | **Host copy.** Build [SAMPSEND.PAS](../../examples/sampsend.pas) and [SAMPREAD.PAS](../../examples/sampread.pas) after loading the report's Session. [Chapter 18](../tutorial/18-report-buffer.md) checks both copies, rejected transfers, and what survives when the sender is rebuilt. |
| Read the compiler's scalar array backing directly | [ARRAYMEM.PAS](../../examples/arraymem.pas) uses `Array.ReadW` and `Array.WriteW`. `$7F00` encodes base byte offset 0 and final zero-based index 127, so the call increments the word at offsets 254–255. Normal Pascal array access generates the descriptor for you. |
| Let Pascal edit Assembly-owned state | Build `PTRSINK.PAS` and [OWNPOINT.PAS](../../examples/ownpoint.pas) to pass a writable scalar, set a private pointer, and test nil through the `IsNil` export. [OWNCELLS.PAS](../../examples/owncells.pas) supplies a checked element. Its `Invalid` export uses an out-of-range index, and `Peek` shows the word after a failed call. |
| Forward an owned aggregate to a borrowed formal | Build `ARRMATH.PAS`, [WRAPSTR.PAS](../../examples/wrapstr.pas), and [OWNAGG.PAS](../../examples/ownagg.pas). One export calls two array updates. The `TextLen` export passes the string with `.prepref` and `.callprep`. |
| Address a field within an Assembly-owned record | Build `PTRSINK.PAS` and [OWNREC.PAS](../../examples/ownrec.pas). F3 gives `$3500`, then `$3501` after F6. [OWNROWS.PAS](../../examples/ownrows.pas) gives `$2300`. In that unit, `Fault` reaches `$16` while `Read` yields the prior `$0100`. |
| Use a private child Record behind a scalar public interface | **Host copy.** Follow [the native preset chapter](../tutorial/16-preset-assembly.md). Replace the original Pascal preset with `PRESETASM.PAS` and watch the existing `UsePre` caller preview `$2155` and then apply both stored words. |
| Use offset addresses in the other language | Build [IXREAD.PAS](../../examples/ixread.pas), [ASMINDEX.PAS](../../examples/asmindex.pas), and [IXUSE.PAS](../../examples/ixuse.pas). Run `IxUse` for `$246A`. Select `AsmIndex` and use Ctrl-F `NARROW` for `$4D`, `BOUNDS` for `$17`, then `KEEP` for `$7654`. [Follow the word, byte, and failed write](#follow-an-offset-from-assembly-to-pascal). |
| Write through a borrowed aggregate or scalar | Build [ASMREFS.PAS](../../examples/asmrefs.pas) and [REFUSE.PAS](../../examples/refuse.pas) to see the checked reference reach the caller's storage. Compare `.loadref` and `.storeref` with the [typed reference directives](assembly.md#owned-state-references-and-typed-values). |
| Share a live heap handle across DLLs | **Host copy.** Stage [HEAPALLOC.PAS](../../examples/heapalloc.pas), [HEAPWRITE.PAS](../../examples/heapwrite.pas), and [HEAPREAD.PAS](../../examples/heapread.pas), then build and run in that order. The first allocation returns `$0101`. The writer and reader access the word spanning offsets 255 and 256. The reader shows `$1234`. |
| Keep a counter through phase changes | **Host copy.** [COUNTER.PAS](../../examples/counter.pas) gives `$0002`, then `$0004`. Insert F6 between calls. Compare the reachable helpers with the routine that Build prunes. |

### Follow an offset from Assembly to Pascal

`ASMINDEX.PAS` declares `Cells` as `array[5..7] of word`. Assembly helper index `#0` in `@Cells[#0]` captures the first element, `Cells[5]`. Pascal receives a checked `^word` handle. `IxRead.NextWord` reads `p[1]` to reach `Cells[6]` and returns `$246A`. `AsmIndex.Narrow` uses `.prepref` and `.callprep` to take the equivalent path for a `^byte` handle and returns `$4D`. Each handle carries the originating view used for the runtime checks.

`IxRead.TooFar` tries `p[3] := $9999`. The checked handle covers three cells with offsets 0 through 2. `BOUNDS` therefore reports `$17`. `KEEP` reads the first word of the separate `Tail` array, still `$7654`. For an interactive Pascal-only version with a selectable offset and numeric input, follow [the grid update chapter](../tutorial/17-grid-tune.md#write-a-sample-and-test-the-end-of-the-grid).

## Sources that exercise capacity

Use these with the matching signed build. For large sources start on standalone or ReadyOS with a compiler bank. The shorter bankless source buffer can require building elsewhere and loading the resulting object.

| File | What to check |
| --- | --- |
| [WIDE.PAS](../../examples/wide.pas) | F3 gives `$0316`. The code spans both payload pages. |
| [TERMPAGE.PAS](../../examples/termpage.pas) | F3 gives `$010B`. Several routines share term storage and need the compiler's paged representation during Build. |
| [STMTPAGE.PAS](../../examples/stmtpage.pas) | F3 gives `$002B`. Four routines exercise statement paging and long branch emission. |
| [BIGFRAME.PAS](../../examples/bigframe.pas) | Two runs give `$1234`. Each call begins with fresh packed local array storage. |

The [capacity guide](limits.md) shows how to distinguish limits on source text, compiler tables, publication, and linked memory. In the report project, moving the archived snapshot into `Session` keeps each routine and its owned data within the compiled payload available to its DLL.

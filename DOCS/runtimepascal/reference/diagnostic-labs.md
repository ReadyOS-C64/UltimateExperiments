# Reproduce an error and find its stage

[Editor and status codes](editor.md#diagnostics) · [Reference home](README.md) · [Workshop map](../tutorial/README.md)

Start a disposable session on a writable copy of a signed disk. Each lab deliberately makes one operation fail and checks what you can still run afterward. The status number identifies a runtime or compiler condition. The command that produced it tells you which input to inspect.

- **Before a routine starts**, check the selected unit, export name, and argument prompts.
- **During Build**, inspect the current source and the registered providers. Press F1 from the shell to see the full diagnostic, then use Ctrl-G for an available source offset.
- **During Run**, check the values used by the routine and the lifetime of their owners.
- **During a disk load**, read the filename and any named import. Ctrl-L can report a file from deeper in the graph.

Use F5 to clear the source buffer when starting a new unit. Press Ctrl-E to type the listing, then RUN/STOP to return to the shell. F4 saves the source under a new name. For a host transfer, follow the [SEQ source procedure](../tutorial/01-editor.md#transfer-a-source-file-from-your-host). Press F1 from the shell for each Build in these labs.

## Separate a bad entry name, bad hex, and a bad runtime value

Imagine a supply box holding 100 items. The first export computes a share for four people. The named export lets you choose the number.

```pascal
unit ShareLab;
interface
function Value: word;
function Share(People: word): word;
implementation

function Value: word;
begin
  Exit(Share(4))
end;

function Share(People: word): word;
begin
  Exit(100 div People)
end;

end.
```

Save as `SHARELAB.PAS` and build it. F3 should return `$0019` for 25. In the shell, use Ctrl-F for each row below. Press Return after each export name and after any argument. The numeric argument prompt uses hex digits, so `A` would mean ten people.

| Enter this export | Enter this argument | What happens |
| --- | --- | --- |
| `SHARE` | `5` | `RESULT $0014` for 20. |
| `SHRAE` | No prompt follows | `ERROR $13 0000`. Check the export spelling and the selected unit. |
| `SHARE` | `G` | `ERROR $08 0000`. The argument reader stopped before entering the routine. |
| `SHARE` | `0` | `ERROR $10 0000`. Zero was valid input to the prompt. The division failed inside the routine. |

F3 still gives `$0019`. The unit remains published. If zero people is a valid situation in your application, add a condition before the division that returns the result you want for that case. In other routines, use the same approach to check a string's length or an array's bounds before indexing.

## Separate ambiguous imports from a missing unit

The `State` and `Far` providers both export `Read`. Here the two qualified names are visible at the call sites.

```pascal
unit ScopeLab;
interface
function Value: word;
implementation
uses State, Far;

function Value: word;
begin
  Exit(State.Read() + Far.Read())
end;

end.
```

Save as `SCOPELAB.PAS`, build the unit and press F3. Expect `$0000` in a fresh session where neither counter has been incremented. Both providers are part of the runtime. Ctrl-W only needs to show the user DLLs in this exercise.

1. Edit the body to `Exit(Read())` and build again. Expect `$14`. The two listed providers both supply the name. The order of the `uses` list leaves the reference ambiguous.
2. Press F3. The version that used both qualified calls still returns `$0000`.
3. Restore the original body. Change the list to `uses State, Missing;` and build. Expect `$15`. The named unit must be available before a `uses` list can be used to resolve calls.
4. Restore `uses State, Far;` and build again. The same source now reaches publication.

A missing unit in `uses` and an unresolved import can look similar from the source. `$15` identifies the unavailable name in the list. `$04` identifies a dependency or signature problem. Read the accompanying `IMPORT` or `EXPECTED EXPORT` line for the latter. [Name lookup rules](pascal.md#routines-and-calls) · [Link error messages](editor.md#read-the-reason-after-a-link-error)

## Replace a recursive routine with a loop

A staircase with heights 1, 2, 3 and 4 uses ten blocks. The first listing expresses the count recursively. The private routine has a base case, and its call graph still contains a cycle.

```pascal
unit Stair;
interface
function Value: word;
implementation

function Total(n: word): word;
begin
  if n = 0 then Exit(0);
  Exit(n + Total(n - 1))
end;

function Value: word;
begin
  Exit(Total(4))
end;

end.
```

Save as `STAIR.PAS` and build it. Expect `$07`. Replace the private routine with this implementation, keeping the first export and its body.

```pascal
function Total(n: word): word;
var I, Sum: word;
begin
  I := n;
  Sum := 0;
  while I <> 0 do
  begin
    Sum := Sum + I;
    I := I - 1
  end;
  Exit(Sum)
end;
```

Rebuild and press F3 for `$000A`. The loop accumulates the same four terms without reentering `Total`. This example exercises the compiler's local call graph. A cycle between published DLLs is handled at Link or Load and gives `$04` with `DEPENDENCY CYCLE`. [Loop behavior](pascal.md#statements-and-flow) · [Link and publication](../architecture/library.md#when-the-linker-can-bind-a-call)

## Tell Heap exhaustion, invalid ranges, and old handles apart

Use a fresh Runtime Pascal session so the Heap is empty. Save this unit as `POOLLAB.PAS` and build it. It gives you three console operations. `Take` allocates a block and marks the word at offset 254 when the block is at least 256 bytes long. `Peek` reads a word from a handle and byte offset. `Drop` frees a handle. F3 reads offset 254 of the most recently allocated block. Use size `0100` or larger to see the marker.

```pascal
unit PoolLab;
interface
function Value: word;
function Take(Size: word): word;
function Peek(Handle, Offset: word): word;
function Drop(Handle: word): word;

implementation
var Current: word;

function Value: word;
begin
  Exit(Peek(Current, 254))
end;

function Take(Size: word): word;
var Handle, Written: word;
begin
  Handle := Heap.Alloc(Size);
  if Handle = 0 then Exit(0);
  Current := Handle;
  if Size >= 256 then
    Written := Heap.Write(Handle, 254, $1234);
  Exit(Handle)
end;

function Peek(Handle, Offset: word): word;
begin
  Exit(Heap.Read(Handle, Offset))
end;

function Drop(Handle: word): word;
begin
  Exit(Heap.Free(Handle))
end;

end.
```

1. Use **Ctrl-F `TAKE`**, then **`0100`**. This requests 256 bytes and returns **`$0101`**. Press **F3** for **`$1234`**. The low byte of the marker occupies offset 254 and its high byte occupies 255.
2. Use **Ctrl-F `PEEK`** with **`0101`**, then **`00FE`**, for the same word. Repeat with **`00FF`**. Expect **`ERROR $0B 0000`** because the second byte would be outside the block. **`TAKE`** with **`0`** gives the same status for an invalid size. F3 still reads the marker.
3. Keep calling **`TAKE`** with **`0100`**. The last successful handle is **`$0108`** on standalone and **`$0107`** on ReadyOS. The next request gives **`ERROR $09 0000`**. In this lab, standalone uses its eight handle slots and ReadyOS uses its seven available pages. Press **F6**, then use **`PEEK`** on **`0101`** at **`00FE`** for **`$1234`**. Code release leaves the Heap block live.
4. Use **`DROP`** with **`0101`** for **`$0001`**. Now **`PEEK`** with **`0101`** and **`00FE`** gives **`ERROR $0A 0000`**.
5. Use **`TAKE`** with **`0100`** again. It returns **`$0201`**. The same low byte identifies the reused slot and the new high byte identifies its generation. **`PEEK`** with **`0201`** and **`00FE`** gives **`$1234`**. The old **`0101`** still gives **`$0A`**.

The allocations belong to the session. Free `0201` and `0102` through `0108` on standalone, or `0201` and `0102` through `0107` on ReadyOS. A fresh session also starts with an empty Heap. [Heap size and lifetime](providers.md#heap-blocks) · [Sharing a block between DLLs](../tutorial/06-state.md#hand-a-heap-block-between-dlls)

## See two individually valid frames run out of stack

The first function below uses 64 words of local array storage, or 128 bytes. `Stack` reserves the same storage in its own frame and then calls that function. The first frame remains active while the second call tries to set up its locals.

```pascal
unit FrmCheck;
interface
function Value: word;
procedure Bounds;
procedure Stack;

implementation
function Value: word;
var Values: array[0..63] of word;
begin
  Values[63] := 99;
  Exit(Values[63])
end;

procedure Bounds;
var Values: array[3..6] of word;
begin
  Values[7] := 17
end;

procedure Stack;
var Scratch: array[0..63] of word;
    Ignored: word;
begin
  Ignored := Value()
end;

end.
```

Save as `FRMCHECK.PAS` and build. Use the following sequence.

| Key or named export | Result |
| --- | --- |
| **F3** | **`$0063`**. The array fits on a direct call and its last word stores 99. |
| **Ctrl-F `BOUNDS`** | **`ERROR $16 0000`**. Index 7 is outside the local array's declared bounds. |
| **Ctrl-F `STACK`** | **`ERROR $18 0000`**. The two frames and call overhead exceed the guarded stack space. |
| **F3** again | **`$0063`**. The first export still runs by itself. |

Setting aside fewer local words in the outer procedure frees room for the inner call. To keep the larger working array outside the stack, choose storage owned by a DLL when that lifetime suits the program. [Packed storage budgets](limits.md#count-aggregate-bytes-at-their-destination)

## Distinguish a scalar Assembly helper from a checked field or element access

Save as `LOADLAB.PAS`, build and press F3 for **`$1234`**. Here `.loadref` reads the element at helper index zero from the owned array.

```asm
assembly unit LoadLab;
interface
function Value: word;
implementation
var Cells: array[0..1] of word = ($1234, $5678);
function Value: word;
    .loadref Cells, #0
    .return
.endroutine
end.
```

Change only the `.loadref Cells, #0` line to `.loadvar Cells`. F1 gives **`ERROR $19 0000`**. The assembler recognizes `.loadvar`, whose owned-state form expects a scalar slot. The named operand is an array, so select a specific element with `.loadref`. F3 still returns **`$1234`** from the earlier publication. [Assembly helper contracts](assembly.md#owned-state-references-and-typed-values)

## Identify a startup or checked compiler stock failure

Use a disposable VICE session for this check. With REU emulation disabled, start the original standalone disk with `LOAD"RPSTAND",8` and `RUN`. It prints `RUNTIME PASCAL NEEDS AN REU` and returns to BASIC. The boot-time cache demo at 128 KiB prints `RPSTKS CACHE ERROR` followed by that REU message. Set the cache demo to 256 KiB or larger and boot it again. The app needs room for its live state and a verified copy of the compiler stock.

If **F1** gives **`ERROR $01`** after the prompt has appeared, check which disk and session are active, then save any source you want to keep and make a fresh boot from a complete image. The archive guard test deliberately altered one byte of admitted Macro stock in VICE. Build reported `$01` before publishing anything. Restoring the byte let Build and Run finish, with drive 8 detached throughout those checks. [Disk and REU settings](../tutorial/01-editor.md#choose-the-instructions-for-your-disk) · [Checked Macro stock experiment](../architecture/timing.md#standalone-startup-expansion-of-the-macro-worker)

## Check an empty selection or an unnamed buffer

Use a fresh Runtime Pascal session and a writable disk copy.

| Action | Result |
| --- | --- |
| Press **F3** before registering a DLL. | **`ERROR $05 0000`**. Build or load a unit to give Run a selection. |
| Press **F5**, then **Ctrl-Y**. | **`ERROR $12 0000`**. Ctrl-Y uses the remembered source filename. You can name new source with F4 after entering some text. |
| Press **F4**, give the empty buffer a new filename, and press RETURN. | **`ERROR $0D 0000`**. Type or load source before saving. |
| Press **F2** and load **`A.PAS`**, then press **F4** and enter **`A.PAS`**. | **`ERROR $0E 0000`**. F4 creates a new file. Use a new name for a copy, or Ctrl-K when you intend to update the current source file. |

Ctrl-D shows both the source filename and the current selection. F2 sets the source name and F1 sets the selection when its publication succeeds. The two names can refer to different units in a working session. [Source names and save commands](editor.md#source-files)

## Test a failure at another boundary

| To exercise | Follow this check |
| --- | --- |
| Numeric syntax, widths, and zero divisors | Build `BATCH.PAS`, then try the same zero divisor in a constant declaration and in a function. Use Ctrl-G to see the Build diagnostic at the divisor, and Ctrl-F to reach the Run error. [Numeric diagnostics](pascal.md#recognize-numeric-and-lexical-diagnostics) |
| F2 normalization and source limits | Load a SEQ text file after saving the current source. Try loading a nonexistent filename for `$0C`, or a source that starts with a UTF-8 byte-order mark for `$0D`. Ctrl-D still shows the previous source. [Source format](editor.md#source-files) · [Capacity guide](limits.md#source-and-parse) |
| Incompatible live replacement | Build `GRIDBAD.PAS` after publishing the original grid and caller. Compare the old and proposed array bounds, then run the existing caller after `$04`. [Public array exercise](../tutorial/05-contracts.md#publish-shared-data-and-borrow-a-piece-of-it) |
| Checked storage during Run | Try the out-of-range access or expired handle in the array, pointer, and Heap labs. Record a legal value before the test so you can check the owner afterward. [Checked pointers](../tutorial/04-data.md#use-a-checked-pointer-with-a-visible-lifetime) · [Heap handle exercise](../tutorial/06-state.md#hand-a-heap-block-between-dlls) |
| Missing saved dependency | Try Ctrl-I on the saved report in an empty library. Then try Ctrl-L on the complete disk and on a copy missing the formatter object. [Report handoff](../tutorial/12-report-handoff.md#find-the-first-bad-edge) |
| Invalid compiled file | Compare the full and compact preset streams, then load the deliberately damaged compact copy. Check that the original unit and archive still run. [Compact preset checksum test](../tutorial/15-report-preset.md#check-that-a-damaged-copy-cannot-replace-the-working-preset) |

The [status table](editor.md#diagnostics) links each code to an exercise. The native assembler also has package-specific compatibility notes for [relocation and dispatch](../tutorial/08-assembly-tools.md#pick-the-lab-for-your-launcher) and [managed results](assembly.md#managed-results-on-the-demo-disks).

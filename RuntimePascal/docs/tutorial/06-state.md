# 6. Keep state across edit, Build and Run

[Previous chapter](05-contracts.md) · [Workshop map](README.md) · [Next chapter](07-assembly.md)

A source unit can own several kinds of data. A DLL can also borrow from another DLL or use a runtime service that outlives either. This chapter traces state through a normal Run, a code release, a compatible replacement and a cold start. You will finish with a practical explanation of what the overlays free up for your code.

## Pick near, far or local storage

Build [VARIABLES.PAS](../../examples/variables.pas). Its unit is `Vars`. The near word `count` increases by `$0100` on each call. The REU word `total` accumulates `count`.

| Action | Count after action | Total after action |
| --- | --- | --- |
| Build from source | `$0000` | `$0000` |
| Run | `$0100` | `$0100` |
| Run again | `$0200` | `$0300` |
| F6, then Run | `$0300` | `$0600` |
| F1, then Run from the new publication | `$0100` | `$0100` |

Use a near word for state touched repeatedly when the speed and small storage cost matter. A `reu word` retains the same Pascal word operations and uses the REU-backed storage path. Its loads and stores can incur transfers. Use a routine local for a value whose lifetime ends when the call returns. Build [LOCALS.PAS](../../examples/locals.pas) and [LOCALUSE.PAS](../../examples/localuse.pas) for a local-frame comparison. The caller returns `$3416`, and running it again gets a fresh frame each time. Large local frames must also fit on the 6510 stack at the call site.

Build [SHARED.PAS](../../examples/shared.pas) and [SHAREUSE.PAS](../../examples/shareuse.pas). The interface of `Shared` publishes a REU word. `ShareUse` changes it by qualified name. The first two results are `$0100` and `$0200`. If you publish the same source for `Shared` again, its declared initial state comes back and the caller returns `$0100` on its next Run. State lives with the DLL that owns the declaration.

## Use session counters for deliberate sharing

Build [COUNTER.PAS](../../examples/counter.pas) in a fresh runtime. `State.Next()` increments a word in CPU RAM, and `Far.Next()` increments a separate one in REU. Both words belong to the runtime session. The example adds their results.

- F3 twice gives `$0002` and `$0004`.
- F6 followed by F3 gives `$0006`.
- F1 rebuilds the same source. The next F3 gives `$0008`.
- A cold start, re-publish and F3 gives `$0002` again.

On ReadyOS, F7 returns to the launcher and re-entering Runtime Pascal resumes the session. You can place this round trip between two of the Runs above. `State.Read()` and `Far.Read()` show the live counters without incrementing them. Runtime helper availability follows the reachable imports in the selected DLL's dependency graph. Declarations in validated but discarded private routines don't cause a Run to fetch helpers for them.

## Hand a heap block between DLLs

Start from a cold session. Build and run [HEAPALLOC.PAS](../../examples/heapalloc.pas) for `$0101`. This is a handle to a new 513-byte block, whose slot and generation both happen to be 1 in this session. Build and run [HEAPWRITE.PAS](../../examples/heapwrite.pas). It uses that known handle and writes `$1234` at byte offset 255. Build and run [HEAPREAD.PAS](../../examples/heapread.pas). It reads back `$1234`. Try F6 and run the reader again to verify the heap is still present.

```text
heap handle  $0101
             first page       second page
             ...  [$34]       [$12]  ...
offset            255          256           a single little-endian word
```

A real program keeps the returned handle and passes it to its clients as a word. These three lab units use the deterministic handle of a fresh session so you can try each DLL independently. Publishing the reader again has no effect on the heap block. Even publishing the allocator again leaves its earlier blocks alive. Another successful allocation selects free pages and a free handle slot of its own.

| Call | Unit of each argument | Successful reply |
| --- | --- | --- |
| `Heap.Alloc(Size)` | Bytes of requested capacity | Nonzero handle |
| `Heap.Write(Handle, Offset, Value)` | Handle, byte offset, word value | Stored word |
| `Heap.Read(Handle, Offset)` | Handle, byte offset | Loaded word |
| `Heap.Free(Handle)` | Handle | 1 |

The signed heap holds 3 KiB on standalone and 1,792 bytes on ReadyOS. It allocates whole pages and checks the exact requested length. There can be up to eight live handles if the requested blocks fit. A 513-byte block takes three pages. A word access at offset 512 needs an additional byte and fails with `$0B`. A handle freed by `Heap.Free` gives `$0A` if reused. Allocation exhaustion gives `$09`. [HEAPVARS.PAS](../../examples/heapvars.pas) shows a single routine that keeps its own handle, writes and reads the block, and frees it before returning `$1234`.

When checking errors, record the order of writes. Runtime helpers can report a Run error and execution can continue through the rest of an expression. Make an explicit decision about failure before using a returned zero as if it were a successful handle or before committing a series of writes.

To see each of the three Heap errors on demand, use the [Heap diagnostics lab](../reference/diagnostic-labs.md#tell-heap-exhaustion-invalid-ranges-and-old-handles-apart). It carries a successful handle through F6, frees it, and reads both the old and new handle after the slot is reused.

## Transfer a whole buffer

Build [BULK.PAS](../../examples/bulk.pas). Its first call does the following work.

1. Allocates 768 bytes in the REU heap.
2. Writes `$1234` at byte offset 255 in the calling DLL's private 512-byte buffer.
3. Stashes the buffer into the heap starting at byte offset 127.
4. Clears the word in the buffer, then fetches 512 bytes back to the start of the buffer.
5. Reads offset 255, frees the block, and returns `$1234`.

A `Buf.Read` or `Buf.Write` takes a byte offset between 0 and 510 for the full two-byte word. `Heap.Stash` and `Heap.Fetch` take a handle, a heap byte offset, and a count of 1–512 bytes. The count starts at the beginning of the private buffer. The owner is the DLL whose code contains the call, even when another DLL is selected in the shell. That rule lets two libraries use the same offsets independently.

Standalone and compiler-backed ReadyOS page private buffers through one 512-byte working window. Bankless ReadyOS uses fixed CPU buffers. Caller code sees the same `Buf` operations in both profiles. F6 preserves a published DLL's buffer. A successful publication initializes its buffer. Write different values in two small units with the same `Buf` offsets to see the owner boundary.

In [chapter 18](18-report-buffer.md), you will pass a Heap handle between two DLLs, select one caller, and read both private Buffers. You can also follow that lab to check which bytes survive a rejected transfer.

## Follow the command through memory

```text
                 source text and editor cursor
                 │ F1                         ▲ resume editing
                 ▼                            │
                 compiler passes    ───► canonical DLL in REU
                 staged working data                 │
                                                     │ link / restore
                                                     ▼
        F6 reclaims execution pages ◄──── linked Run closure in CPU RAM
                                                     │
                                                     ▼
                                     near state, REU state, Heap and Buf
```

The editor, Build, and Run switch at command boundaries. Build uses separate parsing, emission and finalization work areas with overlays. The compiler can move intermediate records to REU when that backing is available. On the original disk, ReadyOS can open compiler files during Build. The boot-time cache disk stages its stock before the shell prompt. Run restores the selected root and reachable DLLs and can use CPU regions freed by compiler or editor work. F6 releases linked code explicitly. It leaves the canonical object and compatible live state available for another Run. [Runtime and ABI architecture](../architecture/README.md) · [Disk editions](01-editor.md#choose-the-instructions-for-your-disk)

The measured signed placement pool is 11,776 eligible CPU bytes on standalone and compiler-backed ReadyOS, and 6,656 on bankless ReadyOS. Both have 4,608 fixed bytes, with 7,168 and 2,048 borrowed bytes respectively. This is placement capacity for Run as a whole. The session has eight published DLL slots, and each DLL's fixed payload has its own 511-byte limit shared by emitted code, scratch and initial images. A measured eight-unit example compiled 176 source lines with 3,406 bytes of DLL payload in the backed profile and 2,302 in the bankless compact variant. Source lines, object payload and peak resident execution space count different things. Use your actual closure and data sizes to plan a library.

## Decide what must persist

| Lifetime | Examples | How to make it fresh |
| --- | --- | --- |
| One call | Frame locals and temporary values | Return and call again. |
| One published DLL instance | Near or REU unit variables, private arrays and strings, private Buf contents | Successfully publish or load a replacement with its initial state. |
| One Runtime Pascal session | Heap handles and data, State and Far counters | Start a cold session. Free individual heap blocks sooner when finished. |
| Across cold starts | Saved SEQ source and saved RPD object files | Update or replace the file on disk deliberately. |

Saving the compiled object saves its code and declared initial image. A heap handle or mutable unit word is live state. Build a little save/load protocol around data with a separate lifetime if your application needs it.

## Exercises and checks

| Exercise | Expected check |
| --- | --- |
| After two `Vars` Runs, visit the ReadyOS launcher and return, then Run. | The next result is `$0600` because the live near and REU variables resume. |
| Change only `total` in `Vars` to start at `$1000`. | A newly published DLL returns `$1100` and `$1300`. An F6 between the Runs preserves the running total. |
| In the heap reader, change 255 to 512 for the same 513-byte block. | Run reports `$0B`. Restore 255 and the reader still returns `$1234`. |
| In Bulk, stash only 256 bytes and fetch only 256 bytes. | Only the low byte at offset 255 survives the round trip. After the explicit zeroing in the middle, expect `$0034`. |

[Next chapter](07-assembly.md)

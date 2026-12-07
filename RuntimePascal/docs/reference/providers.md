# Runtime providers

[Reference home](README.md) · [Pascal data, state, and ownership](data.md)

Built-in names appear in source like other units. The linker gives them a typed signature, then Run activates the helpers needed by the reachable DLL closure. Compiler-generated checked accesses also use provider gates. Imports discarded with unreachable routines never request a provider.

Use the documented callable names below or a normal Pascal access such as `items[i]`. `Array` is a built-in namespace, and its low-level gates use a descriptor for the invoking DLL's private array backing.

## Counters

| Call | Result |
| --- | --- |
| `State.Read(): word` | Read the near counter. |
| `State.Next(): word` | Add one to the near counter and return the new word. |
| `Far.Read(): word` | Read the REU counter. |
| `Far.Next(): word` | Add one to the REU counter and return the new word. |

Each counter begins at zero on first use, wraps at 16 bits, and belongs to the session. It survives DLL replacement, F6 code release, and ReadyOS resume. A fresh session starts again from zero. Each DLL's owned `var` declarations have a separate lifetime.

## Heap blocks

| Call | Contract |
| --- | --- |
| `Heap.Alloc(size): word` | Allocate a zeroed block of `size` bytes. Return a session handle. |
| `Heap.Free(handle): word` | Release the block, returning 1 on success. |
| `Heap.Read(handle, offset): word` | Read a little-endian word from a byte offset. The word can cross an REU page. |
| `Heap.Write(handle, offset, value): word` | Write the word at that byte offset and return the written value. |
| `Heap.Fetch(handle, offset, count): word` | Copy 1–512 bytes from the indicated block range into the invoking DLL's buffer, beginning at buffer offset zero. Return the transferred byte count. |
| `Heap.Stash(handle, offset, count): word` | Copy 1–512 bytes from the invoking DLL's buffer, beginning at offset zero, into the indicated block range. Return the transferred byte count. |

Arguments are words. Offsets are bytes. Read and Write require both bytes to fit the block's requested length. Alloc reserves contiguous pages and tracks the exact requested byte count. The handle uses a one-based slot in its low byte and a generation in its high byte. Free invalidates the handle, and a later allocation can reuse its slot with a new generation. When generation 255 is freed, that slot retires until a fresh session. DLLs in the same session can pass their handles to each other. Code release and ReadyOS resume leave live blocks available.

The signed build has 3,072 heap bytes on standalone and 1,792 on ReadyOS, with up to eight live handles subject to space and layout. Heap storage is separate from a unit's declared REU scalars.

### Check a bulk transfer's two ranges

`Heap.Fetch` and `Heap.Stash` always use the Buffer prefix `0..count-1`. The `offset` argument starts the transfer in the Heap block at `offset..offset+count-1`. For example, a block requested with size 5 can accept offset 1 and count 4, which reaches its last byte at offset 4. The rest of its reserved REU page stays outside the requested extent.

| Request | Outcome |
| --- | --- |
| Count from 1 to 512 and the whole range is inside a live block | Copies the complete range and returns the count. |
| Count from 1 to 512 with a stale or invalid handle | `$0A` |
| Count zero with a live handle, or a range outside that live block | `$0B` |
| Count greater than the 512-byte Buffer capacity | `$0F` |

The Buffer size check runs first. Then the runtime validates the handle and Heap extent before copying. A rejected Stash preserves the Heap bytes. A rejected Fetch preserves the destination Buffer. Each successful Fetch overwrites only its requested prefix. [Check both directions in the report workshop](../tutorial/18-report-buffer.md#check-that-a-rejected-transfer-leaves-the-previous-bytes)

### Test a real page-spanning access

The packaged [HeapAlloc](../../examples/heapalloc.pas), [HeapWrite](../../examples/heapwrite.pas) and [HeapRead](../../examples/heapread.pas) examples deliberately share the first session handle. In a fresh session, build and run them in that order. Allocation yields `$0101`. The write and read use offset 255 in a 513-byte block, so the low and high bytes occupy different pages. The reader yields `$1234`. In reusable code, retain the handle returned by Alloc and pass that value between DLLs.

## Per-DLL buffer

| Call | Contract |
| --- | --- |
| `Buf.Read(offset): word` | Read an unaligned little-endian word at byte offset 0–510. |
| `Buf.Write(offset, value): word` | Write that word and return its value. |

A reachable Buffer call gives its owning DLL a private 512-byte Buffer. It belongs to the DLL containing the call even when reached from another selected root. The backing can move between CPU RAM and REU according to host mode. F6 preserves its contents, as does ReadyOS resume. Successful publication of that slot starts with a zeroed Buffer, and a rejected candidate leaves the previous Buffer intact. A shared Heap handle keeps its session lifetime across a DLL replacement. [Observe the three lifetimes](../tutorial/18-report-buffer.md#check-what-survives-publication-and-freeing-the-block)

[Bulk](../../examples/bulk.pas) allocates a block, writes a word at buffer offset 255, stashes 512 bytes there, clears the word, fetches the block range, and reads `$1234` back. The transfer validates the range before copying.

## Low-level scalar array gates

Use these gates to inspect the representation of a simple private array. Ordinary indexed Pascal source is the usual way to access an array declared with explicit bounds, an initializer or another owner's storage. The compiler can choose the correct typed operation and pass its checked access information.

| Call | Operation |
| --- | --- |
| `Array.ReadB(shape, index): byte` | Read one byte. |
| `Array.ReadW(shape, index): word` | Read one little-endian word. |
| `Array.WriteB(shape, index, value): byte` | Write one byte and return the stored value. |
| `Array.WriteW(shape, index, value): word` | Write one little-endian word and return the stored value. |

The descriptor word has the base byte offset in its low byte and the maximum zero-based index in its high byte. The selected read or write determines the element width. An index greater than the maximum gives `$16`. In [ARRAYMEM.PAS](../../examples/arraymem.pas), `ReadW($7F00, 127)` reads the last word in the page, at byte offsets `0 + 2 * 127 = 254` and `255`. `WriteW` adds one. F3 from a fresh publication returns `$0001`. F6 followed by F3 returns `$0002` from the same backing. This storage is separate from the buffer owned through the `Buf` gates.

### Reject a bad scalar write or descriptor

The four scalar gates accept word arguments. `Array.WriteB` checks that the supplied word fits in a byte before storing it. The runtime also validates the full extent described by `shape`. A word array with base byte offset 1 and last index 127 would need its last word at offsets 255 and 256, beyond the one-page backing used by these gates.

Save and build this unit as `BYTEGATE.PAS`.

```pascal
unit ByteGate;
interface
function Value: byte;
function Last: byte;
function Narrow(Reading: word): byte;
function BadShape: word;

implementation

function Value: byte;
begin
  Exit(Array.WriteB($FF00, 255, $A5))
end;

function Last: byte;
begin
  Exit(Array.ReadB($FF00, 255))
end;

function Narrow(Reading: word): byte;
begin
  Exit(Array.WriteB($FF00, 255, Reading))
end;

function BadShape: word;
begin
  Exit(Array.ReadW($7F01, 0))
end;

end.
```

1. Use **Ctrl-F `LAST`** for **`$00`** from the new unit's private backing. Press **F3** for **`$A5`**. The write reaches byte 255, the last byte of its page.
2. Use **Ctrl-F `NARROW`** with hex argument **`0100`**. Expect **`ERROR $16 0000`**. The value 256 is outside the byte range. **Ctrl-F `LAST`** still gives **`$A5`**.
3. Use **Ctrl-F `BADSHAPE`** for **`ERROR $16 0000`**. Even index 0 is rejected because the descriptor's full extent would cross the page. Press **F6**, then use **Ctrl-F `LAST`** to see **`$A5`** after code restoration.

### Wider checked accesses in a DLL's import list

These compiler-generated entries implement the extended array and reference ABI. The names can appear in object metadata when the source uses typed selectors. The compiler supplies the base and operation mode, last index, index, and value word. A read supplies zero for the value word.

| Entry | Argument words | Result |
| --- | ---: | --- |
| `Array.ReadXB` | 4 | `byte` |
| `Array.ReadXW` | 4 | `word` |
| `Array.WriteXB` | 4 | `byte` |
| `Array.WriteXW` | 4 | `word` |

Application routines use a typed subscript in Pascal or a checked reference helper such as `.loadref` in Assembly. These source forms generate the owner, width, and bounds data for the runtime.

For example, `Length(Text)` for a bounded string stored in a variable reads the length byte at descriptor index zero. A source-level access to the first character uses index one. A literal length can be computed at Build without importing that gate. [String indexing](data.md#bounded-strings) · [Object import records](../architecture/objects.md#traditional-seq-layout) · [Checked Assembly helpers](assembly.md#owned-state-references-and-typed-values)

## Faults and checking

Failing provider operations return zero and record the first runtime error for the Run command. A read of legitimate zero data can also return zero, so check the shell or editor status during diagnosis. In particular, `$09` means no suitable Heap reservation, `$0A` means a stale or invalid handle, `$0B` means an invalid Heap size or range, and `$0F` means a buffer range violation. [Reproduce the three Heap errors](diagnostic-labs.md#tell-heap-exhaustion-invalid-ranges-and-old-handles-apart) · [Full status table](editor.md#diagnostics)

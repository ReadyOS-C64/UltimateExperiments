# Runtime providers

[Reference home](README.md) · [Pascal data, state, and ownership](data.md)

Built-in names appear in source like other units. The linker gives them a typed signature, then Run activates the helpers needed by the reachable DLL closure. Compiler-generated checked accesses also use provider gates. Imports discarded with unreachable routines never request a provider.

Use the documented callable names below or a normal Pascal access such as `items[i]`. `Array` is a built-in namespace, and its low-level gates carry an encoded owner and bounds chosen by the compiler.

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

Arguments are words. Offsets are bytes. Read and Write require both bytes to fit the block's requested length. Alloc reserves contiguous pages and tracks the exact requested byte count. Free invalidates the handle, and a later allocation can reuse its slot with a new generation. Use handles from the same live session. DLLs can pass or share them, and code release or ReadyOS resume leaves live blocks available.

The signed build has 3,072 heap bytes on standalone and 1,792 on ReadyOS, with up to eight live handles subject to space and layout. Heap storage is separate from a unit's declared REU scalars.

### Test a real page-spanning access

The packaged [HeapAlloc](../../examples/heapalloc.pas), [HeapWrite](../../examples/heapwrite.pas) and [HeapRead](../../examples/heapread.pas) examples deliberately share the first session handle. In a fresh session, build and run them in that order. Allocation yields `$0101`. The write and read use offset 255 in a 513-byte block, so the low and high bytes occupy different pages. The reader yields `$1234`. In reusable code, retain the handle returned by Alloc and pass that value between DLLs.

## Per-DLL buffer

| Call | Contract |
| --- | --- |
| `Buf.Read(offset): word` | Read an unaligned little-endian word at byte offset 0–510. |
| `Buf.Write(offset, value): word` | Write that word and return its value. |

A reachable buffer call gives its owning DLL a private 512-byte buffer. It belongs to the DLL containing the call even when reached from another selected root. The backing can move between CPU RAM and REU according to host mode. F6 preserves its contents, as does ReadyOS resume. Successful publication of that slot starts with a zeroed buffer, and a rejected candidate leaves the previous buffer intact.

[Bulk](../../examples/bulk.pas) allocates a block, writes a word at buffer offset 255, stashes 512 bytes there, clears the word, fetches the block range, and reads `$1234` back. The transfer validates the range before copying.

## Faults and checking

Failing provider operations return zero and record the first runtime error for the Run command. A read of legitimate zero data can also return zero, so check the shell or editor status during diagnosis. In particular, `$09` means no suitable Heap reservation, `$0A` means a stale or invalid handle, `$0B` means an invalid Heap size or range, and `$0F` means a buffer range violation. [Full status table](editor.md#diagnostics)

# Phase ownership and memory profiles

[Architecture index](README.md)

The work area beginning at `$4000` changes owner as the shell moves between Edit, Parse, Emit, Run, and Disk. All five commands have their own code and scratch requirements. The resident shell holds the state each command needs to leave behind, including the live unit directory, the source's logical length, and the editor’s caret and search query.

```text
           resident shell, phase dispatcher and registry
                  │          owns handoff          │
                  └──────────────┬─────────────────┘
                                 ▼
                      CPU phase window at $4000
                ┌───────┼────────┼────────┼───────┐
                ▼       ▼        ▼        ▼       ▼
               Edit    Parse    Emit     Run     Disk

   CPU overlays         REU backing            IEC device
   working code         overlay seed           source SEQ files
   scratch data         source extension       canonical .RPD files
   linked units         canonical DLLs         Assembly macro SEQ files
                       allocated state
```

## Follow an F1 Build

1. **Save the context and open the compiler map.** The resident Build entry resets the previous diagnostic, records the incoming 6510 memory configuration, and makes the compiler's RAM under BASIC visible. A source line in the editor keeps its logical byte offset even when its bytes move.
2. **Load and parse.** Parse reads unit declarations and records interface order. The leading `assembly` keyword selects native Assembly routine bodies. Otherwise the shared declarations lead into the Pascal parser. The live registry provides signatures during type checking. The parser records source positions for import and interface diagnostics.
3. **Describe the bodies.** Pascal records expressions, statement boundaries, local calls, variable uses and frame requirements. An eight-body table retains the interface and private routine summaries. Assembly has its own encoder, layout and fixup descriptions. The source language gets resolved at Build time.
4. **Emit and finalize.** Emit traces roots from public exports, so a private helper can disappear with its imports and temporary data. Native branches can need a wider layout pass. The finalizer stores code, scratch, initializer data and the metadata needed to relocate the object.
5. **Validate and publish.** Link checks the complete candidate, resolves imports and verifies dependency edges and replacement compatibility. Only a successful candidate changes the registered unit. Parse error, Emit limit, malformed payload or Link rejection returns to the shell with an error. The earlier unit stays available throughout.
6. **Return to the editor or shell.** F1 in Edit resumes the editor and reports `BUILT` or a numeric error. A diagnostic tied to the new source can move the caret to its byte offset. Editing and publishing are separate from saving the source.

The source file loader follows the same broad pattern. It receives and validates bytes in scratch, then commits a normalized buffer with a terminating zero in memory. The saved SEQ file carries the text bytes without that terminator. Tabs become spaces and line endings become PETSCII carriage returns. The source limit applies after normalization.

## Pascal overflow and the routine archive

The ordinary Parse path stores compiler records in parallel CPU tables. The parser tracks up to 176 term and 160 statement records in this workspace. Short units use it directly and avoid the archive cost. A backed build can retry with per-routine records when the aggregate table fills after earlier routines have used it. It preserves unit-wide call keys and body summaries, and Emit restores the live routine records that it needs. The branch mode lane records widening decisions between Emit passes.

The same physical tables impose the per-unit ceiling on bankless ReadyOS. A single, very large routine must still fit its routine tables in a backed session. Source capacity, statement capacity, import capacity and object payload capacity are independent. A short source can legitimately run out of one of the other budgets.

The assembler expands macro invocations before its layout iterations. The expanded view and diagnostic position mapping let layout iterate over the same source. The first layout assumes short forms for dotted branches. The next pass checks their signed displacements against the complete layout and widens the ones that need it. Widening can move a second target out of range, so layout repeats until no further branch widens. Local routines reachable from actual code or retained address tables feed emission. Assembly and Pascal each finish in the same object format and publication machinery.

## Backing and placement

| Signed profile | Source text limit | Eligible linked code placement | Session Heap |
| --- | ---: | ---: | ---: |
| Standalone with 128 KiB REU | 5,375 bytes | 11,776 bytes | 3,072 bytes |
| ReadyOS with its app bank and a claimed compiler bank | 5,375 bytes | 11,776 bytes | 1,792 bytes |
| ReadyOS with its app bank only | 2,303 bytes | 6,656 bytes | 1,792 bytes |

All three profiles have eight directory slots and a maximum payload of 511 bytes per DLL. The placement totals count distinct eligible CPU pages. The allocator can use 4,608 bytes of fixed placement plus up to 7,168 borrowed bytes with compiler backing. Bankless ReadyOS has 2,048 borrowed bytes. The directory has 27 placement entries, some of which describe page pairs. The number of entries and the number of physical pages describe different constraints.

The verified stress example fills all eight slots with units of 22 source lines each. The 176-line backed variant used 3,084 bytes of source and 3,406 bytes of object payload. The 176-line bankless variant used 2,892 bytes of source and 2,302 payload bytes. Source shape and emitted size determine how much a session can hold. Expressions, named imports, metadata, initializers and relocations can reach their limits independently.

One additional constraint lies in REU. Bankless ReadyOS has a shared extension pool of four pages, represented as eight half-pages. Eligible extensions with a prefix of at most 128 bytes can use halves. A full extension takes a whole page. Four full extensions exhaust that pool even when directory slots remain available. Profiles with compiler backing have an overflow mechanism.

## Source and runtime coexistence

The first nine source pages begin at `$8000`. With compiler backing, Edit and Disk can use twelve extra pages beginning at `$8900`. Parse and Run need that aperture for compiler helpers or linked DLLs. The resident dispatcher parks the populated extension and its terminator in REU while those phases own the space. On Edit or Disk entry it reclaims any overlapping linked pages, then restores the bytes.

A long-source Parse can map parked source into an idle section of the arena beneath BASIC, while preserving the prior owner through a scoped exchange. Diagnostics refer to logical source offsets. Code that changes a processor mapping or writes into one of these ranges without using the corresponding phase path can violate both ownership contracts.

On entering Run, the resident code installs the small runner and activates the required providers and modules. When another phase needs borrowed placement pages, it parks any live DLL whose current image overlaps those pages. The permanent directory and cached canonical object let the next Run bind the gate again. Declared mutable state has a separate backing and lifetime.

### What the cache actually saves

- **Tool seed and decoded tool cache.** A packed seed can be staged and decoded when an overlay is cold. With a compiler backing extent, a decoded tool can be reused while valid. Re-entering the active phase can skip loading altogether. Disk is also an overlay.
- **Canonical object cache.** This independent REU cache holds the object the compiler emitted or the disk loader verified. It reconstructs executable code as needed and retains the original relocation operands.
- **Runtime providers.** Activation combines demand from the reachable DLL graph. Some provider code is resident, while larger slices can be mounted only for a root that needs them.
- **Source and mutable state.** The editor parks long source when its extension window changes owner. Buffer, Heap, aggregate and scalar state use their own backing and ownership rules.

A checked stock disk read can dominate warm Build time on a bankless host. Treat first Build, repeated Build, tool cache recovery and Run activation as separate cases in a stopwatch. Include disk I/O, DMA size and host profile in any reported number.

[DLL lifecycle](library.md) · [ReadyOS ownership and debugging](readyos.md)

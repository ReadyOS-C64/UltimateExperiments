# Phase ownership and memory profiles

[Architecture index](README.md)

The work area beginning at `$4000` changes owner as the shell moves between Edit, Parse, Emit, Run, and Disk. The resident shell outlives those images. It holds the dispatch code and keeps the live unit directory, source length, caret and Find query available across commands. The active phase identifies the code in the window, even while the shell is waiting for a key.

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

## When the window changes hands

The resident dispatcher compares the requested phase with `active_overlay`. A matching phase can enter immediately. On a change, the dispatcher first synchronizes ownership of any extended source. For an incoming phase other than Run, it parks DLL placements in the ranges the phase needs and invalidates transient Run providers when required. It then transfers or decodes the incoming image and calls its entry. The old Edit, Compile, Run, or Disk entry has already yielded to resident code. This makes a single window safe to reuse synchronously.

| Trigger | Sequence of requested phases | What happens at the boundary |
| --- | --- | --- |
| Ctrl-E, Ctrl-G from the shell, or a text entry key | Edit | Restore the source extension if necessary. Start the editor or move to the stored diagnostic position. Cursor movement and Find stay in Edit. |
| F1 from the shell | Parse → Emit → resident Link | Shift long source to its compiler backing. Parse leaves declarations and body descriptions for Emit. A Parse error stops before Emit. Successful Emit passes its candidate to Link for validation and publication. |
| F1 from Edit | Edit → Parse → Emit → resident Link → Edit | The editor yields before compilation. The shell always requests Edit for the result, including after a Parse, Emit or Link failure. |
| F3 from the shell | Run | Validate selection and scalar entry first in the resident shell. A rejected entry can return before fetching Run. Activate dependencies and execute the native entry. The shell usually keeps Run active for the next F3. |
| F3 from Edit | Edit → Run → Edit | The editor yields, Run supplies the result or status, and the shell re-enters the editor to restore its view and repaint the footer. |
| Ctrl-F from the shell | Disk → Run | Disk owns the prompt for a named export and arguments. A successful selection enters Run. Cancelling stops in the prompt phase. Ctrl-F inside Edit goes to Find. |
| F2, F4, Ctrl-K or a DLL disk command | Disk | Restore long source where applicable. Use IEC for the selected source or object operation. Ctrl-K from Edit requests Edit again after the save. |
| F6, Ctrl-R, Ctrl-U, F8, or Ctrl-W from the shell | Resident operation | Release linked RAM, park one DLL, remove a unit, change selection, or list the directory. These operations can change the library with the current window image still installed. |
| F7 or Ctrl-B from ReadyOS | Resident suspend | Park execution pages and stage the app snapshot. On resume the shell invalidates the active-phase marker and fetches the next requested image. |

Link is resident and uses additional checked tools where needed. It has no phase number of its own. Returning to the shell does not by itself reload the window. For example, a successful shell F1 usually leaves Emit active. The next F1 still requests Parse first, so a **warm Build** can reload both main images even when it benefits from their REU caches.

```text
Editor F1          Parse result    Emit result     Link outcome      Editor again
   yield ────→ resident → Parse ────→ Emit ────────→ publish ────────→ redraw
                            │             │             │
                            └─ error ─────┴── error ─────┴──────────→ redraw

Editor F3          Root and entry check       Native execution      Editor again
   yield ────→ resident ───────────────→ Run → gates → return ─────→ redraw
```

[Resident dispatcher and Build entry](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/src/resident.asm) · [Shell and editor handoffs](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/src/standalone.asm) · [ReadyOS suspend](readyos.md#cold-entry-suspend-and-re-entry)

## Main images, helper packets and caches

Keeping the requested phase active reuses the installed CPU code. On a phase change, a valid decoded cache lets the loader DMA an uncompressed image straight from REU to `$4000`. If the decoded cache is unavailable, the loader reads the packed seed to a staging address and decodes it in CPU RAM. With compiler backing, it writes that newly decoded image back to REU and marks the cache valid. Run reads its raw 127-byte image directly from the primary extent.

| Main image | Standalone seed | Standalone decoded fetch | ReadyOS seed | ReadyOS decoded fetch with backing |
| --- | ---: | ---: | ---: | ---: |
| Edit | 1,376 B | 1,787 B | 1,375 B | 1,784 B |
| Parse | 3,105 B | 4,054 B | 3,041 B | 4,036 B |
| Emit | 2,896 B | 4,154 B | 2,775 B | 4,209 B |
| Run | 127 B raw | 127 B raw | 127 B raw | 127 B raw |
| Disk | 1,184 B | 1,452 B | 1,166 B | 1,421 B |

These are main-image lengths from the signed PRG descriptors and cache symbols. A seed load includes the decoder's CPU work, and making a new decoded cache adds a write in the opposite direction. The table excludes source parking, Parse helpers, Assembly subtools, checked stock reads, Publish, and DLL or provider activation. Warm reads can move **more bytes** per image than the packed path while saving decode time.

- **Cold boot with backing.** The bootstrap installs the immutable seeds in REU and prepares the backed Edit cache and Parse helper caches at startup. Main Parse, Emit and Disk caches can be populated on use. The first command therefore need not be the first time its code has been decoded.
- **Backed ReadyOS.** Like standalone, it can retain the decoded main images and displaced compiler records. Its optional work bank is owned by the application and stays allocated across a normal launcher return. The app's primary snapshot bank holds a separate set of resources.
- **Bankless ReadyOS.** Edit, Parse, Emit, and Disk still start from packed REU seeds when the active window changes. The resident fallback Parse support keeps some helper regions in CPU RAM. Other packets can come from the signed disk or, where supported and verified, from a scoped REU cache. This profile retains the canonical DLL cache even though it lacks the extra compiler bank.
- **Parse helper reloads.** Loading Parse also makes its scanner and lookup helpers available. The backed loader restores displaced helper ranges from the compiler bank. If a DLL placement has used the app-managed high RAM above the ReadyOS shim, the load includes the affected high Parse code. The bankless path expands its packed scanner and lookup seed and uses its resident helper set.
- **Feature-specific workers.** A phase may need further tools after entry. Examples include Assembly macro expansion, layout and typed call verification, private ordinal compilation and aggregate Record handling. The signed build uses checked packaged stocks for some of these workers. For example, `RPTYPE` supplies the ReadyOS typed qualifier. A valid packet in a supported REU cache can avoid opening the file. A cache miss or a workspace conflict can require an IEC read. This read is a subtool operation, independent of which main phase owns `$4000`.

[Overlay unpack and cache writeback](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/src/compilerunpack.asm) · [Cold seeding](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/src/bootstrap.asm) · [Assembly helper loader](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/src/asmemit.asm)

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

On a paged Parse retry, each completed routine writes its live columns to an archive slot before the CPU tables are cleared for the next routine. The slot reserves `$0A00` bytes. There are nine byte-per-term columns and six byte-per-statement columns, so a routine at both table limits uses `9 × 176 + 6 × 160 = 2,544` archived bytes. DMA transfers only the initialized prefix of each column. The Emit walk restores the current routine into those CPU tables and can write back updated branch modes if relaxation needs another pass. The archive is for the current Build and can be reused by backed Edit once that Build returns.

The assembler expands macro invocations before its layout iterations. The expanded view and diagnostic position mapping let layout iterate over the same source. The first layout assumes short forms for dotted branches. The next pass checks their signed displacements against the complete layout and widens the ones that need it. Widening can move a second target out of range, so layout repeats until no further branch widens. Local routines reachable from actual code or retained address tables feed emission. Assembly and Pascal each finish in the same object format and publication machinery.

[Routine archive and DMA columns](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/src/termarchive.asm) · [Canonical objects and relocation](objects.md)

## Backing and placement

| Signed profile | Source text limit | Eligible linked code placement | Session Heap |
| --- | ---: | ---: | ---: |
| Standalone with 128 KiB REU | 5,375 bytes | 11,776 bytes | 3,072 bytes |
| ReadyOS with its app bank and a claimed compiler bank | 5,375 bytes | 11,776 bytes | 1,792 bytes |
| ReadyOS with its app bank only | 2,303 bytes | 6,656 bytes | 1,792 bytes |

All three profiles have eight directory slots and a maximum payload of 511 bytes per DLL. The placement totals count distinct eligible CPU pages. The allocator can use 4,608 bytes of fixed placement plus up to 7,168 borrowed bytes with compiler backing. Bankless ReadyOS has 2,048 borrowed bytes. The directory has 27 placement entries, some of which describe page pairs. The number of entries and the number of physical pages describe different constraints.

The verified stress example fills all eight slots with units of 22 source lines each. The 176-line backed variant used 3,084 bytes of source and 3,406 bytes of object payload. The 176-line bankless variant used 2,892 bytes of source and 2,302 payload bytes. Source shape and emitted size determine how much a session can hold. Expressions, named imports, metadata, initializers and relocations can reach their limits independently.

One additional constraint lies in REU. Bankless ReadyOS has a shared extension pool of four pages, represented as eight half-pages. Eligible extensions with a prefix of at most 128 bytes can use halves. A full extension takes a whole page. Four full extensions exhaust that pool even when directory slots remain available. Profiles with compiler backing have an overflow mechanism.

## Source ownership by phase

The first nine source pages begin at `$8000`. With compiler backing, Edit and Disk can use twelve extra pages beginning at `$8900`, through `$94FF`. A source of up to `$08FF` text bytes and its terminal zero fits in the first nine pages, so it gives the dispatcher no extension to move.

| Requested phase | Owner of a populated extension | Exact transfer trigger |
| --- | --- | --- |
| Edit or Disk | Contiguous CPU source at `$8900` | If parked in REU, park overlapping linked DLL pages first, then fetch the occupied source pages. |
| Parse, Emit, or Run | Compiler REU source backing | If contiguous in CPU RAM, save the occupied source pages, including the page containing the terminal zero. These phases can reuse the old CPU aperture. |
| Another phase in the same row | Current owner | Leave the extension where it is. Parse → Emit therefore needs no extension handoff. |

For a 3,000-byte source, the extension occupies three pages. Edit → Parse does one 768-byte C64-to-REU transfer for the extension at the phase boundary. Emit inherits that parked representation. Reopening Edit requires the matching 768-byte REU-to-C64 restore. Additional Parse and Emit transfers depend on the frontend and its needs.

Backed Pascal Parse reads the contiguous prefix directly. It exchanges a portion of the aggregate arena with REU to preserve its runtime owner, then makes parked source bytes visible from CPU `$AA00` onward. The signed standalone map preloads up to nine extension pages and uses the last of those pages at `$B200` as the cache for the remaining logical pages. Backed ReadyOS uses a single page at `$AA00` for the whole extension, fetching a different logical page as needed. Both use logical source offsets so diagnostics still point to the editor's text. The compiler returns the arena loan after Parse, including after a retry or a failure, before entering Emit. The Assembly body reader can fetch one parked source page into `$5500` when it crosses a logical page boundary.

The backed editor can also claim reusable compiler space on the first text change, rather than fetching it for every keystroke. On the first insertion or deletion it exchanges its aggregate arena with REU and holds that loan during Edit. It restores the displaced runtime bytes before yielding to the resident shell for Build, Run or another command. Ordinary navigation and Find use the editor's own state.

[Source extension switch](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/src/sourceswap.asm) · [Pascal source mapping](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/src/parsearena.asm) · [Editor and parser arena loans](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/src/editarena.asm)

## What a Run reacquires

The raw runner image is only the entry and exit code for Run. Once the selected export passes the resident checks, Run activates the transitive closure of its DLL slots. It restores only parked members of that graph, checks their REU objects, chooses CPU placement, reapplies relocations and retargets the stable gates. It also activates the provider slices required by that closure. A warm root can reuse a recorded runnable closure while its placements and providers remain valid. Runtime operations such as REU array or Heap access can still issue their own DMA.

Which code must be reclaimed depends on the next phase. In the signed layout, `$4300–$48FF` includes three pairs available during Run. The initial Edit load reaches into the two pairs beginning at `$4300` and `$4500`, as does Disk. Parse and Emit reclaim all three pairs and can also use the helper and compiler arenas, with source and table occupancy checked separately. A later subtool can claim further pages. Reclaiming a linked range parks its affected DLL and turns those gates inactive. Its canonical code is already in REU from publication, ready for relinking.

| Data or code | Where its lifetime lives | Effect of switching to Edit, Parse, Emit or Disk |
| --- | --- | --- |
| Directory, signatures, dependency bits, selection and gate addresses | Resident CPU data | Continue to identify the live library. |
| Canonical object bytes | Per-slot REU entries, with shared or backed extension space | Remain available for verified restore and disk saving. |
| Linked native bytes and private image scratch | Claimed CPU execution pages | An overlapping image can be parked and rebuilt from its canonical bytes. Scratch in that image follows the placement. |
| Working unit scalars and owned aggregates | Separate CPU or REU state according to the declaration | Checked loans return displaced values before Run. Successful replacement creates the new unit's declared state. |
| Buffer and Heap working bytes | Per-unit Buffer and session Heap backing | Provider code can be evicted independently. The active Buffer owner and dirty data follow the Buffer handoff. Live Heap handles remain valid across normal phase switches. |
| Hardware stack, parameters and invocation locals | The running call and its frame | The call completes before the shell switches. New calls build new frames. |

For a quick distinction, run a near/REU counter DLL, press F6, and run it again. F6 clears linked placements and runnable marks, so the second F3 restores the object from REU even if the 127-byte runner is still active. The declared counter advances from its current value. If the next operation were F1, it would use the same resident directory to resolve imports while borrowing code pages for the compiler.

[Run and closure activation](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/src/cache.asm) · [Provider invalidation](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/src/runproviders.asm) · [Library state and replacement](library.md)

## What to count in a trace

Record the starting phase, whether the app has compiler backing, and whether the source extension is parked. Watch `overlay_load` and the descriptor alongside `$DF01`, the REU command register. `$90` saves to REU, `$91` fetches to CPU, and `$92` exchanges the two ranges. Trace each group's address, size and purpose. Source movement, main-image loads, helper loads and runtime activation can all occur during one resident command. Count IEC file activity separately from REU DMA.

An isolated main-image DMA is only part of the cost. A cold CPU decode, archive spill, or checked stock disk read can cost more than the image load itself. Compare a shell F1 and an Edit F1 with their own start and end points, then isolate a warm F3 and an F6 → F3 restore if you need compiler and runtime figures side by side.

[DLL lifecycle](library.md) · [ReadyOS ownership and debugging](readyos.md) · [Measured Build and call performance](timing.md)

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

- **Cold boot with backing.** The bootstrap installs the immutable seeds in REU and prepares the backed Edit cache and Parse helper caches. Standalone also decodes the main Parse and Emit images from those seeds into their existing REU work extents before the prompt. It prepares the Disk cache on use.
- **Backed ReadyOS.** Like standalone, it can retain the decoded main images and displaced compiler records. Its optional work bank is owned by the application and stays allocated across a normal launcher return. The app's primary snapshot bank holds a separate set of resources.
- **Bankless ReadyOS.** Edit and Disk start from packed REU seeds when the active window changes. The earlier published disk also decodes Parse and Emit at phase entry. The resident fallback Parse support keeps some helper regions in CPU RAM. The earlier published disk supplies some packets on demand. The diskless build reads those packets from its stock bank. This profile retains the canonical DLL cache even though it lacks the extra compiler bank.
- **Parse helper reloads.** Loading Parse also makes its scanner and lookup helpers available. The backed loader restores displaced helper ranges from the compiler bank. If a DLL placement has used the app-managed high RAM above the ReadyOS shim, the load includes the affected high Parse code. The bankless path expands its packed scanner and lookup seed and uses its resident helper set.
- **Feature-specific workers.** A phase may need further tools after entry. Examples include Assembly macro expansion, layout and typed call verification, private ordinal compilation and aggregate Record handling. The signed diskless build stages or admits all required packets at startup. For example, `RPTYPE` supplies the ReadyOS typed qualifier from the stock bank. The previously published disk could open a packet file on demand after a cache miss or a workspace conflict.

[Overlay unpack and cache writeback](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/src/compilerunpack.asm) · [Cold seeding](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/src/bootstrap.asm) · [Assembly helper loader](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/src/asmemit.asm)

### Boot-time system stock

[RP-OVL-01](../requirements.md#no-code-loads-from-disk-after-startup) requires the cold launcher to admit all system code before showing the ready prompt. The development build uses REU bank 2 for standalone and a separate app-owned bank for ReadyOS. Boot checks the host identifier, exact stream length, and checksum. After admission, a phase can restore a packet or a range of its pages by REU DMA into the same CPU loan its original loader used. The worker's existing packet checks still run before activation. The optional decoded ReadyOS compiler work bank continues to hold short-lived compiler state. ReadyOS keeps its app-owned allocations across a normal suspend and resume.

The ReadyOS archive holds linked, decoded main Parse and Emit images. Boot admits them with the rest of the archive. Phase entry DMAs the exact linked image to the window and runs the usual phase handoff. The same checkout works with or without the optional compiler work bank. The archive reserves 33 pages (8,448 bytes) for these images. The launcher omits duplicate packed Parse and Emit bodies. The Parse scanner, comparison helper and feature-specific workers still have their own checkout paths.

Standalone compresses the state declaration and string index routines in its resident tail. The cold decoder restores that tail from the already loaded PRG before the shell prompt. Both routines execute at their linked CPU addresses.

The named ordinal compiler borrows the CPU coordinator workspace beginning at `$E000` from the checked `RPOPAR` packet at auxiliary archive pages `$50–$59`. With checked counted loops enabled, the same gateway verifies and exchanges the `RPOSYN` worker with the fixed-array rows at `$FC00–$FDFF`. Parse returns the rows before reading the endpoint expression. Generate returns them through its scoped exit on success or compiler error. The REU packet remains available after ReadyOS resume. [Named compiler checkout](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/build_support/stock/ordinal-types/ordinal-public-link-scope.asm) · [Counted-loop exchange](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/build_support/stock/ordinal-types/ordinal-loop-public-scope.asm)

The optional array domain previews use the checked `RPOARR` packet at auxiliary archive pages `$5A–$63`. Parse borrows the coordinator aperture under KERNAL while reading the bounds. The resident gate restores the borrowed pages and CPU port before the existing parser stores the inclusive shape. Emitted arrays use the normal Run bounds checks. [Bounds worker](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/build_support/stock/ordinal-types/ordinal-array-domain.asm) · [Scoped checkout](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/build_support/stock/ordinal-types/ordinal-public-link-scope.asm)

The enum-array preview keeps the index type's owner in Parse metadata. At each Pascal routine, it clears the eight frame owner cells at `$5049–$5050` and restores 46 bytes of frame callbacks at `$5051–$507E` from `RPOARR`. The callbacks use the local Parse workspace until the return-flow pass can reuse it. The next routine restores the callbacks before allocating its locals. Emit uses the ordinary numeric origin and element count after Parse validates the index type. [Frame callbacks](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/build_support/stock/ordinal-types/ordinal-array-frame.asm)

Checked `Succ` and `Pred` use `RPOSTP` at auxiliary pages `$64–$6D`. Parse restores the coordinator workspace before entering the normal operand parser and borrows it again to finish the term. Generate emits the operand once before checking out the bound and arithmetic worker. The Parse entry checks the remaining hardware stack before a nested checkout and reports `$03` when it cannot safely continue. [Step coordinator](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/build_support/stock/ordinal-types/ordinal-step-coordinator.asm) · [Grouped replay](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/tests/ordinal_steps_vice.py)

The private ordinal reference preview uses `RPOVAR` at auxiliary pages `$6E–$77`. The same checked coordinator aperture serves Parse and Generate. Parse retains the source descriptor alongside the existing scalar reference slot, then uses it to match the actual and tag writes. Generate reads the tag and emits a guard before the pointer store. When the step or array packet already holds the coordinator aperture, it reads an ordinal formal within that checkout. Each checkout restores the previous compiler span before normal parsing or emission continues. [Reference packet builder](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/build_support/stock/ordinal-types/ordinal_private_var_stock.py)

The ReadyOS Record and signature Parse loan uses a decoded stock packet. It begins with a checked two-page installer and a table of exact CPU destinations. On Build, the installer verifies the remaining 48 pages before writing any worker bytes. With a stock mirror, the REU compares each staged page against its admitted copy. Without a mirror, the 6510 checks the complete payload against the linked checksum. It DMAs each span to its original loan. For RAM under I/O, it arms the REU with interrupts masked, maps in RAM, and triggers the transfer by writing back the existing byte at `$FF00`. It restores the CPU memory map and interrupt state after DMA. The existing Parse return paths restore the borrowers' earlier contents. This checkout works without the optional compiler work bank.

The initial ReadyOS Record workspace for Pascal and Assembly can also come from decoded boot stock. In the optional compiler bank, `RPASMH` occupies pages `$11–$2A` and includes the checkout gate, Record workspace, and Array helpers. Build saves the existing workspace before running the gate in the idle nested Record input area at `$5900`. It checks both linked worker seals before invoking the decoded compiler. ReadyOS without the optional bank decodes its packed Record workspace from the app's primary REU bank.

With a spare physically backed ReadyOS bank, cold boot verifies the linked checksums and pins the 48 Record and signature payload pages, 14 Record workspace pages, one Array helper page, and 16 nested Record compiler pages. The mirror occupies pages `$69–$98`, `$1C–$2A` and `$40–$4F`. The ReadyOS allocator records it as app-owned. The primary directory publishes the mirror's bank number after all four spans pass admission. Build can then use the REU's byte-by-byte VERIFY command for those spans. The workspace gate also checks its linked footers. A mismatch aborts Build before publication. The 256 KiB layout and sessions without a free work or mirror bank use software checks. Suspend and resume preserve the admitted copies. The mirror uses 20,224 bytes of its reserved 64 KiB bank and adds zero disk reads to startup.

Each ReadyOS Pascal or Assembly Build checks out the nested Record compiler directly from the admitted `RPNEST2` span. It stages a contiguous row in CPU RAM and validates the row against the pinned mirror before transferring it to its compiler loan. Without the mirror, it checks the row using the linked software checksums. It also checks the final packed compiler portion before using it. The temporary Assembly macro map remains available as workspace. The disposable cold loader uses one page at `$8000` as a transfer buffer before the editor source initializes.

The optional `RECORD_VALUE_SELECTORS=1` build admits a checked `RPRSEL` page in the auxiliary stock bank. It supports scalar field selection from local Record value results, such as `MakeRow(1).Position.X`. Before entering the native Build, the shell saves the bytes at `$0200–$026F` and `$02A7–$02F6` to scratch page `$3C` of that bank. It installs and verifies both workers while leaving the KERNAL keyboard, timer and IRQ workspace between the two loans intact. Parse records the field against one call snapshot. Emit evaluates that call once, extracts the chosen field and releases the snapshot. The shell returns both borrowed spans after Build, including failure. ReadyOS restores the shell image before returning from its own compiler loan.

When the public ordinal ABI is enabled with Record selectors, the combined build keeps the selector preparation and cleanup in the checked shell report packet `RPORPT`. The report loader restores its Link validator loan before entering the compiler and again after cleanup. Parse borrows through `$0276` to hold a return continuation. Standalone also extends Emit through `$02FB` for the native Build entry. The compiler can use its ordinal qualifier and validator loans normally during Build.

With named ordinal support on ReadyOS, `RPVALH` installs the ordinary scalar `var` parser at `$02A7` for Pascal Parse. If Record selectors are enabled, the Build prelude parks the verified selector Emit bytes at auxiliary REU page `$3D` before Parse takes that CPU range. The Emit handoff reloads the parked bytes and uses REU VERIFY against the admitted `RPRSEL` copy before Generate starts. The Build epilogue restores the caller's original low RAM from page `$3C`. The reference checkout is also present in the named build without Record selectors. [Scalar reference Parse](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/build_support/stock/record-value-frames/readyos-scalar-reference.asm) · [ReadyOS Emit handoff](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/build_support/stock/record-value-frames/readyos-assignment-emit-read.asm)

The Assembly macro-control worker also has a decoded boot copy. Standalone admits it in `RPSTKS` at REU bank 2, pages `$90–$97`. Backed ReadyOS admits it in `RPASMH` at pages `$12–$19`. Build first checks the packed seed that carries the checkout code, then transfers the decoded worker into its existing `$7000` loan and checks the worker against the linked seal. ReadyOS sessions without the optional bank decode the packed REU seed in place. The decoded worker copies ordinary runs within the mapped input and output pages. Its normal token handlers process quotes, macro arguments, generated labels and boundaries. Both paths restore the previous workspace when macro expansion ends or fails.

Standalone and backed ReadyOS admit the decoded Assembly encoder in `RPAENC`. Standalone uses bank 2, pages `$99–$9F`. ReadyOS uses compiler work-bank pages `$2B–$31`. The checked ReadyOS graph packet copies the encoder gate to the idle native macro-map loan before returning its own pages. After macro expansion, graph processing, and any native ABI setup, Emit transfers the linked encoder into the existing `$9500` execution loan and checks its seal. A damaged image aborts the candidate before publication. A ReadyOS session without a compiler work bank uses the same gate to select the packed REU encoder.

Standalone expands the main Assembly Macro worker at startup from the packed seed already in REU. It saves the seven CPU pages at `$9500–$9BFF` to REU scratch, checks the packed seed, decodes it, and stores the sealed result in stock bank 2 at pages `$A5–$AB`. Startup restores the CPU pages, including on seed validation failure. Assembly preflight then transfers and checks the decoded worker in its normal execution loan. ReadyOS decodes the packed Macro worker from REU during preflight. [Cold Macro checkout](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/src/asmprewarm.asm)

Before Assembly preflight, both launchers transfer and verify the decoded opcode worker. Standalone stores it in stock bank 2 at pages `$A0–$A4`. ReadyOS keeps it in the main app-bank seed alongside the other compiler images. Both checkouts start at CPU address `$5900`. The extra code borrows the idle constant and macro-map workspace for a bounded source check.

A module can enter the ordinary encoder directly when it has a single parameterless byte or word function or procedure, no private bodies or declarations, and one CPU-resident body containing only ordinary instruction lines. The check rejects labels and directives before choosing this route. A module that fails any condition continues through the existing Macro and Graph checkouts. The common encoder still checks every opcode and operand and produces the usual diagnostics and object format.

The Assembly graph checkout mounts the linked bounded-string compiler worker on the general path. The boot archive holds its decoded code in the last five pages of `RPAVS` on standalone or `RPAVH` on ReadyOS. A Build checks the twelve low pages of the packet, then transfers the five high pages directly into RAM at `$F700–$FBFF` under KERNAL. It checks the linked footer and the whole high span with KERNAL switched out and restores the CPU port and interrupt state before continuing. The borrowed pages return through the existing compiler loan paths. ReadyOS uses this checkout with or without the optional work bank.

The previously published disk uses the legacy packet paths described above. The diskless source build requires at least 256 KiB REU in both launchers. [Archive builder](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/tools/stock_cache.py) · [Boot loader](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/src/stockarchive-loader.asm) · [Runtime packet paging](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/src/stockarchive-reader.asm)

The original ReadyOS 128 KiB configuration uses one control bank and one app bank. The first `$B600` bytes of the app bank are the launcher snapshot, and its remaining 18.5 KiB holds phase seeds, DLL objects and state. The ReadyOS system-stock archive occupies one full 65,536-byte REU bank. The directory encodes its 256-page extent as zero. The final Emit packet uses pages `$EF–$FF`. Fitting it into the two-bank layout means making space outside the current app tail or changing how those packets and the snapshot are stored. Standalone has a different layout and uses both banks for live caches, routine archives and providers.

ReadyOS can admit its stock bank while the optional compiler work bank is occupied. In this configuration the app uses its snapshot bank and reads compiler packets from its stock bank. A PAL VICE test reserved the work bank and verified an Assembly Build with a staged macro library, Run, F6 restoration, and another Build after resume with the drive detached.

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

Assembly checks out a temporary graph worker in the Layout window during reachability analysis and returns the borrowed bytes before final encoding. The scan reuses the mapped CPU or REU-backed source page to skip ordinary instruction lines. Labels and directives that can add edges still go through the regular scanner. Graph analysis, source page changes and final encoding all use memory during Build.

[Routine archive and DMA columns](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/src/termarchive.asm) · [Canonical objects and relocation](objects.md)

## Backing and placement

| Signed profile | Source text limit | Eligible linked code placement | Session Heap |
| --- | ---: | ---: | ---: |
| Diskless standalone with at least 256 KiB REU | 5,375 bytes | 11,776 bytes | 3,072 bytes |
| Diskless ReadyOS with a claimed compiler work bank | 5,375 bytes | 11,776 bytes | 1,792 bytes |
| Diskless ReadyOS without a compiler work bank | 2,303 bytes | 6,656 bytes | 1,792 bytes |

All three profiles have eight directory slots and a maximum payload of 511 bytes per DLL. The placement totals count distinct eligible CPU pages. The allocator can use 4,608 bytes of fixed placement plus up to 7,168 borrowed bytes with compiler backing. Bankless ReadyOS has 2,048 borrowed bytes. The directory has 27 placement entries, some of which describe page pairs. The number of entries and the number of physical pages describe different constraints.

A compiler work bank gives ReadyOS another 5,120 bytes of eligible Run placement and another 3,072 bytes of source capacity. The dedicated system-stock and mirror banks support diskless loading and verification. Current builds keep the same eight DLL slots and 511-byte object payload limit with larger REUs.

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

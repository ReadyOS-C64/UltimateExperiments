# Verify a Runtime Pascal feature

[Build and release](build.md) · [Workshop map](tutorial/README.md) · [Reference](reference/README.md)

Use this page to pick a check when you change a compiler feature, a Handbook listing, or a disk package. Start with the exact D81 and its matching symbol map. For downloaded disks, record whether you started standalone or ReadyOS and which REU profile you used. The original download and the boot-time cache build can reenter the same compiler phase through different paths.

## Tested disk editions

The 25 complete source listings and their linked checks passed on the following PAL VICE configurations. Use the disk fixture tables for examples whose results depend on the compiler edition or the state of the session.

| Disk edition | Standalone | ReadyOS |
| --- | --- | --- |
| Published signed demo | 128 KiB REU | 128 KiB and 1 MiB REU |
| Boot-time REU demo | 256 KiB REU | 256 KiB REU |
| Source build with the qualified Record alias fix | 256 KiB REU | 512 KiB REU |

The focused typed Assembly replay also covered ReadyOS at 256 KiB with the optional work bank reserved. For the physical C64, the [first chapter](tutorial/01-editor.md) gives the exact key sequence and expected screen output. [Disk fixture results](reference/disk-examples.md#what-runs-on-the-module-session-disk)

## Replays for the normal workflow

| Change you want to check | Start here | What the replay observes |
| --- | --- | --- |
| Boot, edit, select, find, update, or resume | [Editor chapter](tutorial/01-editor.md) · [Editor replay](../tests/editor_session_vice.py) | Keyboard input, source and caret retention, Build and Run, diagnostic movement, source save and ReadyOS resume. |
| File naming and source normalization | [Source-file reference](reference/editor.md#source-files) · [Disk regressions](../tests/readyos_vice.py) | Source saves and update collisions, cancellation, and failed loads preserving the previous named buffer. Cross-profile checks also verified mixed CR, LF and CRLF, tab conversion, and the 16-character filename limit. |
| DLL publication, replacement, or restoration | [Live DLL chapter](tutorial/02-library.md) · [Session replay](../tests/runtime_session_vice.py) | The same `CheckD` caller sees the new provider, survives failed replacement, runs after releasing code, and opens a saved dependency graph on fresh boot. |
| Complete source printed in the handbook | [Listing replay commands](build.md#compile-the-handbooks-listings) · [Listing replay](../tests/handbook_examples_vice.py) | Extracts the complete code fences, starts disposable sessions with the stated providers, checks each displayed result or diagnostic, and fails if a listing has no replay. |
| Numeric expression grouping and diagnostics | [Chunk-counting example](reference/pascal.md#count-full-chunks-and-a-remainder) · [Listing replay](../tests/handbook_examples_vice.py) | Checks quotient, remainder, unsigned sign and grouping, byte wrap, invalid numeric and name tokens, and zero divisors during Build and Run. A rejected edit leaves the previous DLL usable. |
| Error-code lookup and reproduction | [Status table](reference/editor.md#diagnostics) · [Diagnostic labs](reference/diagnostic-labs.md) | Each status has a linked exercise. The listing replay checks Heap exhaustion, invalid range, and stale handles, the nested frame stack guard, the Assembly scalar helper rejection, and an invalid scalar array write or descriptor. |
| Report, Record values, or compile-and-save handoff | [Compact preset chapter](tutorial/15-report-preset.md) · [Workshop replay](../tests/workshop_vice.py) | Live scalar and managed calls, compatible and rejected replacement, the cold report and inspector graphs, the full/compact object bytes, and rejection of a changed checksum. |
| Replace a Pascal provider with Assembly at the same library slot | [Native preset chapter](tutorial/16-preset-assembly.md) · [Workshop replay](../tests/workshop_vice.py) | The original Pascal caller previews and applies the new pair. It still works after F6, then calls the Pascal version again after the saved object replaces the Assembly provider. |
| Read and write through a pointer result | [Grid update chapter](tutorial/17-grid-tune.md) · [Workshop replay](../tests/workshop_vice.py) | An update changes the live total, an out-of-range write gives `$17` and preserves the valid cells, and the archive retains its saved value. |
| Share Heap bytes across independent DLL Buffers | [Report transfer chapter](tutorial/18-report-buffer.md) · [Workshop replay](../tests/workshop_vice.py) | An Assembly sender and a Pascal receiver share a five-byte block by handle. The replay checks rejected Stash and Fetch, Buffer ownership across F6, ReadyOS resume, and sender replacement. It checks stale access after freeing, allocation failure, and cleanup after an unsuccessful Pack. |
| Promotion, named text, or retained pointer and Record results | [Example finder](reference/examples.md) · [Listing replay](../tests/handbook_examples_vice.py) | Exercises both branches of the promoted comparisons, retained-result reads and writes, pointer equality and nil replacement, independent text copies, and `$16` at capture versus `$17` at access. |
| Assembly encoding, relocation, or cache behavior | [Instruction set](reference/instruction-set.md) · [Build timing and encoding replay](../tests/build_timing_vice.py) | Opcode encodings, Build times, and on the cache edition optional IEC entry guards with the disk detached. |
| Typed Assembly cases supplied only on the demo disk | [Disk reference labs](reference/disk-examples.md#what-runs-on-the-module-session-disk) | Observed Build and Run outcomes for all 36 disk-only sources across both launchers. Includes private and published Record borrows, cross-unit scalar forwarding, nil checks, and a macro that introduces a typed call. |
| Session memory services | [Provider reference](reference/providers.md) · [State chapter](tutorial/06-state.md) | Different owners for near and REU scalars, per-DLL Buffer, and session Heap. The listing replay additionally tests a word at the Buffer boundary and a rejected out-of-range access. |
| Release compatibility and object admission | [Saved object format](architecture/objects.md) · [Disk and invalid-object test fixtures](../tests/readyos_vice.py) | Ordinary and compact streams, path resolution, incompatible signatures, missing providers, and a failed transaction that preserves registered state. |
| First admission of compiler stock | [Residency requirement](requirements.md#no-code-loads-from-disk-after-startup) · [Stock admission replay](../tests/stock_cache_vice.py) | Archive identity, layout, checksum and independent bank storage. Use the guarded timing replay for Build and Run after admission. |
| Fixed-array results and managed Run stock | [Fixed-array result replay](../tests/fixed_array_results_vice.py) | Verifies returned frame and unit arrays, ordinary scalar objects, an inter-unit array ABI call, and F6 restore with the drive detached. Checks the managed object version and Run provider bit. |
| Checked private ordinal references | [Private ordinal reference replay](../tests/ordinal_private_var_vice.py) | Checks enum and subrange reads and writes, unit and frame cells, forwarding, incompatible arguments, and preservation of the destination after a range fault. |

## Signed language feature index

The first column names the compiler stock directory. For a reader learning the language, the two links after it lead to the contract and a concrete exercise. Some Assembly fixtures need a particular launcher or edition. Check the compatibility notes in the linked exercise before quoting a result.

| Shipped compiler family | Contract | Example or replay |
| --- | --- | --- |
| `bounded-string-values` | Capacity and lifetime for [borrowed and by-value text](reference/data.md#bounded-strings) | Run [the status label lab](tutorial/10-report-label.md#inspect-text-on-the-40-column-shell) to inspect length and the final character. Check the [Assembly managed-result notes](reference/assembly.md#managed-results-on-the-demo-disks) for the tested destination forms. |
| `case-label-ranges` | Inclusive and comma-separated intervals under [statements and flow](reference/pascal.md#statements-and-flow) | Follow [the classifier example](tutorial/03-pascal.md#make-loop-endpoints-and-case-values-explicit). Change intervals on a copy, then try an overlap. |
| `fixed-array-values` | Compare [shape, copy, and borrow semantics](reference/data.md#fixed-arrays) | In [the fixed-array lab](tutorial/05-contracts.md#copy-a-fixed-array-across-a-value-boundary), let separate declarations match structurally, change one bound and confirm that the existing caller survives rejection. |
| `indexed-pointers` | Follow the originating view under [checked pointers](reference/data.md#checked-pointers) | Build [the pointer provider and caller fixtures](reference/examples.md#records-and-checked-references). Compare a valid index, a captured cell, and a null address. |
| `named-string-constants` | Read-only text and [lexical rules](reference/pascal.md#lexical-rules) | Use [TXTINDEX.PAS and IDXCALL.PAS](reference/examples.md#arrays-and-text) to observe the index result and the number of evaluations. |
| `ordinal-types` | Private enum and subrange identity, checks and [the scalar public boundary](architecture/calling.md#private-ordinal-types-and-the-public-boundary) | Run [the ordinal exercise](tutorial/03-pascal.md#use-a-private-enum-or-subrange-for-a-checked-invariant) and [the counted step exercise](tutorial/03-pascal.md#make-loop-endpoints-and-case-values-explicit). The listing replay also runs the `OrdLocal` example. |
| `packed-local-arrays` | Stack-backed array shapes under [storage choices](reference/types-and-calls.md#storage-choices-before-a-call) | Build `BIGFRAME.PAS` in the [array lab](tutorial/04-data.md#choose-a-fixed-array-and-track-its-origin) and run it twice to see a fresh array on each call. |
| `public-record-abi` | Published nominal identity and [managed type shapes](reference/types-and-calls.md#values-writable-references-and-checked-pointers) | Use [the report Record result](tutorial/13-report-record.md#check-a-same-size-type-mismatch) and the separate [typed Assembly fixtures](reference/disk-examples.md#what-runs-on-the-module-session-disk). |
| `record-value-frames` | Caller-owned results and [frame values and references](architecture/calling.md#references-follow-the-object-that-owns-the-bytes) | Follow [the second Record copy](tutorial/13-report-record.md#pass-the-copy-by-value-again) from the result to the private routine. Check both the adjusted copy and the archive. |
| `routine-local-strings` | [Bounded text and local ownership](reference/data.md#bounded-strings) | Follow [the formatter's local Ticket](tutorial/10-report-label.md#inspect-text-on-the-40-column-shell), then use the [borrowed text lab](tutorial/04-data.md#borrow-text-for-a-mutation-lab) to compare the state that survives a call. |
| `saved-function-result` | Function name, `Result` and `Exit` under [statements and flow](reference/pascal.md#statements-and-flow) | Use the [scalar saved-result example](reference/examples.md#scalars-and-control-flow) and the [checked pointer-result examples](reference/examples.md#records-and-checked-references). |
| `scalar-promotions` | Expression width, comparison and [value versus writable reference](reference/pascal.md#scalars-constants-and-arithmetic) | Compile [Width](tutorial/03-pascal.md#write-a-routine-with-an-observable-result) and then compare provider changes using [ORDLIB.PAS and ORDUSE.PAS](reference/examples.md#scalars-and-control-flow). |

The [handbook audit](build.md#compile-the-handbooks-listings) checks the presence of each signed compiler family in this table. The linked replays describe which inputs and outcomes are exercised. The [diagnostic labs](reference/diagnostic-labs.md) offer small manual checks when you are at a physical C64.

The listing replay checks the linked examples for an overlapping Case interval, an indexed pointer replacement, a named string constant with a side-effecting index, and retained function results with scalar and Record pointees. It replays the word and byte offsets from Assembly into Pascal and checks the first cell of the neighboring array after the rejected write. Together with the report replay, these exercises let you follow an observed result back to every family in the table.

# Library registry, replacement and runtime state

[Architecture index](README.md)

The library keeps one directory slot per published unit. It records the unit name, the typed exports, direct dependencies, provider requirements and the fingerprint and location of its canonical object. A separately tracked execution page tells the runner whether that slot currently has linked code in CPU RAM. A unit can stay in the directory while the compiler reuses its execution aperture.

```text
    CHECKD's linked code          D's resident gate         D's current code
    JSR D.Value gate   ────────→  JMP $••••         ─────→   native body

                                same address                page can change
                                for slot/ordinal            after F1 or F6
```

A gate is a three-byte absolute JMP. Cross-unit callers JSR to this gate and the callee returns to the caller using the original JSR return address. The extra JMP takes three 6510 cycles. Same-unit calls relocate directly to the image offset of their target. The gate address depends on the registered slot and the export ordinal, and the current jump target depends on code placement. [Measured call costs](timing.md#repeated-dll-calls) show how that jump affects a tight loop.

## When the linker can bind a call

An inter-unit import consists of a unit name, an export name and the required signature. A qualified call such as `A.Value()`, an explicit alias such as `function Read: byte; external A.Value;`, or a name resolved through `uses A;` can produce the same key. Local routines and explicit aliases are preferred for unqualified lookup. Ambiguity in a `uses` lookup has its own source diagnostic. Imports from unreachable private bodies disappear from the emitted object.

Build consults the current directory for public type information. Register each provider before building its callers. A parked provider still supplies its interface from the directory. Use Ctrl-I to load an individual compiled provider or Ctrl-L to load a root and discover missing compiled dependencies.

## Compatible replacement

Suppose the current unit `D` exports `Value: byte` at ordinal zero. You can rebuild its body, reorder definitions in the implementation, or append an export. Its existing interface entries must keep their names, order and signatures. A declaration's public reference mode, shape or nominal identity counts where the typed ABI includes it. A change from `byte` to `word`, reordering two old exports, or removing an old ordinal rejects the candidate with `$04`. An exported variable occupies two adjacent entries and contributes its width and access contract.

The linker validates the candidate before changing the published slot. It binds available providers, checks dependency cycles, chooses space for execution and canonical storage, puts the code and metadata in place, and retargets the existing gates. The earlier published unit remains callable when Build fails. An ABI mismatch can show the old qualified name under `EXPECTED EXPORT`. Use Ctrl-G to reach the source location for a source-originated error.

State lifetime is independent of gate identity. Successful replacement initializes the new unit's owned variables, aggregate bytes and Buffer according to its declarations and runtime allocation. Surviving callers keep their existing gates. Session Heap handles and the shared counter providers have their own lifetimes. Run errors also have a separate contract. Individual checked operations can suppress a failing store, while earlier completed side effects remain.

### A live substitution you can observe

Build `A.PAS`, `B.PAS`, `C.PAS`, `D.PAS`, and `CHECKD.PAS` in that order. F3 on `CHECKD` returns `$40`. It calls `D.Value()` twice. Build `D2.PAS` to publish a new body with the same `D.Value: byte` interface. Select `CHECKD` with F8 and press F3 again. The same compiled caller returns `$42`. F6 releases linked RAM and the next F3 returns `$42` after bringing its closure back from REU. The [session demo](../../downloads/runtimepascal-module-session.d81) also contains saved copies of this graph.

## Activation and library commands

Before Run, the resident entry checks the requested export and its argument form. The runner computes the transitive closure of required slots and provider bits, restores parked members, installs needed helpers and enters the root gate. An already activated root can use the cached closure. Parking, removal or a dependency-changing replacement invalidates records that depend on the affected slot.

| Command | Effect | What remains |
| --- | --- | --- |
| F3 | Runs the first export of the selected unit | Calls use verified linked pages and the live state |
| Ctrl-F in the shell | Prompts for a named export and compatible hexadecimal arguments | Selection remains available for another call |
| F8 | Cycles the registered slots | Code and state stay in the session |
| Ctrl-W | Lists registered names as `RESIDENT` or `PARKED` | The listing describes each unit's own current placement |
| Ctrl-R | Parks the selected unit | Canonical object, exports, ownership and working state |
| F6 | Releases linked execution pages for the entire library | Directory, canonical code and data owners |
| Ctrl-U | Removes the selected unit when no registered unit imports it | Other units and independent session Heap handles |
| Ctrl-O | Saves the selected canonical object to a new SEQ file | The live unit and current data stay in the session |
| Ctrl-I | Loads one compiled object, using registered dependencies | On rejection the earlier library stays registered |
| Ctrl-L | Loads a root and resolves missing compiled files from the same drive | On success the root becomes selected |

A resident unit can still have parked dependencies. F3 prepares the whole closure. For someone debugging at the monitor, a direct JSR to a parked gate can return `$06`. Use the runner's public command to exercise activation.

Ctrl-U treats a parked caller as a caller. If `CHECKD` imports `D`, trying to remove `D` reports `$11` until its registered callers have been removed. Ctrl-R is the appropriate way to reclaim just the code pages while keeping existing calls bindable.

## Disk discovery and rollback

Ctrl-I admits a single compiled object. Ctrl-L validates a root before using it as a dependency request. For an unregistered import of `D`, it looks for `D.RPD` on the selected storage drive and checks the child's declared unit name. The root file can have a different filename from its declaration. Existing registered children are reused and only the explicit root can replace an existing unit.

The walker keeps staged parents while a depth-first search loads children. It validates object and import shapes, checks the number of free directory slots, checks signatures and rejects cycles. A failure restores the original selection and unregisters units introduced by that load. Existing units retain their bindings and state. A cache compaction can move a canonical prefix while leaving its contents and published unit unchanged.

Ctrl-L reads compiled files only. The demo can boot a fresh session and load `CHECKD.RPD` together with `D.RPD`, `A.RPD`, `B.RPD`, and `C.RPD` even if the text sources are absent. It returns `$42`. Copy the demo before editing its files. [Saved module session disk](../../downloads/runtimepascal-module-session.d81)

## Ownership and lifetime

| Storage | Owner or origin | When it resets or expires |
| --- | --- | --- |
| Near scalar data | The declaring DLL slot, in CPU RAM | Successful renewal or removal of that published unit, or a cold session |
| REU scalar data | The declaring DLL slot, accessed by checked helper | Same publication lifetime as its near state |
| Arrays, bounded strings, Records | Owned packed state or a particular routine frame | Publication lifetime for owned bytes, invocation lifetime for frame bytes |
| Checked pointer or reference | Its referenced storage and, for borrowed frame data, the invocation | After the underlying owner or supported borrow expires |
| `Buf` workspace | The unit containing the Buffer call | The owning unit's publication or a cold session |
| Heap allocation | A live session handle | Successful Free, or a cold session |
| `State` and `Far` counters | Shared session providers | Cold session |
| Working code and self-modified operands | Current linked instance | Parking or replacement can restore canonical bytes |

A public scalar variable is presented as a getter and a setter. An import names each operation separately, and code generation prunes the unused direction. This lets the owner choose near or REU storage while maintaining the same callable interface. An eligible caller can use `Shared.Count` in both an expression and an assignment.

### The resident and lazy providers

Reachable imports decide which providers a root activates. Several tiny hooks stay resident and larger slices share the Run window. The parser checks the source before reachability pruning. Pruning a private routine removes its otherwise unused imports, provider demands and native code.

| Namespace | Public role |
| --- | --- |
| `State.Read()`, `State.Next()` | Read or increment the shared near counter |
| `Far.Read()`, `Far.Next()` | Read or increment the shared REU counter |
| `Heap` | Allocate and free session handles, access words and transfer blocks |
| `Buf` | Read or write a little-endian word in the calling unit's 512-byte buffer |
| `Array` | Supplies checked array, string, pointer and aggregate operations used by generated code |

`COUNTER.PAS` compiles a public wrapper that increments both counters. The first three public calls in a new session return `$0002`, `$0004` and `$0006`, respectively. `VARIABLES.PAS` exercises independent near and REU state owned by a single unit.

### Heap and Buffer in practice

- `Heap.Alloc(size)` returns a live session handle for a zeroed allocation. First fit reserves whole pages and records the requested byte length. `Heap.Free(handle)` returns one on success. A generation byte distinguishes an allocation from a later reuse of the same slot.
- `Heap.Read(handle, offset)` and `Heap.Write(handle, offset, value)` access a little-endian word at a **byte** offset. Both bytes must fit the requested extent. The word can straddle a page. A failure reports Heap handle or range status at Run. Heap calls share allocations across DLLs by passing the handle.
- `Buf.Read(offset)` and `Buf.Write(offset, value)` access words at byte offsets 0–510. A live Buffer belongs to the unit containing the call, even if that unit runs as a dependency.
- `Heap.Fetch(handle, offset, count)` copies 1–512 bytes from the Heap block into the start of the caller's Buffer. `Heap.Stash(handle, offset, count)` copies in the other direction. Both validate the complete range before transferring and return the byte count.
- The signed profiles provide eight handle slots and have either 3 KiB of Heap space on standalone or 1,792 bytes on ReadyOS. The number of handles available at once also depends on allocation sizes and fragmentation.

On standalone and backed ReadyOS, each live Buffer owner has REU backing. One CPU workspace holds the current owner and tracks whether it needs to write changes back. A same-owner access can reuse the CPU bytes. Bankless ReadyOS keeps the eight private Buffer slots in CPU RAM and loans its tool staging through other scoped ranges. The [phase guide](phases.md) gives the placement numbers.

The following body uses the full Buffer and writes a word at its last legal offset. The equivalent Assembly example is `ASMBUF.PAS`. The result is `$BEEF`.

```pascal
unit Buffer;
interface
function Value: word;
implementation
var h, rw: word;

function Value: word;
begin
  h := Heap.Alloc(512);
  rw := Buf.Write(510, $BEEF);
  rw := Heap.Stash(h, 0, 512);
  rw := Buf.Write(510, 0);
  rw := Heap.Fetch(h, 0, 512);
  rw := Heap.Free(h);
  Exit(Buf.Read(510))
end;
end.
```

For an error exercise, calculate which parameter violates the bounds if you change Buffer offset 510 to 511. Run reports `$0F`. A word access needs two bytes within the 512-byte extent.

[Calls and ownership across the ABI](calling.md) · [Canonical objects](objects.md)

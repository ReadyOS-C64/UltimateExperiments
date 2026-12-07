# ReadyOS and practical diagnosis

Runtime Pascal has a standalone shell and an application build for ReadyOS Precog. They share source, object, and call semantics. Their host adapters control ownership of RAM, REU, the source drive, and the return from the application.

| Session | Boot from BASIC with drive 8 mounted | Runtime profile |
| --- | --- | --- |
| Standalone | `LOAD"RPSTAND",8`, then `RUN` | Compiler and session storage in the standalone REU layout |
| ReadyOS bankless | `LOAD"PREBOOT",8`, then `RUN`. Select **RUNTIME PASCAL** in the launcher | App snapshot bank, with smaller working sets |
| ReadyOS backed | Same ReadyOS boot and app | App snapshot bank and a second, app-owned working bank |

The published disk was tested at 128 KiB for standalone and bankless ReadyOS and at 1 MiB for backed ReadyOS. The diskless source build starts at 256 KiB. ReadyOS gives it a dedicated stock bank in addition to the app snapshot and selects compiler backing when another bank is available. The term **bankless** refers to the compiler's optional work bank. [Diskless release requirement](../requirements.md#no-code-loads-from-disk-after-startup)

## Ownership boundary

In the Precog v5 application ABI the hosted PRG loads and enters at `$1000`. On entry the adapter checks the launch token, reads the token-to-bank map in ReadyOS control storage, and checks the resulting bank type. An app snapshot bank is required. The source device comes from the host's current device when it is in the range 8–15. Otherwise the adapter uses 8.

```text
                        ReadyOS control bank
                  token map  ──► typed app bank
                                      │
                             ┌────────┴───────────┐
                             │ 64 KiB app bank    │
 launcher CPU snapshot ────► │ $0000–$B5FF        │
          $1000–$C5FF        ├────────────────────┤
 Runtime Pascal workspace ─► │ $B600–$FFFF        │
                             └────────────────────┘
                                      │
                  cold app-owned allocation when available
                                      │
                             ┌────────┴───────────┐
                             │ compiler work bank │
                             └────────────────────┘
```

The image shows **offsets within an REU bank** below the control bank. The snapshot maps the CPU range `$1000–$C5FF` to REU `$0000–$B5FF`. The application uses the bank tail for overlay and workspace data within the layout's budget. Its optional bank is registered as an app-owned allocation. ReadyOS preserves that ownership across resumed visits and can reclaim it on app eviction.

For a host port, the checked Precog v5 locations in this implementation are the launch token at CPU `$C834`, control-bank selector at CPU `$C83B`, and launcher return entry at CPU `$C80C`. The control bank's token map starts at REU offset `$B740` and its bank-type table at `$B640`. These are host-adapter constants. From a unit, use typed module interactions and runtime providers. [Phase ownership and memory profiles](phases.md)

## Cold entry, suspend, and re-entry

1. **Cold entry.** Validate the snapshot mapping and initialize the runtime. Place packed overlays and tool seeds in the current profile's backing storage. The cold path can claim the extra bank before enabling the backed layout.
2. **Work.** The editor, compiler, and runner use the same application through separate phases. A successful Build publishes canonical bytes and an interface. A Run may construct a CPU placement and use live unit state, Buffer or Heap.
3. **Suspend with F7 or Ctrl-B.** Return from the current shell operation and park the library. Drop phase-resident Run providers so they can be reconstructed. Stage required tool seeds and high-RAM helpers in saveable pages after their previous owners have finished. Enter the ReadyOS return vector for the host snapshot and switch.
4. **Resume the same app.** Revalidate the mapping and identify the prior session through its resume marker. Restore the staged helpers and invalidate the overlay selector, so the next command materializes the right overlay. Runtime Pascal shows its resumed banner. The next Run rebinds linked CPU code from the now-resident restore path.
5. **Fresh app or boot.** Start with a new session. To recover saved source, load the source SEQ. To reconstruct the published dependency graph, select the root compiled SEQ with Ctrl-L.

A ReadyOS resume happens between shell operations. Edit navigation state, source content, library identities, and the working values in the exercised near state, REU state, Heap and Buffer paths survive it. These lifetimes depend on the ReadyOS session surviving. Save a source SEQ or canonical DLL explicitly when it needs to survive a cold restart. A canonical DLL reconstructs its declared initial state on a fresh load.

Running from Edit is a related switch within the app. The Run overlay borrows CPU space, and the editor then restores its source, caret, viewport and current Find query before redrawing. The signed release exercises Build, Run, Find, navigation and save after these switches in both ReadyOS profiles. [Library state and storage](library.md) · [Editor and session tutorial](../tutorial/README.md)

## Read the phase before reading the number

The same status can cover several situations **within** a phase. Use the last command, unit and selected host profile to narrow a reproduction.

| Last operation and observed code | What to inspect |
| --- | --- |
| Boot `$01` | REU availability or the ReadyOS app mapping. Verify the boot/profile first |
| F1 `$02` | Source syntax or a rejected construct. Ctrl-G jumps to the reported source byte |
| F1 or save `$03` | A bounded work table, payload budget, placement constraint or compact-save eligibility |
| F1 or disk load `$04` | Provider publication, export name, signature, dependency cycle, or compatibility with the live ABI |
| Object load or cache restore `$06` | Stream length, fingerprint and structural validation. Check the original disk file and release |
| F3 or Ctrl-F `$08` / `$13` | Argument or export selection. Choose a supported scalar entry for a direct shell Run |
| Run `$0A` / `$0B` | Live Heap handle or valid byte/word range |
| Run `$16` / `$17` | Array or pointer bound, or the referenced owner/lifetime |
| Run `$18` | 6510 stack preflight. Check argument words, frame size, nesting, and balanced pushes |
| Run `$1A` | Ordinal range guard in the signed compiler. Check the private value against its declared bounds |

Source and Link diagnostics can include a hexadecimal source byte position. For example, `ERROR $04 0135 IMPORT A.VALUE` followed by `UNIT NOT LOADED` points to the unresolved call at byte `$0135`. Ctrl-G uses the stored offset, including the outer invocation when expansion inside a macro is the source of the error. Use the triggering command to narrow disk and Run failures. [Commands and diagnostics](../reference/README.md)

### Trace a rejected Build and a successful replacement

The [session demo disk](../../downloads/runtimepascal-module-session.d81) includes both versions of `D`, its dependency sources, a caller, and saved DLLs. To watch publication in action, first build `A.PAS`, `B.PAS`, `C.PAS`, `D.PAS`, and `CHECKD.PAS` in that order.

| Step | Operation | Observation |
| --- | --- | --- |
| 1 | Run `CHECKD` with F3 | `$40`, from calling the first generation of `D` twice |
| 2 | Edit `D.PAS` into malformed Pascal and press F1. Use Ctrl-G | `ERROR $02` and a caret location in that source |
| 3 | Select the published `CHECKD` with F8 and run it | `$40`, because the candidate failed before publication |
| 4 | Load `D2.PAS` and build it. Select the same `CHECKD` and run | `$42`, through the same caller and its existing import gate |
| 5 | F6, F3 | `$42`, after rebuilding linked placement from the canonical cache |
| 6 | On ReadyOS, return to the launcher. Select Runtime Pascal again and run `CHECKD` | The resumed session reconstructs linked placement and still returns `$42` |

Test a different boundary in a fresh boot with Ctrl-L and `CHECKD.RPD`. The loader reads the saved root and missing `D`, `A`, `B`, and `C` objects. F3 returns `$42` on the demo disk. The disk walkthrough and worked binary object use the same replacement. [Canonical objects and relocations](objects.md#a-shipped-object-worked-example) · [Tutorial](../tutorial/README.md)

### When the monitor adds information

Reproduce a failure with the same disk, host mode, REU size, and video standard. For a source error the editor position usually gives the shortest path. For placement, state or performance questions, VICE's CPU and REU monitor can show the boundaries.

- **Placement.** Use the matching ACME build symbol map. Record the unit gate's JMP target on the first Run, release linked placement with F6, then inspect it after the second Run. Compare the CPU bytes with the canonical payload and follow the applied relocations.
- **State.** Note the declared owner and storage class first. Populate a known value, run a different graph to force a phase change, and check that value through an exported accessor. The address of linked code and the working state lifetime are separate observations.
- **REU.** Record the command stage, transfer direction, length, and storage range. A cold overlay unpack, a canonical code restore, a far-state read, and source staging each have a different purpose. Take warm and cold traces separately if measuring overhead.
- **Host.** Capture the state before suspend and just after app resume. Confirm the launcher kept the same app identity. Inspect overlay acquisition on the first operation after re-entry, when the app rebuilds its phase-local contents.

The signed editor and runtime workflow was verified in VICE PAL and NTSC across standalone, bankless ReadyOS, and backed ReadyOS. The test results are emulator observations. [Project and release details](../index.md)

[Architecture index](README.md) · [Phase ownership](phases.md) · [Library lifecycle](library.md)

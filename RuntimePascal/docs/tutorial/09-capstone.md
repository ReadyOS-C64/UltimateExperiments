# 9. Assemble a session you can hand to someone else

[Previous chapter](08-assembly-tools.md) · [Workshop map](README.md) · [Next chapter](10-report-label.md)

Build a six-unit project that reports a sum from two subsystems. One uses a shared Pascal array and checked references. The other passes a scalar result across the Assembly/Pascal boundary. Keep the same compiled root through two provider changes, a failed publication, a code release, and a cold load from disk. The results let you verify every step.

## Build the provider tree

Start with a cold signed session. Copy the needed sources to a writable workspace disk. The linked source files are suitable for transfer by the [chapter 1 procedure](01-editor.md#transfer-a-source-file-from-your-host).

```text
                               ┌──► Grid
            ┌──► ViewGrid ─────┤
            │                  └──► RowRead
Session ────┤
            └──► AsmUse ──────────► Native

Arrows go from a caller to its providers.
Grid owns the array. Native supplies the Assembly result.
```

| Build order | Source | Unit | First observable result |
| --- | --- | --- | --- |
| 1 | [GRID.PAS](../../examples/grid.pas) | `Grid` | `Home` returns a checked pointer used by the other units. |
| 2 | [ROWREAD.PAS](../../examples/rowread.pas) | `RowRead` | Its routines need arguments. `ViewGrid` supplies them. |
| 3 | [VIEWGRID.PAS](../../examples/viewgrid.pas) | `ViewGrid` | F3 returns `$122A`. |
| 4 | [NATIVE.PAS](../../examples/native.pas) | `Native` | F3 returns `$2A`. |
| 5 | [ASMUSE.PAS](../../examples/asmuse.pas) | `AsmUse` | F3 returns `$2B`. |
| 6 | [SESSION.PAS](../../examples/session.pas) | `Session` | F3 returns `$1255`. |

Write and save `SESSION.PAS` in a [new source buffer](01-editor.md#start-a-new-source-from-the-shell) or transfer it from the host. Its two calls supply a word and a byte. The compiler widens the byte for the sum with the word.

```pascal
unit Session;
interface
function Value: word;
implementation

function Value: word;
begin
  Exit(ViewGrid.Value() + AsmUse.Value())
end;

end.
```

Build with F1. Ctrl-W should show six published names, with two slots available. Run `Session`. Its first result is `$122A + $002B = $1255`. If a required provider is merely on disk, load it before the source Build. A source import resolves against the library directory. The dependency loader step later uses saved objects.

Take a checkpoint you can reproduce, such as a copy of the D81 and a short note with the profile, six source names and expected result. If something goes wrong later, use that combination to recreate a known state.

## Run the same caller across publication attempts

1. Load `NATIVE.PAS`, enter Edit, and change `lda #$29` to `lda #$2A`. Build the edit and select `Session`. The original Pascal code now reaches the changed Assembly routine through `AsmUse`. Expect `$1256`.
2. Load and build [GRID2.PAS](../../examples/grid2.pas). It replaces `Grid` and keeps its public array shape. Run `Session` for `$2056`. A new initializer at the shared lower bound causes the change.
3. Load and build [GRIDBAD.PAS](../../examples/gridbad.pas). The array origin moves, so publication should report `$04`. Run `Session` for the same `$2056` using the still-published `Grid`.
4. Try a syntax failure in the Assembly source. Change `lda` to `lxx` while keeping the same public declarations. The candidate should fail with `$02`. Ctrl-G opens the reported source. `Session` stays callable for `$2056`. Repair the spelling before saving that source for another user.

Press F6, check the library list, and run `Session` for `$2056`. This time the runtime restores the linked closure from its canonical objects before dispatch. ReadyOS users can now press F7, re-enter Runtime Pascal from the launcher, and check the same value once more.

Verify a genuine live-state change too. Select `ViewGrid`, use Ctrl-F to run `Change`, and then select `Session` with F8. Expect `$202F`, from `$2000 + $0003 + $002C`. Run once after F6 and confirm `$202F` again. If a fresh disk load later gives `$2056`, the difference demonstrates the lifetime of the array mutation.

## Package the saved DLLs

Use Ctrl-O to save every registered DLL from the successful graph. You can save after the live array mutation, because the DLL contains the initializer image from Build.

```text
GRID.RPD       ROWREAD.RPD     VIEWGRID.RPD
NATIVE.RPD     ASMUSE.RPD      SESSION.RPD
```

Use the declared unit names for the five dependencies. The root's filename is explicit in the load command. For a source handoff, include the changed `NATIVE.PAS`, the source from `GRID2.PAS` that declares `Grid`, the three unchanged sources, and `SESSION.PAS`. For a run-only handoff, include the boot files for the intended profile and the six compiled objects. Keep a brief file on the host that records the entrypoint and expected result.

Start a fresh runtime with the six objects on a disk. Ctrl-L `SESSION.RPD` and press F3. Expect `$2056`, with no Build step. Ctrl-W should show the whole closure. This run uses the replacement's declared array value `$002A` at index 129. The live value `$0003` belonged to the earlier published instance. Press F6 and run again for `$2056`.

For one more clean-room check, copy the disk on the host and remove the six project sources from the copy. Start the same profile and load the root. If you also remove `NATIVE.RPD`, the missing dependency should be reported. Restore it and retry in the clean session. The graph is ready to hand off when loading `SESSION.RPD` and pressing F3 produces the recorded result without access to the old session.

## Localize a failure from its command and status

First identify whether you were editing, building, publishing a replacement, loading an object, or running an export. Then read the hex status, source offset and any detail line. The same code can name different problems in that context.

| What the shell gives you | How to narrow it down |
| --- | --- |
| Build `$02`, a source offset, or Assembly `$19` | Use Ctrl-G. Check the reported construct, the preceding declaration delimiter, and its permitted operand or type form. An expanded macro can display the definition offset while Ctrl-G opens the outer invocation. |
| Build `$03` | Compare source size, local-frame and term use, emitted body, scratch, initial image, and relocation count with the relevant limits. A short source with a big repeat can overflow its payload. |
| Build or Load `$04` with `IMPORT` | Check the named provider and member. Confirm build order, the exact declared unit name, the active provider version, and the argument or result shape. If it names a cycle, draw the path back to the waiting DLL. |
| Build `$04` with `EXPECTED EXPORT` | Reopen the currently published interface. Check names, signatures and order through the old last entry. In the capstone, shifting fixed-array bounds triggers this check. |
| Run `$06` | Check the named cached object or inactive gate. Restore the correct object or republish it from known source and verify the closure. |
| Build `$07` | Trace private routine calls. Work can return to the caller or continue in a loop. A recursive local call graph is rejected. |
| Run `$08` | The default export may need arguments. Use Ctrl-F, check its expected parameter form, and enter each prompted word in hex. |
| Load or Save `$0C` | Check the exact SEQ filename, write access and the configured drive. Standalone uses drive 8. ReadyOS uses its storage drive, with drive 8 as fallback. Check for missing companion files if the loader names one. |
| Run `$10` | Trace the right operand of `div` or `mod`. A constant zero divisor may be diagnosed during Build. |
| Ctrl-U `$11` | Find the registered caller that still imports the selected unit. Unload it first, then retry. |
| Build `$14` or `$15` | `$14` calls for a qualification or alias. `$15` calls for the declared unit named in `uses` to be registered. |
| Run `$16`, `$17`, `$18`, or `$1A` | Check bounds or capacity for `$16`, pointer ownership and nil for `$17`, guarded stack or temporary space for `$18`, and ordinal range for `$1A`. |

Use the expected result as a miniature regression test. In a multi-unit problem, run the closest callable export in isolation. In the capstone, a result of `$2056` can be checked by `ViewGrid.Value = $202A` and `AsmUse.Value = $2C`. Their providers are one step farther back. See the [full editor and error reference](../reference/editor.md#diagnostics).

## Exercises and checks

| Final exercise | Expected check |
| --- | --- |
| Change only the edited `Native` provider from a byte result to a word result, updating both declarations. | The already-published byte interface blocks the replacement. `Session` still returns the previous result. |
| Go back to a fresh load of the working DLLs, use `ViewGrid.Change`, and run `Session`. Save and cold load the graph again. | Warm after the write is `$202F`. Cold with the same files is `$2056`. |
| Unload `Native` while `Session` and `AsmUse` remain registered. | `AsmUse` keeps the provider live. Unload `Session`, then `AsmUse`, then `Native` for a successful removal in that order. |
| Reserve one more slot for a routine that reads the public grid. | Build it using `Grid.Cells`. Check that the direct caller can read the same live array and that the total registered count is seven. |
| Build a second disk from the same six saved objects and a fresh signed boot. | Start cold, load the root by name, run, then release and run again. Both results must match the same revision's expected value. |

The main Build, replacement, rejection, F6 and cold-load checkpoints were replayed in standalone PAL VICE with a 128 KiB REU.

The source has now moved through editing and compilation into a signed-profile mixed-language DLL closure, then into portable disk files. The [language reference](../reference/README.md) gives the supported forms for other data shapes and directives. The [runtime architecture](../architecture/README.md) explains the phase, state, and ABI rules behind the checkpoints you ran.

[Next chapter · Give the session a status label](10-report-label.md)

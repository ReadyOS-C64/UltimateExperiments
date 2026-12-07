# Runtime Pascal workshop

This book assumes you have written a little Pascal and know your way around a C64. Start with a D81, build a unit on the machine, and work up to a library whose callers survive replacement of their providers. The Assembly chapters use the native tool in the same environment. Keep the [language and editor reference](../reference/README.md) open for lookup, and follow [runtime and ABI architecture](../architecture/README.md) when you need the representation or calling rules behind a lab.

## Find your route

| Your starting point | Begin here | Then |
| --- | --- | --- |
| I want to see a live build | [1. Boot, edit, build and run](01-editor.md) | [2. Replace a dependency](02-library.md) |
| I already know Pascal | [2. Replace a dependency](02-library.md) | [3. Learn the dialect](03-pascal.md) and [4. Work with data](04-data.md) |
| I want to write a DLL for the runtime | [5. Set a public contract](05-contracts.md) | [6. Keep session state](06-state.md) |
| I know 6502 Assembly and want to interoperate | [7. Write a native Assembly DLL](07-assembly.md) | [8. Relocate, relax and expand](08-assembly-tools.md) |
| I want a complete project or a debugging path | [9. Assemble a mixed-language session](09-capstone.md) | [10. Format its readings](10-report-label.md), [11. Keep a snapshot](11-report-snapshot.md), and [12. Hand off the report](12-report-handoff.md) |
| I want one DLL to return a whole reading | [13. Return a complete reading](13-report-record.md) | [14. Read it from 6510 Assembly](14-report-assembly.md) and [type and call forms](../reference/types-and-calls.md) |
| I want someone else to reproduce my captured reading | [15. Send a compact preset](15-report-preset.md) | [Full and compact file formats](../architecture/objects.md#compact-disk-and-cache-representations) |
| I want an existing Pascal caller to use a new Assembly provider | [16. Replace the preset with a native provider](16-preset-assembly.md) | [Checked Assembly reference labs](../reference/disk-examples.md#what-runs-on-the-module-session-disk) |
| I want to update one live sample and check the grid's limits | [17. Change one live grid sample](17-grid-tune.md) | [Checked pointers and offsets](../reference/data.md#checked-pointers) |
| I want to transfer a saved reading between DLLs in the same session | [18. Hand a saved reading to a second DLL](18-report-buffer.md) | [Heap and Buffer contracts](../reference/providers.md) |

Each chapter gives a lab, an observable result, and an exercise with a way to check your answer. Work through chapters 1 and 2 before running the later labs independently. The [screen gallery](../gallery.md) follows the same edit, publish, error, and reload sequence in VICE. The [example finder](../reference/examples.md) gives short build sequences for features you want to try between chapters. A cold session between unrelated labs keeps the eight-slot library clear. Work on a writable copy of the demo disk when you intend to save source or compiled DLLs.

## What you will build

The first project has a dependency graph small enough to see on screen. Three Pascal units supply a result to `D`. An already compiled `CheckD` calls `D.Value` twice. Edit and rebuild `D`, and the same caller changes result from `$40` to `$42`. Release linked code, restore it from REU, then start a fresh session and load the saved graph by name. Later labs replace a Pascal provider with Assembly, use checked array and string references, and build a source-to-disk artifact with a defined public interface.

```text
                  A
                ↗ ↑
CheckD ───► D ───► B
                ↘
                  C

Arrow direction is caller to provider.
D has direct edges to A, B, and C. B also calls A.
```

A unit is the source-level library. Its DLL is a relocatable compiled object with named exports, typed imports and fixups. The session registers several DLLs at once. It keeps a canonical object cache in the REU and restores executable code into suitable CPU RAM as needed. Source text, the live library directory, mutable runtime state, and files on disk have separate lifetimes. The exercises deliberately move between them.

## Pick up the report project again

Chapters 9–18 carry the grid from chapters 4 and 5 through one mixed-language report. These checkpoints tell you which disk to reopen after a break and what you can check before continuing. A fresh boot starts the archived value from its initializer. The earlier chapter shows how to put the working reading back.

| After the chapter | Keep on your working disk | First check on a fresh boot |
| --- | --- | --- |
| [12. Reopen the report](12-report-handoff.md#start-with-an-empty-library) | `workshop.d81` with `REPORT.RPD` and its seven providers. | Ctrl-L `REPORT.RPD`, then F3. The live report gives `$2055`. Use `SAVED` with `0` to read the empty archive. |
| [13. Return a complete reading](13-report-record.md#reopen-the-typed-result-from-disk) | `workshop-typed.d81` with `INSPECT.RPD` and the new `SESSION.RPD` that exports `Capture`. Keep the original report disk so you can reopen either revision. | Ctrl-L `INSPECT.RPD`, then F3 for `$0000`. Use `Session.Remember` as shown in the chapter to install `$2055` and `$0449`. |
| [15. Send a compact preset](15-report-preset.md#give-the-preset-to-someone-with-a-fresh-session) | The typed disk with `PRESET.RPD` beside `INSPECT.RPD` and the typed providers. | Ctrl-L `PRESET.RPD`, then F3 for `$20FF`. Use `Preset.Restore` to set the saved pair for the later replacement, grid, and Heap labs. |

## Notation and sample availability

- `$2A` is hex, `42` is decimal, and `%101010` is binary. Results in the C64 shell use hex.
- `Ctrl-E` means hold the Commodore keyboard's CTRL key while pressing E. Use the corresponding emulated key in VICE.
- `F2 → F1` means load a source name and then build the source buffer. `F3` runs the selected published unit. Where two units have similar filenames, use the displayed unit name to confirm the selection.
- Chapter examples link to source files in the project. The demo contains the five saved DLLs for the first project and many of the stock examples. For other source files, copy them into a writable D81 as SEQ files. Appendix procedures in [chapter 1](01-editor.md#transfer-a-source-file-from-your-host) explain how.
- Some typed forms depend on the signed distribution. Use the signed demo linked from the [project README](../../README.md) for this book. The walkthroughs cover standalone with 128 KiB REU and ReadyOS with 128 KiB or 1 MiB REU. For the build that preloads its compiler helpers, use at least 256 KiB and follow the [disk-specific startup notes](01-editor.md#choose-the-instructions-for-your-disk).

[Begin chapter 1](01-editor.md)

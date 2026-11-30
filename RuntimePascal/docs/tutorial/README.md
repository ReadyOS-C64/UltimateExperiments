# Runtime Pascal workshop

This book assumes you have written a little Pascal and know your way around a C64. Start with a D81, build a unit on the machine, and work up to a library whose callers survive replacement of their providers. The Assembly chapters use the native tool in the same environment. Keep the [language and editor reference](../reference/README.md) open for lookup, and follow [runtime and ABI architecture](../architecture/README.md) when you need the representation or calling rules behind a lab.

## Find your route

| Your starting point | Begin here | Then |
| --- | --- | --- |
| I want to see a live build | [1. Boot, edit, build and run](01-editor.md) | [2. Replace a dependency](02-library.md) |
| I already know Pascal | [2. Replace a dependency](02-library.md) | [3. Learn the dialect](03-pascal.md) and [4. Work with data](04-data.md) |
| I want to write a DLL for the runtime | [5. Set a public contract](05-contracts.md) | [6. Keep session state](06-state.md) |
| I know 6502 Assembly and want to interoperate | [7. Write a native Assembly DLL](07-assembly.md) | [8. Relocate, relax and expand](08-assembly-tools.md) |
| I want a complete project or a debugging path | [9. Assemble a session you can hand to someone else](09-capstone.md) | [Reference](../reference/README.md) for the specific error or feature |

Each chapter gives a lab, an observable result, and an exercise with a way to check your answer. Work through chapters 1 and 2 before running the later labs independently. The [screen gallery](../gallery.md) follows the same edit, publish, error, and reload sequence in VICE. A cold session between unrelated labs keeps the eight-slot library clear. Work on a writable copy of the demo disk when you intend to save source or compiled DLLs.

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

## Notation and sample availability

- `$2A` is hex, `42` is decimal, and `%101010` is binary. Results in the C64 shell use hex.
- `Ctrl-E` means hold the Commodore keyboard's CTRL key while pressing E. Use the corresponding emulated key in VICE.
- `F2 → F1` means load a source name and then build the source buffer. `F3` runs the selected published unit. Where two units have similar filenames, use the displayed unit name to confirm the selection.
- Chapter examples link to source files in the project. The demo contains the five saved DLLs for the first project and many of the stock examples. For other source files, copy them into a writable D81 as SEQ files. Appendix procedures in [chapter 1](01-editor.md#transfer-a-source-file-from-your-host) explain how.
- Some typed forms depend on the signed distribution. Use the signed disk linked from the [project README](../../README.md) for this book. The walkthroughs were designed for standalone with 128 KiB REU and ReadyOS with 128 KiB or 1 MiB REU. VICE is a convenient place to run them. Refer to the project README for the current hardware verification status.

[Begin chapter 1](01-editor.md)

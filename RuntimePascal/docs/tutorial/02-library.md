# 2. Replace a dependency

[Previous chapter](01-editor.md) · [Workshop map](README.md) · [Next chapter](03-pascal.md)

This lab moves through three different forms of the same library. First you compile source, then you release linked code while keeping published DLLs in the session, and finally you reconstruct the graph from disk in a new session. Watch the selected unit in the shell as you move among these forms.

## Read the graph before building

Start in a clean session. Each F2 loads a source file and each F1 builds the current buffer. Build in this order.

| File | Declared unit | What it exports or uses | F3 if selected |
| --- | --- | --- | --- |
| [A.PAS](../../examples/a.pas) | `A` | `Value: byte` returns 10. | `$0A` |
| [B.PAS](../../examples/b.pas) | `B` | `Value: byte` returns `A.Value() + 2`. | `$0C` |
| [C.PAS](../../examples/c.pas) | `C` | `Value: byte` returns 9. | `$09` |
| [D.PAS](../../examples/d.pas) | `D` | `Value: byte` calls `A`, `B`, and `C`, and adds one. | `$20` |
| [CHECKD.PAS](../../examples/checkd.pas) | `CheckD` | `Value: byte` calls `D.Value()` twice. | `$40` |

Use Ctrl-W after the fifth build. All five declared unit names should appear. The selection marker should be on `CheckD`. If you run `D` and get `$20`, you have simply selected a different unit. F8 cycles through the registered slots. Ctrl-D can show a source name such as `CHECKD.PAS` and a different selected DLL after F8.

Look at the arithmetic in `D`. Its direct call to `A` contributes 10. Its call to `B` contributes 12 because `B` also calls `A`. Add 9 and 1 and you get 32, or `$20`. `CheckD` doubles this to 64, or `$40`. Shared providers are resolved once per dependency closure even when the code calls them repeatedly.

## Change a routine while a caller keeps its binding

Load `D.PAS` again, open Edit with Ctrl-E, and replace the last `+ 1` in its result expression with `+ 2`. Press F1. The footer should read `BUILT`. F3 in the editor should produce `$21`. Leave Edit with RUN/STOP, select `CheckD` with F8, and press F3. It should return `$42`. The `CheckD` source has never changed during this part of the lab.

![VICE capture of the Runtime Pascal editor after F1 published the changed D source. The footer reads BUILT.](../../screenshots/02-built-d.png)

Load the original `D.PAS` again to recover its saved text, press F1, and run `CheckD` for `$40`. Then load [D2.PAS](../../examples/d2.pas), press F1, and run `CheckD` for `$42` again. `D2.PAS` declares unit `D` and exports the same `Value: byte` in the same interface position. That is why the build replaces the same library entry.

```text
CheckD machine code ──► D slot, gate 0 ──► linked D body

First publication        same gate 0        body returning $20
Compatible replacement  same gate 0        body returning $21
Release                  gate parked        restore before Run
```

The caller uses a resident gate associated with the provider's slot and export position. When the provider changes, the runtime can put the code at a different address and update that gate. The candidate still has to pass the published interface checks. A provider can append exports where space allows. Keep the names, order and signatures of all existing exported entries. An exported variable can occupy both a getter and a setter entry, so it also participates in this ordered contract.

## Watch an incompatible replacement fail

With the working `D` registered, load `D.PAS` into the editor. Change both declarations of `Value: byte` to `Value: word`. Both declarations must agree so the candidate gets as far as linking. Build from the shell for the full diagnostic. Expect error `$04`, with `D.VALUE` identified as the expected export and a signature mismatch. The previous `D` remains available. Select `CheckD` if needed and run for `$42`.

If you change only the implementation header, the compiler can report a source declaration error earlier in the process. That is a useful second exercise. A syntax or declaration error proves that the candidate source has a local problem. A signature mismatch at publication proves that the candidate and the already published identity disagree.

Restore `D2.PAS` and successfully build it again before saving your graph. The form just tested is worthwhile in production. Refactor a body freely, keep its public shape stable, and let the existing callers demonstrate compatibility.

## Release code and unload deliberately

Run `CheckD`, display Ctrl-W, and then press F6. The registry remains available and the list can display parked units. Press F3 and expect `$42`. The runner checks the root's dependency closure, validates and places missing code, restores the gates and runs the root. Each unit's listed residence describes that unit alone. Its dependencies may need a restore on the next Run.

Select `D` and press Ctrl-R to release only its linked code pages. Select `CheckD` and run. The caller causes `D` to activate again as part of its closure. A DLL can remain a valid compile-time provider while parked, because its name and signature remain in the registry.

Ctrl-U removes the selected unit and frees its slot if the dependency graph permits it. While `CheckD` imports `D`, select `D` and try Ctrl-U. Expect `$11`. Parking `CheckD` still leaves it registered, so the protection continues to apply. To remove `D`, unload `CheckD` first. To remove `A`, remove both `D` and `B` first. Rebuild any unloaded parts before the disk section.

| Command | Source buffer | Registry and canonical object | Linked code | Mutable state |
| --- | --- | --- | --- | --- |
| F5 | Clears source | Retained | Session can still run | Retained |
| Ctrl-R | Retained | Selected unit retained | Selected code released | Retained |
| F6 | Retained | All units retained | All code released | Retained |
| Ctrl-U | Retained | Selected unit removed if unused | Selected code released | Owner state ends with removal |
| Compatible F1 replacement | Candidate remains as edited text | New object published in same slot | Gates update to new body | New owner state initializes from the candidate |

An application session can also hold Heap allocations and built-in provider state. See [chapter 6](06-state.md) for their lifetime. The table's last column describes state owned by the DLL.

## Save and reload the whole graph

On a writable copy of the clean disk, select each unit and use Ctrl-O to save it. Use `A.RPD`, `B.RPD`, `C.RPD`, `D.RPD`, and `CHECKD.RPD`. The names of dependency files matter because the loader derives them from the import's unit name. The root file name is the one you explicitly type. Compiled objects are SEQ data files with metadata, code and an integrity trailer, so use the runtime's Save DLL command to create them.

A source file and a DLL file can share a stem. `D.PAS` is still the original source even when `D.RPD` holds the implementation built from `D2.PAS`. If you use the demo disk, the five saved names are already present. Use the clean disk or a fresh workspace copy for the explicit save exercise. The loader makes no claim about who produced a file. Choose trusted DLLs, since their payload executes native instructions.

Start a fresh session using the disk you saved or the published demo. Press Ctrl-L and enter `CHECKD.RPD`. The loader opens the requested root, discovers missing dependencies and publishes them in dependency order. It reuses any dependencies already registered in a warm session. Expect `CheckD` to be selected when the command succeeds. Run for `$42`, press F6, and run for `$42` again.

![VICE capture of the shell after a fresh CHECKD.RPD load. The display shows DLL LOADED and RESULT $42.](../../screenshots/05-cold-library.png)

Try Ctrl-I instead of Ctrl-L in a second fresh session. Ctrl-I loads a single named object and expects its dependencies to be registered. It is useful when you want to step through dependency admission explicitly. For example load `A.RPD`, `B.RPD`, `C.RPD`, and `D.RPD` in order, then use Ctrl-I on `CHECKD.RPD`. If a dependency is absent, use Ctrl-L or register the prerequisite before retrying. A source Build likewise expects the provider to be registered. Load or build the missing provider, then return to the source buffer and press F1.

A failed Ctrl-L identifies the file and import that failed when that information is available. The loader rolls back new units from that load and restores the prior selection. A full library, mismatched ABI, corrupt object, or dependency cycle can all prevent admission. Check the specific line following the numeric error.

## Exercises and checks

1. **Touch a transitive provider.** With `D2.PAS` registered, change `A.Value` in the editor to 11 and rebuild only `A`. Select `CheckD` and run. A's contribution rises both directly and through B. The expected result is `$46`. Restoring `A.PAS` by F2 and F1 returns the graph to `$42`.
2. **Separate identity from filename.** Save a source reading `unit D;` as `ALTD.PAS`. Build it while `D` is registered. Ctrl-W still lists `D`. Save the published result as `ALTD.RPD`; selecting this explicitly as a root can work, but another saved DLL that depends on `D` looks for `D.RPD` when the unit is absent.
3. **Prove the disk dependency.** On a disposable host-side copy, remove `C.RPD` while leaving `C.PAS` present. In a fresh session load `CHECKD.RPD` using Ctrl-L. Loading fails until a compatible `C` is registered or `C.RPD` is restored. Repeat with the original disk to check that the five-module closure works.
4. **Account for directory slots.** Try to unload a provider with a parked caller, then unload the caller first and retry. The order follows the graph, and code residence is independent of it.

[Next chapter](03-pascal.md)

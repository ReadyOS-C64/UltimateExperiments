# 5. Design a DLL interface

[Previous chapter](04-data.md) · [Workshop map](README.md) · [Next chapter](06-state.md)

An interface answers three questions. Which names can callers use? What does each call copy or borrow? What can a replacement change while existing callers remain registered? Learn to answer all three by building a numeric API, a shared array API, and two by-value aggregate APIs.

## Give an import a clear name

Build [ACTIONS.PAS](../../examples/actions.pas), then [ACTIONRUN.PAS](../../examples/actionrun.pas). The second file declares unit `ActRun`. Its implementation includes these lines.

```pascal
uses Actions;
procedure Add(amount: word); external Actions.Add;
```

`Add(255 + 1)` resolves to the explicit local alias and passes a word. `Read()` resolves by looking at `Actions` in the `uses` list. You could spell it `Actions.Read()` to make the dependency visible at the call. The first two runs of the caller return `$0100` and `$0200`. The caller has no tally of its own. The live tally belongs to the loaded `Actions` DLL.

Use a qualified name if two units in `uses` both publish the same name. An explicit external alias is useful if the provider's public name is shared or if several statements would benefit from a short local name. The alias declaration and provider interface must agree on argument types, modes, and results. Argument identifiers themselves can differ. A missing unit named in `uses` reports `$15`. An ambiguous unqualified match reports `$14`. An unavailable qualified import or a signature mismatch reports `$04`, with a named import when the shell can identify it.

Build [TYPEDEMO.PAS](../../examples/typedemo.pas), then [TYPEUSE.PAS](../../examples/typeuse.pas). `TypeDemo.Count` aliases `integer`. The caller also defines a private `Count` alias, this time for `word`. The aliases have the same scalar representation and public signature. The function advances a total by two and returns the total plus one when the separate `Active()` export is true. Expect `$0003` and `$0005` on the first two runs. Both the call and the Boolean result retain their types.

A byte-valued expression can widen when passed as a compatible word value. A `var word` parameter requires a writable word location. Designing the procedure around writable words changes the contract and the caller's obligations. The same principle applies to aggregate arguments.

## Publish shared data and borrow a piece of it

Build [GRID.PAS](../../examples/grid.pas), [ROWREAD.PAS](../../examples/rowread.pas), and [VIEWGRID.PAS](../../examples/viewgrid.pas) in that order. The third source builds unit `ViewGrid`.

```text
                 Grid.Home() ──^word──► RowRead.Deref
                    │
ViewGrid.Value ─────┤                          add the reads ──► $122A
                    │
                 Grid.Cells ──var array──► RowRead.Second
```

`Grid.Home()` returns the address of `Cells[128]`, which `RowRead.Deref` reads as `$1200`. The same `Grid.Cells` is passed by reference to the zero-based open array parameter of `RowRead.Second`. Its index 1 reads the caller's `Cells[129]`, or `$002A`. Both accesses reach storage owned by `Grid`. From the shell, choose `Change` with Ctrl-F in `ViewGrid`. The procedure assigns `$0003` to that second element. F3 now gives `$1203`.

Build [GRID2.PAS](../../examples/grid2.pas), whose declaration is still `unit Grid`. Re-select `ViewGrid` with F8 and run for `$202A`. The new implementation supplies `$2000` and reinitializes the shared array. Now try [GRIDBAD.PAS](../../examples/gridbad.pas). It shifts the declared range of `Cells` from `128..130` to `127..129`. The array still contains three words, but the interface includes the lower and upper bounds that compiled clients use. Expect a replacement compatibility error `$04`; run `ViewGrid` again for `$202A`. The shell evaluates the proposed public contract before it changes the live unit.

Use a public array when multiple clients need direct access to the same layout. Use a function or procedure to keep the storage and its bounds private when the data owner may change its representation. Declare the smallest contract that serves the caller.

## Copy a fixed array across a value boundary

In a fresh signed session, save these two units under `ARRLIB.PAS` and `ARRUSE.PAS`. The first exposes a fixed array by value. Build it first.

```pascal
unit ArrLib;
interface
type Row = array[7..9] of byte;
function Score: word;
function Pick(Arg: Row): Row;
implementation
var Data: Row = (1, 2, 3);
    Target: Row;

function Pick(Arg: Row): Row;
begin
  Arg[7] := 4;
  Exit(Arg)
end;

function Score: word;
begin
  Target := Pick(Data);
  Exit(Target[7] * 16 + Data[7])
end;

end.
```

```pascal
unit ArrUse;
interface
function Score: word;
implementation
uses ArrLib;
type Row = array[7..9] of byte;
var Data: Row = (2, 3, 4);
    Target: Row;

function Score: word;
begin
  Target := ArrLib.Pick(Data);
  Exit(Target[7] * 16 + Data[7])
end;

end.
```

Build and run `ArrLib` for `$0041`. Build and run `ArrUse` for `$0042`. Each high nibble measures the returned array's changed element. Each low nibble exposes the original input element from the caller's own storage. Build a replacement for `ArrLib` changing 4 to 5 inside `Pick`. Run the existing `ArrUse` for `$0052`.

The two distinct `Row` aliases in this lab describe the same fixed-array shape. Change the provider's range to `array[6..8] of byte` and update its indices accordingly so its own source makes sense. The new public shape should be rejected as a replacement. `ArrUse` still returns `$0052`. Use F6 and run it again to see the same behavior after re-linking. A compatible contract works both through a published call gate and after the runtime rebinds it.

This lab uses three-byte arrays deliberately. The input remains live while the callee works with its own copy and the caller reserves space for the result. Signed fixed-array calls check element width and both bounds. For larger data, choose the call form with the [owned storage, packed frame, and temporary copy budgets](../reference/limits.md#count-aggregate-bytes-at-their-destination) in view.

## Mix a nominal record with a bounded string

Start from a clean library or unload the preceding small units in caller-first order. Save the following source as `MIXLIB.PAS`, then build it. Its public signature carries a bounded string by value and a nominal record by value.

```pascal
unit MixLib;
interface
type Cell = record Flag: byte end;
function Pick(Item: string[7]; Data: Cell): string[7];
implementation

function Pick(Item: string[7]; Data: Cell): string[7];
begin
  if Data.Flag = 2 then Exit(Item + '!') else Exit(Item)
end;

end.
```

Build and run this caller as `MIXUSE.PAS`.

```pascal
unit MixUse;
interface
function Score: word;
implementation
var Sample: MixLib.Cell = (2);
    Target: string[8];

function Score: word;
begin
  Target := MixLib.Pick('OK', Sample);
  Exit(Length(Target))
end;

end.
```

Expect `$0003` because the result is `'OK!'`. Set `Sample`'s initializer to `(1)` and expect `$0002` from the newly published caller. `Target` is a separate owned string with room for eight characters. The provider still accepts and returns a value with a seven-character capacity. The active length travels with the value. When creating a record argument for a public nominal type, use the defining unit's type name. Compare `MixLib.Cell` with the structurally matching fixed array aliases from the previous lab.

For a borrowed string, the destination's live capacity protects writes to the original storage. For a value result, the routine's result type and the receiving destination both define bounds. Design the call to make either copy or mutation intentional. If you only need a few flags or counts, passing scalars keeps the interface small.

## Choose the ownership at each boundary

| Signature or declaration | What a caller should expect |
| --- | --- |
| `function Get: word` | A new independent scalar result. |
| `procedure Adjust(var Amount: word)` | A write may affect the owner's selected word. |
| `function Pick(Arg: Row): Row` | The callee can edit its copied argument and return a new value with the declared fixed bounds. |
| `function Read(var Row: array of word): word` | A view into its caller's array, indexed from zero with the actual length. |
| `function Home: ^word` | A handle into checked storage. Its owner and lifetime matter even after the immediate call returns. |
| `var Cells: array[128..130] of word` in the interface | Public storage with a fixed shape and a shared owner. |
| `function Pick(Item: string[7]; Data: Cell): string[7]` | A value contract for the exact supported string capacity and exported nominal type. |

Preserve public names and signatures in their original order for in-place replacement. Append a new export when its signature is needed alongside the old one. Change one interface property at a time when testing a rejected replacement. A failure from the parser or an unrelated missing import provides different information than the compatibility check you meant to exercise. Build providers before callers, record the return of the old caller, and run it again before saving any newly built object.

## Exercises and checks

| Change | Expected check |
| --- | --- |
| In `ActRun`, remove the alias and call `Actions.Add(255 + 1)` directly. | A fresh `Actions` starts at zero, so successive caller runs still give `$0100` and `$0200`. |
| In `Grid2`, change only the initializer from `$2000` to `$2100`. | The already-registered `ViewGrid` can run for `$212A` after publish. Its writes still target `Grid.Cells`. |
| In `ArrLib`, return `Arg` without assigning to it. | A compatible replacement makes `ArrUse` return `$0022`. The high and low nibbles both reflect its own input of 2. |
| In `MixUse`, introduce a private record with `Flag: byte` and declare `Sample` to use that type. | The public call needs `MixLib.Cell`. Restore that qualification before the replacement exercises. |

[Next chapter](06-state.md)

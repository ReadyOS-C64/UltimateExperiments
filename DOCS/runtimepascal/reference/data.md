# Arrays, strings, Records, and pointers

An owned declaration allocates state when its DLL is published. A routine local lasts for one activation. A `var` formal borrows an existing cell or aggregate for the call. A value formal gets its own copy. A checked pointer can designate an eligible cell while retaining the checks associated with that cell's owner and shape.

| Kind | Owned declaration | Typical formal or result |
| --- | --- | --- |
| Fixed scalar array | `array[4..6] of word` or `array[3] of byte` | `var data: array of word` borrows a zero-based view. A named fixed shape can also be a value formal or result in the signed build |
| Bounded string | `Text = string[12]` | `var text: string` borrows a caller's bounded string. A named bounded shape supports value arguments and results in the signed build |
| Named Record | `Cell = record Count: word; Mark: byte end` | The signed build supports compatible typed Record references, value formals, and results for its supported layouts |
| Array of Records | `array[5..6] of Cell` | Pass a selected row or field as a typed argument. Public array views and managed fixed-array values have element-shape restrictions |
| Checked pointer | `p: ^word = nil` or `p: ^Cell` | A scalar or named Record pointer can take part in a supported typed call and pointer-return expression |
| Scalar reference | Destination such as a variable or `Cells[i]` | `procedure Bump(var Value: word)` updates the supplied cell |

## Fixed arrays

Declare the lower and upper bounds with `array[lo..hi]`. Bounds are inclusive, unsigned 16-bit constants. The shorthand `array[N]` declares `N` elements starting at zero. The disk examples often use `byte` or `word`. `char` and `integer` use their scalar storage widths.

```pascal
type Slots = array[300..302] of word;
var a, b: Slots = ($1200, $0034);
var bytes: array[4] of byte = (1, 2);

procedure Nudge(var cells: array of word);
begin
  cells[0] := cells[0] + 1
end;
```

Here both `a` and `b` start with three independent elements. Their final element is zero. `Nudge(a)` updates `a[300]`. The caller indexes an owned fixed array with its declared bounds. A borrowed open array starts at zero and carries the element count. An invalid read, write, or checked address reports `ERROR $16`. [Array provider](../examples/arrmath.pas) · [Array caller](../examples/arrcall.pas)

The array domains preview accepts a private named numeric subrange such as `type Index = 300..302; Slots = array[Index] of word;`. An alias of `Slots` keeps the same inclusive bounds in unit variables and in routine locals.

The enum-array preview also accepts a private scalar array indexed by an enum or an enum subrange. For example, `type Shade = (Red, Green, Blue); Tint = Green..Blue; Palette = array[Tint] of byte;` can declare unit variables and routine locals. Aliases of `Palette` keep the `Shade` identity and the `Green..Blue` bounds. Use a member such as `A[Green]` or a directly named ordinal scalar such as `A[Tone]`. An index of a different enum type or a raw number produces a syntax diagnostic. `Red` belongs to `Shade` and produces `ERROR $16` at Run because it lies outside `Tint`. A valid element can be passed as a scalar `var` argument. This preview defers general index expressions, enum-indexed public arrays, Record shapes, and whole-array copies, arguments, and results. [Build the previews](../build.md#build-the-ordinal-previews)

A fixed-array value has a declared element type and bounds. Keep both consistent at a published call boundary. A value copy puts the elements into independent storage. Copying a pointer variable gives two handles to the same target cell. The compiler can also use supported fixed-array leaves of Records. The shared aggregate arena holds up to 512 bytes of owned array, string, and Record storage per DLL. A routine-local array uses the 128-byte packed allowance shared with other aggregates in that routine. Executable code and aggregate initializers also compete for the compiled payload. [Storage budgets and boundary checks](limits.md#count-aggregate-bytes-at-their-destination) · [Two-module fixed-array value example](../tutorial/05-contracts.md)

```text
Caller owns a[300..302]
   var data: array of word ──► Same three cells, viewed from index 0
   value data: Slots       ──► Copy of three cells, retaining bounds 300..302
```

A public fixed scalar array supports qualified indexed reads and writes and can supply a borrowed open-array view. For example, `Grid.Cells[129] := 3` changes that cell using the published origin of 128. A procedure with `var Row: array of word` can receive `Grid.Cells` and refer to that same cell as `Row[1]`. Publish the owner first. Keep the public shape compatible when replacing it. [Grid](../examples/grid.pas) · [Indexed reader](../examples/rowread.pas) · [Borrowed view](../examples/viewgrid.pas) · [Compatible replacement](../examples/grid2.pas)

A left-hand subscript is evaluated before the value it will receive. Capture a designator in a checked pointer or pass it by reference if the calling code needs to keep using the same cell while another index changes.

## Bounded strings

A `string[N]` has a declared capacity from 1 to 255 bytes in unit-owned storage. Its current-length byte is followed by room for up to `N` characters. A routine-local string uses its capacity plus that byte from the frame's 128-byte packed allowance. `Length(Text)` gives the current number of characters. Character indices start at 1 and end at the current length. Assign a whole string to build or resize it and assign a character at a valid index to replace that character.

```pascal
type Caption = string[12];
var Text: Caption = 'C64';

procedure Bracket(var Item: string);
begin
  Item := '[' + Item + ']'
end;
```

`Bracket(Text)` produces `[C64]`. The string operands evaluate left to right, with the destination committed after capacity checks. `Text[2]` yields the byte for `C`. `Text[0]` or `Text[6]` reports `ERROR $16`. The same status applies to a copy or concatenation that exceeds destination capacity. The destination keeps its previous value on an overflow. Supported byte expressions can be concatenated as single characters, including indexed characters and byte-returning calls. [Character formatting](../examples/chrfmt.pas) · [Overflow and self-concatenation](../examples/trywrap.pas)

Whole strings can be copied and compared with `=`, `<>`, `<`, `<=`, `>`, and `>=`, including when one or both operands are borrowed. Ordering compares character bytes in sequence, with length deciding if one value is a prefix of the other. `var item: string` receives both current length and capacity from the caller. It can forward the same borrow to a compatible callee. Copying a borrowed string into an owned string saves the bytes in the owner's state. [String comparison](../examples/matchstr.pas) · [Mailbox provider](../examples/mailbox.pas) · [Mailbox caller](../examples/sendmail.pas)

Use a bounded string type in a signed value signature when the procedure should receive its own copy or return a string. Keep published capacities consistent across call and replacement. Eligible bounded-string expressions include returned strings, named string constants, `Length` of those expressions, and checked indexing. A named string constant stays read-only. [Named string constants](../examples/txtconst.pas) · [Constant indexing](../examples/txtindex.pas)

## Packed Records

A Record stores fields in declaration order. A `byte` occupies one byte and a `word` occupies two, low byte first. Fields in a comma group share a type. The signed compiler supports earlier named Record types as nested fields and supported fixed scalar array and bounded string fields within a Record. Each Record fits within 32 packed bytes. A unit can declare up to 16 fields across its Record definitions. Managed-call metadata, the aggregate arena, and the DLL payload impose additional limits on large combinations.

```pascal
type
  Point = record X, Y: word end;
  Entry = record Position: Point; Mark: byte end;
  Rows = array[5..7] of Entry;
var
  First, Last: Entry = (($1234, 2), 'A');
  Table: Rows = (((1, 2), 'X'), (), ((3)));
```

Each Record has an independent initializer. Lists follow field declaration order, and a nested Record uses a nested list. Missing trailing fields and rows start at zero. In this example `Table[6]` starts all zero. In `Table[7]` the nested `X` is 3 and the rest of the row is zero. Access paths such as `First.Position.Y` and `Table[i].Position.X` yield scalar cells. A whole supported child or row can also be copied or passed when the callee declares the same Record type. [Record initializers](../examples/recinit.pas) · [Initialized rows](../examples/rowseed.pas) · [Record assignment](../examples/recasgn.pas)

A Record type has nominal identity. Two declarations with the same fields and packed width can have different identities. An alias of an existing type retains its identity. A qualified name such as `Provider.Cell` refers to that provider's public type. Match that type in value or pointer parameters and results. With a value call, the parameters are independently staged and a managed result is committed after validation. Lend a whole Record through a checked pointer such as `^Cell`, or lend an eligible scalar field to a scalar `var` parameter. [Type and call forms](types-and-calls.md)

Use a bounded index for a row first, then select its fields. Both operations preserve their width if the field crosses a page boundary. [Indexed records](../examples/recordar.pas) · [Record pointer](../examples/recptr.pas) · [Indexed row pointer](../examples/recrowp.pas)

### Select a field from a Record value result

Build with `RECORD_VALUE_SELECTORS=1` to select a scalar field from a local function's Record result. For example, if `MakeRow` returns a Record with a nested `Position` field, the expression `MakeRow(1).Position.X + 1` evaluates `MakeRow` once, reads `X` from its result and releases the temporary. A direct field such as `MakeRow(1).Tag` works the same way. The selected field keeps its declared byte or word type. [Build and verify the preview](../build.md#build-record-value-selectors) · [Word and byte field fixtures](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/tests/record_selector_vice.py)

### Read a bounded string field at the Record width limit

A single `string[31]` field occupies all 32 bytes of a Record, including the length byte. The following arrangement gives a routine a separate text value for inspection.

```pascal
type Sample = record Text: string[31] end;
var Item: Sample;

function Value: word;
var Probe: string[31];
begin
  Item.Text := 'OK';
  Probe := Item.Text;
  Exit(Length(Probe))
end;
```

With `Value` declared in the interface, this gives `$0002` on the tested standalone and ReadyOS disks. Increasing the field to `string[32]` gives `$03` at Build because the Record would occupy 33 bytes.

The direct expression `Length(Item.Text)` returned `$0002` on the original demo in standalone and backed ReadyOS. In a PAL test at 256 KiB on the ReadyOS REU-cache disk, the direct expression instead printed `$00` for the same 31-character capacity. `Item.Text[1]` still read the character `O`. The separate copy above returned `$0002` on that build. [Aggregate capacity checks](limits.md#count-aggregate-bytes-at-their-destination)

## Checked pointers

Declare `^byte` or `^word` for scalar cells, with `^char` and `^integer` available through the scalar type rules. For a named Record, declare `^Entry` and use `p^.Field`. Owned and supported local slots start at `nil` unless given a supported initializer. A dereference of `nil` reports `ERROR $17`. Assign or compare pointers with compatible pointee types, or use `nil`. Boolean `and` short-circuits, so a nil check can guard the dereference.

A compatible Record pointer result also supports chained fields, as in `Pick()^.Position.X`. A caller can use a qualified alias for the provider's Record type and declare an external function that returns a pointer to that type. The selector still works after F6 releases the linked code. [Record pointer result replay](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/tests/record_selector_vice.py)

```pascal
var cells: array[5..7] of word = ($1234, $5678);
var p: ^word;

procedure Bump(var w: word);
begin
  w := w + 1
end;

function Value: word;
begin
  p := @cells[5];
  if p <> nil then Bump(p[1]);
  Value := cells[6]
end;
```

`@cells[5]` evaluates the subscript once and captures the first element. `p[1]` then designates the next element in the signed build. After the call `Value` returns `$5679`. Pointer subscripting is relative to the captured element and checked against the originating array view. A pointer to an individual scalar has a single cell. The same view can travel through a typed scalar pointer parameter or a supported pointer result. [Checked pointer indexing](../examples/indexlib.pas) · [Pointer parameter reads](../examples/ixread.pas) · [Indexing a pointer result](../examples/callidx.pas)

| Expression | Effect |
| --- | --- |
| `@number` | Capture a compatible owned scalar |
| `@cells[i]` | Capture the checked element of an owned fixed scalar array |
| `@text[i]` | Capture an owned bounded string character as a signed `^byte` pointer |
| `@item.Count` or `@rows[i].Count` | Capture a compatible scalar field of an owned Record or row |
| `@rows[i]` | Capture the named Record row |
| `p^` | Read or write the pointed scalar or select a Record target |
| `p^.Count` | Select a scalar or supported nested field through a Record pointer |

Use typed `var` formals to borrow eligible frame cells, string characters, scalar array elements, or projected fields. Keep those borrows within their activation. Long-lived pointer slots use supported owner-backed targets. For `@cells[i]`, an invalid array index fails at capture with `ERROR $16`. For `p[offset]`, an invalid offset fails at access with `ERROR $17`, the same status as dereferencing nil. The originating view can be narrower than the full array when the address starts at a later element. [Update a live sample through a pointer result](../tutorial/17-grid-tune.md#count-from-the-cell-the-pointer-captured) · [Heap handles for allocated expansion memory](providers.md#heap-blocks)

## Lifetime across builds and runs

| Action | Owned aggregates and pointers | Call-local data |
| --- | --- | --- |
| Repeated invocation in the same session | Current state remains available | Each invocation initializes its own supported locals |
| F6 code release, followed by F3 Run | The runtime restores code as needed and keeps the registered owner's state and eligible checked pointers | A new invocation creates a new frame |
| Successful compatible replacement of the owner | The replacement starts with its declared initial state | New invocations use the replacement |
| Save a DLL to disk, restart and load it | The saved object provides declarations and initializers. Rebuild live values through the program | New invocations start fresh |

[Pascal calls and publication](pascal.md) · [Edit, Run, Release, and disk operations](editor.md) · [Assembler references](assembly.md)

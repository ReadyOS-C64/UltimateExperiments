# Pascal language

[Reference home](README.md) · [Arrays, strings, Records, and pointers](data.md)

The signed C64 distribution compiles Pascal units in the running environment. A source file declares one unit. Its interface states what other units may import, while its implementation supplies the bodies, private declarations, and imports. Build one dependency at a time and keep it registered while building its clients.

## A complete unit

```pascal
unit Counter;
interface
function Value: word;
implementation
var total: reu word = $0100;

function Value: word;
begin
  total := total + 1;
  Exit(total)
end;
end.
```

The outer `end.` terminates the unit. A routine heading and its closing `end;` delimit its definition. Public function and procedure headings are declared again in the implementation. Their parameter names can change as long as their types, modes and order match. The interface orders exports and therefore determines which routine F3 calls first. An interface variable can publish a unit with no routine bodies by supplying state accessors.

The common declaration order is:

1. `unit Name;`, then `interface`.
2. Public type aliases, owned public state, and exported routine headings.
3. `implementation`, then an optional `uses` list.
4. Private type, constant, variable, and external declarations, then routine definitions.

A routine may declare private local variables between its heading and its body. Routine-local declarations have their own scope. Public type names in an interface describe that unit's calls. Use a qualified exported Record name where the signed nominal schema reader supports it.

## Lexical rules

| Form | Meaning |
| --- | --- |
| `Hello_2` | Identifier of 1–8 letters, digits, or underscores, beginning with a letter. Case is ignored. |
| `42`, `$2A`, `%101010` | Decimal, hexadecimal, or binary integer literal. A digit must immediately follow a radix prefix. |
| `'A'` | A character literal carrying the source byte for A. |
| `''''` | An apostrophe character. A doubled apostrophe inside a quoted string likewise contributes one apostrophe. |
| `(* comment *)` or `{ comment }` | Comment acting as white space. The first matching closer ends it. |
| `:=`, `=`, `..` | Assignment, equality or definition, and range delimiter respectively. |

Keep string literals on one source line. Context determines whether an empty or quoted multi-character literal is valid as a string. In a character context, decoded length must be exactly one. The editor counts original source bytes, including comments, when it displays the location of a parser error.

## Scalars, constants, and arithmetic

| Type | Value and ABI |
| --- | --- |
| `byte` | Unsigned 0–255. Ordinary byte expressions wrap at eight bits. |
| `char` | Byte storage and byte ABI. Use character literals for source text values. |
| `word`, `integer` | Unsigned 0–65,535 with the same 16-bit ABI. |
| `boolean` | `false` and `true`, stored as 0 and 1. Logical and comparison expressions produce Boolean values. |
| Named enumeration and subrange in the signed build | Checked ordinal types for private storage and private value parameters or results. [Ordinal limits](#ordinals) |

A named scalar alias resolves to its underlying type for storage and linking. Named types and constants are limited by a shared 16-entry table.

```pascal
type CellVal = word;
const Width: byte = 10;
      Count = Width * 2;
      Enabled = true;
      Caption = 'READY';
```

A numeric constant or initializer can use earlier constants, numeric or character literals, parentheses and arithmetic. An unannotated numeric constant uses the word range. An annotated byte value uses the byte-width arithmetic rules. One-character quoted constants keep their byte interpretation. Empty and longer quoted values can be named immutable strings in the signed distribution.

| Precedence, high to low | Forms |
| --- | --- |
| Grouping | `(expression)` |
| Multiplicative | `*`, `div`, `mod` |
| Additive | `+`, `-` |
| Comparison | `=`, `<>`, `<`, `<=`, `>`, `>=` in applicable type contexts |
| Logical | `not`, followed by `and`, then `or` |

Operators at the same arithmetic level associate left to right. A leading arithmetic sign applies to the first multiplicative chain. Division and remainder are unsigned. A zero divisor reports `$10`. Compile-time constant expressions check during Build, and routine expressions check when evaluated. Calls and other operands evaluate left to right. Logical terms short-circuit. A false left operand of `and` and a true left operand of `or` skip the right operand, including any calls there.

The signed compiler zero-extends a byte when the context accepts a word, including a word value parameter. It retains each call's declared signature. A comparison with a word term or a literal magnitude above 255 can select word width. A wholly byte-width expression retains byte wrapping. Reference parameters require the actual storage width declared by the formal.

```pascal
if (p <> nil) and (p^ = 0) then
  Exit(1)
else
  Exit(0)
```

Here the first comparison protects the dereference. [Pointer rules](data.md#checked-pointers) · [Logic example](../examples/logic.pas)

### Count full chunks and a remainder

Suppose you have 1,000 bytes to send in chunks of 32. Use `div` for the number of full chunks and `mod` for the bytes left over. Enter this unit and save it as `BATCH.PAS` using the [source-entry steps](../tutorial/01-editor.md#start-a-new-source-from-the-shell).

```pascal
unit Batch;
interface
function Value: word;
function Full(Size: word): word;
function Spare(Size: word): word;
function Adjust(N: word): word;

implementation
const Total = 1000;
      Chunk = %100000;

function Value: word;
begin
  { Pack the number of full chunks and the remaining bytes. }
  Exit(Full(Chunk) * $100 + Spare(Chunk))
end;

function Full(Size: word): word;
begin
  Exit(Total div Size)
end;

function Spare(Size: word): word;
begin
  Exit(Total mod Size)
end;

function Adjust(N: word): word;
begin
  (* The leading sign applies after the unsigned division. *)
  Exit(-N div 2 + 1)
end;

end.
```

Build with **F1**. The shell ends with `UNIT BATCH`. F3 gives **`$1F08`**. The high byte `$1F` is 31 full chunks and the low byte `$08` is eight leftover bytes. `Value` uses that packing for the fixed sample size. The two named exports return complete words when you want to try another size.

| Ctrl-F export | Hex argument | Result |
| --- | --- | --- |
| `FULL` | `20` | `$001F`, the unsigned quotient of 1,000 divided by 32 |
| `SPARE` | `20` | `$0008`, the remainder |
| `FULL` or `SPARE` | `0` | `ERROR $10 0000` at Run |
| `ADJUST` | `C` | `$FFFB` |

`ADJUST` illustrates a leading sign. With `N` equal to 12, `-N div 2 + 1` divides 12 by 2, negates the quotient in 16 bits, and then adds 1. The resulting word `$FFFB` is 65,531 in unsigned decimal. If you edit it to `(-N) div 2 + 1`, the grouped negation first produces `$FFF4`. The unsigned division gives `$7FFA` and the final addition gives `$7FFB`. Rebuild between trials. To check grouping at the same precedence, try `N - 3 - 2 + 4 * 2` with the same input. It returns `$000F`.

### Recognize numeric and lexical diagnostics

Build the original `BATCH.PAS` source before each row, then change only the stated part and build again. When testing a Build error, use **Ctrl-G** from the shell to open the source at the diagnostic. After the failed Build, press **F3** for `$1F08` from the last successful publication.

| Edit | What the compiler or runtime reports |
| --- | --- |
| Declare `Chunk = 32 div 0`. | Build gives `$10` at the divisor. The compiler has to evaluate the constant to declare it. |
| In the body of `Full`, write `Exit(32 div 0)`. | Build succeeds. Invoke `FULL` with `20` for `ERROR $10 0000` at Run. The same check applies to `mod` in a routine body. |
| Write the size as `% 100000`, `%100002`, or `$20G`. | Build gives `$02`. The prefix needs an adjacent valid digit, and the token must end before any invalid digit or suffix. |
| Write `Total = 65536` or `Total = $10000`. | Build gives `$03`. A word literal must fit in 16 bits. |
| Declare `Chunk: byte = $100`. | Build gives `$03`. The literal itself must fit in a byte. Use `Chunk: byte = $FF + 2` and make `Value` return `Chunk` to see `$0001`. Each literal fits and the computed byte wraps. |
| Rename every occurrence of `Chunk` to `VeryLongX` or `_Chunk`. | Build gives `$03` for the nine-character name and `$02` for the leading underscore. |
| Replace the expression in `Adjust` with `N + -1`. | Build gives `$02` at the second sign. Use `N - 1` for this calculation. |

The brace and parenthesis-star comments in the listing use different closing delimiters. A comment can span source lines. Keep its own closing marker, including when it mentions the other marker as text. [Source tokens](syntax.md#match-punctuation-to-its-position) · [Hex input at the shell](editor.md#running-a-named-export)

### Ordinals

```pascal
type Color = (Red, Green, Blue);
     Shade = Green..Blue;
     Window = 256..258;
var paint: Shade = Green;
    sample: Window = 257;
```

Use a named enum for a closed set of member names. Members follow declaration order. Assignment and comparison preserve the relevant enum identity. An enum subrange restricts the allowed members. A numeric subrange accepts an expression that can be checked against its inclusive bounds. The signed build checks initializers and runtime assignments against the declared bounds. A runtime range failure produces `$1A`. A rejected checked store keeps the previous value. `Ord` yields the ordinal value of a supported enum operand as a number.

Private routines can take and return supported ordinal values. The current source build also supports routine-local enum and subrange variables in fresh stack frames. At each call, a local starts at its explicit initializer or its type's lower bound. A failed range check preserves the previous stack value. For `type Small = 1..9; var Cell: Small;`, the compiler rejects passing `Cell` to an ordinary `var byte` parameter and assigning `@Cell` to a `^byte` pointer. [Reference checks](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/tests/ordinal_reference_vice.py)

A public DLL entry can expose an ordinary scalar signature and assign its input to a checked private ordinal variable. The named ordinal preview also supports checked public enum and numeric subrange value parameters and results. A caller can declare `type Tint = Palette.Shade;` and call `Palette.Echo(Palette.Green)` after loading a provider that exports `Shade`, `Green`, and `Echo`. An unrelated enum with the same member values fails the type check.

The loop preview supports private enum and subrange loop controls. The array domains previews support named numeric ranges and enum index types on private fixed scalar arrays in unit storage and routine frames. Enum indices use the declared enum identity and inclusive bounds.

The `Succ` and `Pred` preview evaluates the operand once. It uses the operand's numeric width or declared ordinal type. For a `Small = 1..9` cell, `Succ(Cell)` raises `$1A` when the cell holds 9. A routine declared with either name can be called through ordinary routine lookup.

The private ordinal reference preview accepts declarations such as `procedure Paint(var Cell: Shade)` in the implementation section. A matching RAM-resident unit cell, routine-local scalar, or forwarded ordinal reference can supply the actual. An enum actual must share the formal's enum identity. A subrange actual must have the same bounds and width. A numeric write is checked at full expression width before the destination changes. Use one-word scalar parameters in the same declaration. Signatures that also need a multiword managed parameter remain deferred. [Build the private reference preview](../build.md#build-checked-private-ordinal-references)

The numeric DLL descriptor carries width and bounds. A call such as `Limits.Bump(Input)` can check those bounds, while `type Window = Limits.Window;` needs an exported name that the current numeric descriptor cannot resolve. Qualified numeric type names, renamed public re-exports, enum identities in public and aggregate array forms, and public ordinal `var` signatures remain open. [Build the previews](../build.md#build-the-ordinal-previews) · [Unit storage example](../examples/ordown.pas) · [Private arguments and results](../examples/ordlocal.pas) · [Routine-local replay](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/tests/ordinal_locals_vice.py)

## State and scope

| Declaration | Lifetime and ownership |
| --- | --- |
| Implementation `var near: word;` | Unit-owned CPU RAM scalar. |
| Implementation `var farval: reu word;` | Unit-owned REU scalar. The compiler emits checked runtime access. |
| Interface `var Count: reu word;` | Owned exported scalar with two typed gates, a getter and a setter. |
| Routine `var saved: word = 12;` | Invocation-local frame value initialized when the routine is called. |
| `var count: word; external Shared.Count;` | Typed alias for another unit's public state. The provider owns its mapping and initial value. |

Owned near and REU scalars accept byte, word, Boolean and matching aliases. Scalar initializers use constant expressions where applicable. Default numeric state starts at zero and default Boolean state starts false. Comma-separated names consume separate slots with independent copies of the initializer. A declaration section can contain multiple groups, each with its own type and initializer.

An imported scalar can also be named directly as `Shared.Count` after registering `Shared`. Reachable reads and writes create separate typed imports. Each public scalar takes two adjacent export entries, so an interface with a public scalar has two entries left for other exports. A compatible provider can change its own CPU or REU placement while clients retain the same getter and setter identities. [Shared state](../examples/shared.pas) · [State client](../examples/shareuse.pas)

Routine-local scalars, pointers, and supported aggregates use invocation storage. A simple local slot defaults to zero, false, or nil. Packed local aggregates can occupy several physical slots. Parameters and locals can shadow an otherwise visible unit variable or constant. Keep an invocation borrow inside that invocation and any nested calls that use it.

## Statements and flow

| Source | Behavior |
| --- | --- |
| `begin ... end` | Compound statement. Separate statements with semicolons. |
| `if condition then a else b` | Select a statement. `else` belongs to the closest unmatched `if`. |
| `while condition do statement` | Test before running a body. |
| `repeat ... until condition` | Execute a sequence at least once. |
| `for i := first to last do statement` | Assign start and evaluate the final value once. Visit unsigned ascending values inclusively. |
| `for i := first downto last do statement` | Inclusive descending form. |
| `for i := 2 to 8 step 2 do statement` | Positive constant step in the signed build. `downto` subtracts the magnitude. |
| `break` | Exit the nearest loop. |
| `continue` | Jump to the nearest loop's next condition or step check. |
| `case selector of ... end` | Evaluate the ordinal selector once and run the matching arm. |
| `Exit(value)` | Return a function result immediately. |
| `Exit` or `Exit()` | Return immediately from a procedure. |

An owned byte or word can serve as a `for` control, including supported local scalars and owned REU state. Keep it unchanged in the body and called routines. The parser rejects direct mutation or nested reuse of an active control. An empty range leaves the initial value assigned. A normal run leaves the last visited value, and the bound check stops before wraparound. A constant step must fit the control width. Zero fails Build. A hidden final-value slot uses part of the unit's bounded work table. [Counted loops](../examples/counted.pas) · [Nested loop controls](../examples/loopjump.pas)

The ordinal loop preview also accepts a private enum or subrange control in unit storage or a routine stack frame. Its endpoints use the declared enum identity or range. A failed range check skips the loop body. If the initial value is valid and the final value fails, the control retains that initial value. [Preview build and replay](../build.md#build-the-ordinal-previews)

In PAL VICE on the downloadable and REU-cache standalone disks, a frame-local word control produced one iteration in the staircase lab's private `for I := 1 to n` variant. An owned unit control gave the expected four iterations. On the downloadable ReadyOS demo the private frame-local variant also completed all four. The [staircase diagnostic lab](diagnostic-labs.md#replace-a-recursive-routine-with-a-loop) uses a frame-local `while` loop that gives `$000A` on both launchers.

A `case` arm can contain several comma-separated constants and, in the signed build, inclusive ranges, such as `10..99, 500:`. Arms are separated with semicolons and an optional `else` can contain a sequence. Duplicate values or overlapping intervals fail at the later label. If nothing matches and there is no `else`, execution continues after the case. Checked nominal enum cases require labels from the selector's enum. [Case ranges](../examples/caserng.pas)

A function must return a value on every reachable path. A final `Value := expression` where `Value` is the function name is also valid. The signed retained-result support permits a supported assignment to the function name or `Result` before its return, with later code still running. An explicit `Exit(expression)` pairs well with early branch exits. A procedure may complete at its closing `end`. [Early exits](../examples/exits.pas) · [Retained results](../examples/saveres.pas)

## Routines and calls

A parameter group such as `function Add(a, b: word): word;` declares two arguments. Semicolons separate differently typed groups, and each name counts toward the up-to-three logical argument limit. Signed typed signatures support scalar value parameters, checked scalar `var` parameters, and the documented aggregate and pointer forms. Copy initializers apply independently to each invoked local. Argument expressions evaluate left to right.

| Form | Resolution |
| --- | --- |
| `Helper(4)` | Same-unit routine, explicit alias, or matching routine from `uses`. |
| `Read` or `Read()` | Parameterless function. A bare in-scope variable or parameter can shadow a routine name. |
| `Math.Add(4, 5)` | Qualified DLL or provider call. The registered interface supplies its type. |
| `function Sum(a, b: word): word; external Math.Add;` | Private alias for a typed external entry. The declared signature must match the provider. |
| `function Next(n: word): word; forward;` | Private forward declaration with a later matching definition. |
| `uses Math, State;` | Immediately after `implementation`, permits unqualified calls to these registered units or providers. |

Local routines and explicit aliases take precedence over the `uses` list. Qualify an ambiguous name. A missing listed unit gives `$15` and an ambiguous call gives `$14`. Zero-argument procedures accept a bare name or `()`. Procedures are statements and produce no expression result.

A later private routine needs a forward declaration before an earlier routine calls it. A forward or public declaration still needs a matching body when it is unused. Source is parsed and checked before reachability prunes unreachable private routines and unused imports. Direct local recursion and linkable dependency cycles are rejected.

```pascal
unit Actions;
interface
procedure Add(n: word);
function Read: word;
implementation
var total: reu word;

procedure Add(amount: word);
begin
  total := total + amount
end;

function Read: word;
begin
  Exit(total)
end;
end.
```

From the shell, build [Actions](../examples/actions.pas) and use Ctrl-F to run `ADD` with `0100`, then `READ` for `$0100`. F3 expects a parameterless first export. A source client can call both exports using their typed signatures. [Action client](../examples/actionrun.pas)

### Publication and lifetimes

Keep public export order and signatures stable during a replacement. A candidate may add exports after the existing list. Moving routine bodies and changing the implementation is fine. Signature checking includes reference or value mode and public aggregate shape where applicable.

A successful replacement reinitializes the replaced unit's owned state. An older caller follows the existing stable gate. Releasing code and restoring it from REU preserves session state. A failed Build leaves the prior version runnable, including its state. Saving an `.RPD` saves a canonical compiled object and its initializers. Loading it into a new session starts a new owned state instance. [Editor and DLL keys](editor.md) · [Session-owned Heap and counters](providers.md)

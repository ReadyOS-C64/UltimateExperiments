# 3. Learn the Pascal dialect

[Previous chapter](02-library.md) · [Workshop map](README.md) · [Next chapter](04-data.md)

A host Pascal programmer brings a useful eye for types and routines. This lab adds the conventions that matter when those routines compile on a C64 and enter a small library. You will walk through arithmetic width, Boolean short-circuiting, procedure calls, forward declarations, loops, and the signed build's private ordinal types.

## Write a routine with an observable result

Start with a [new source buffer](01-editor.md#start-a-new-source-from-the-shell) and save it as `WIDTH.PAS`. Build it in a fresh session. F3 should return `$0101`.

```pascal
unit Width;
interface
function Value: word;

implementation
type Count = integer;
const Base: byte = $FF;
var total: Count;

function Value: word;
begin
  total := Base + %10;
  Exit(total)
end;

end.
```

`word` and `integer` both denote an unsigned 16-bit value here. A `byte` or `char` uses one byte. Pascal identifiers are case-insensitive and use up to eight characters, starting with a letter and continuing with letters, digits, and underscores. `Width`, `Count`, and `total` are three different identifiers. A type alias uses its underlying scalar's public signature. The signed compiler widens a byte to word in this addition, and a word result can represent 257. If you change every declaration driving the expression to byte, the corresponding byte computation wraps at 256 and yields `$01`.

This distinction comes up in three places.

- Assignment and value arguments can widen bytes to words in supported scalar expressions.
- Passing a `var word` argument needs an actual writable word location. A widening conversion creates a value, whereas a reference lets the callee mutate its caller's original location.
- Arithmetic width belongs to the expression's operands and context. Use explicit wider variables when later code depends on keeping the high byte. A literal itself must fit the chosen width.

Try `$1234`, `%10000`, and `17` in place of the constant and result as appropriate. A hex prefix is followed directly by digits. Numeric assignment into a byte declaration is restricted to the byte range before any supported wrap from calculation. Multiplication, `div`, and `mod` bind before addition and subtraction. Equal-precedence operators associate left to right. Put parentheses around a computation whose grouping matters. A leading sign applies to the first multiplicative chain. Division is unsigned, and a zero divisor reports `$10`. For a runnable example, [count full chunks and leftover bytes](../reference/pascal.md#count-full-chunks-and-a-remainder) and check which zero divisors fail at Build or Run.

Identifiers, source filenames, numeric values, and character bytes are different sorts of data. A single quoted character such as `'!'` occupies a byte, and doubling the apostrophe encodes an apostrophe. Whole quoted text appears in string contexts in chapter 4. Both brace comments and parenthesis-star comments count toward source length and diagnostic offsets.

## Use short-circuit conditions as a tool

Build [LOGIC.PAS](../../examples/logic.pas). It uses a private `Touch()` function that increments `hits` each time it is evaluated. Work through the three conditions before pressing F3.

1. `1 = 1 or Touch() = 1` is true after its first operand. `Touch()` never runs here. The assignment sets `n` to 7.
2. `n = 0 and Touch() = 1` is false after its first operand. The second call is skipped.
3. `not (n = 7 and Touch() = 1)` evaluates both operands inside the group. `Touch()` increments `hits` to 1 and returns 1. The `not` makes the whole condition false, leaving `n` at 7.

The returned expression `n * 10 + hits` is 71 decimal, or `$0047`. This is a practical pattern for testing a side-effecting condition. Store a counter and check how many operands ran. It is also useful for avoiding a dereference when a pointer is nil. Write the condition that makes the access safe first.

Boolean declarations have a distinct compiler type, with values `true` and `false`. Comparison results can be assigned to supported Boolean storage or become routine results. Arithmetic uses numeric expressions. Within conditions, comparisons bind before prefix `not`, then `and`, then `or`. Group a condition if its reading order in source is unclear. Build [FLAGDEMO.PAS](../../examples/flagdemo.pas) to inspect an owned Boolean, a `reu boolean`, and updates to both during a Run.

## Trace a returned value and a procedure

Build [EXITS.PAS](../../examples/exits.pas). F3 selects its first export `Value` and returns `$1234`. Use Ctrl-F from the shell to try its other entries.

| Export | Argument entered as hex | Behavior |
| --- | --- | --- |
| `Ready` | `0002` | Returns false from the first branch. |
| `Ready` | `0003` | Returns true after checking the comparison. |
| `Touch` | `0000` | Completes as a procedure without changing the tally. |
| `Touch` | `0100` | Adds 256 to the owned REU word. |
| `Count` | none | Returns `$0100` after the preceding successful Touch. |

A function can return with `Exit(expression)`, and a procedure can use bare `Exit` for early termination. Every reachable function path needs a value. A simple assignment to the function name is the other common pattern. In signed builds the retained scalar result feature also lets a function set and update its result before its final statement. Read [SAVERES.PAS](../../examples/saveres.pas), build it, and run for `$0401`. The enclosed statements set `Value`, call `Touch`, and update `Result` while the routine continues. Early return remains easier for a simple guard, and it makes the boundary of the active result clear.

A public routine signature is already known from the interface. A private routine needs a definition or a matching `forward;` before a call can use it. Build [FLOW.PAS](../../examples/flow.pas) for an example of `while` and persistent state. Its first two runs from a new publication give `$000C` and `$0018`. The second result comes from the same owned `total`, because F3 does not publish a new unit.

## Make loop endpoints and Case values explicit

Build [COUNTED.PAS](../../examples/counted.pas). It sets `stopAt` to 4, then changes that variable while summing 1 through 4. The final expression was captured before the first iteration, so the body still runs four times. An inclusive descending loop over 2, 1, 0 adds three. Expect `$000D`. Use supported owned byte or word controls and leave their updates to the loop. A positive constant `step` works in the signed build, including on a descending loop. The current control reaches only values that fit the remaining interval. An empty interval runs no body. The compiler checks for direct writes or nested reuse of an active control.

Build [LOOPJUMP.PAS](../../examples/loopjump.pas) and trace its `continue` and `break` statements. The `continue` in `repeat` moves to the trailing `until` check. The inner `break` leaves just the inner loop, and the outer `break` runs when `n` is 3. Expect `$0021`. A `while` checks its condition before the body. A `repeat` executes its body before the first check. These differences matter when a loop starts with an empty input.

Now build [CASERNG.PAS](../../examples/caserng.pas). The selector is evaluated once each time the case statement runs. Arms contain constant labels, groups and inclusive ranges in the signed build. `Band(259)` falls to the default and gives 4. `Band(256)` lands in `250..257` and gives 3. Expect `$0403` from the packed result. Try introducing a label `256` in an earlier arm, and the overlapping range should produce a diagnostic. Restore the original source before going on.

A sequence of statements shares scarce compiler and native-code space. Near or REU state and compiler term paging have separate costs. Split related work into small routines or units when a Build reports `$03`. Keep in mind that a new unit also consumes a library slot and a live import in its callers. The 176-term and 160-statement tables can be reused routine by routine with compiler backing. The bankless profile shares those tables across the source unit.

## Use a private enum or subrange for a checked invariant

Load [ORDOWN.PAS](../../examples/ordown.pas). It defines a unit-local enumeration `Color = (Red, Green, Blue)`, a narrower selector range `Shade = Green..Blue`, and an unsigned subrange `Narrow = 256..258`. Its exported `Put` takes and returns a word, and every write to the unit's `cell: Narrow` is checked.

Use Ctrl-F, choose `PEEK`, and expect `$0101` from the initializer. Choose `PUT` with argument `0102` to store the upper bound and get `$0102`. Choose `PUT` with `0103` and expect range error `$1A`. `PEEK` should still return `$0102` because the guard runs before the assignment. Now build [ORDCALL.PAS](../../examples/ordcall.pas). It invokes `Put(258)` from a different unit and adds `$2200`; the result is `$2302`.

Compare that public interface with [ORDLOCAL.PAS](../../examples/ordlocal.pas). Its private functions use `Window` as a value argument and result, and the exported `Value` still uses an ordinary word result. The loop uses `Ord(Green)` to convert a named enumerator to its numeric ordinal. Expect `$0101` from the whole example. A DLL can enforce nominal constraints inside its own unit while keeping an ordinary public signature. The current implementation accepts private ordinal value parameters and results and checks unit storage. Public ordinal-typed signatures, ordinal `var` arguments, and ordinal locals have separate support boundaries. Look up the exact allowed forms before designing a new typed interface.

## Exercises and checks

| Change | Expected check |
| --- | --- |
| In `Width`, declare a word parameter for a private helper, then pass a byte value to it. | The byte can widen in a word value position. With a value of `$FF` and addition by 2 the result is still `$0101`. |
| Move `Touch()` to the first side of the second Boolean condition in `Logic`. | The second condition still fails, but now it runs `Touch()` first. The third condition sees the next call return 2, so the `not` arm sets `n` to 99. Expect `$03E0`. |
| Add `step 2` to `Counted`'s first loop. | The ascending sum becomes 1 + 3. The descending loop still contributes 2 + 1 + 0, and the result is `$0007`. |
| In `OrdOwn`, export the type `Narrow` directly as the `Put` parameter and result. | Rebuild in a fresh source test to isolate the declaration. The compiler rejects an ordinal-typed public routine declaration. Using word again retains the checked assignment in the body. |

[Next chapter](04-data.md)

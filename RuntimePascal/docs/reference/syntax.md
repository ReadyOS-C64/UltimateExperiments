# Source syntax at a glance

[Reference home](README.md) · [Type and call forms](types-and-calls.md) · [Example finder](examples.md)

Start here when the editor highlights a token and you want to check what can appear at that position. The examples use the signed C64 compiler. The unit heading selects Pascal or native Assembly and the surrounding declaration syntax is shared by both.

## Sections of a source file

| Position | Forms to use |
| --- | --- |
| First line | `unit Name;` for Pascal or `assembly unit Name;` for a 6510 implementation. |
| `interface` | `type` declarations, supported public `var` declarations, and `function` or `procedure` headings. A callable export or a public variable gives the unit an entry in the library. |
| Immediately after `implementation` | One optional comma-separated `uses` list, followed by its terminating semicolon. Register those units before building. Built-in provider names can appear here too. |
| Before routine definitions | Private `type`, `const`, and `var` sections. Put a name before the declarations that rely on it. Use an `external` declaration to give a typed routine or state entry a local name, or qualify a call in the body. |
| Routine heading | `function Name(args): Type;` or `procedure Name(args);`. A heading and its matching public or `forward` declaration use the same types in the same positions. The definition can use different parameter names. |
| Pascal routine body | Optional routine-local `var` declarations, then `begin ... end;`. Write a private forward declaration when a routine must call a later definition, and supply its body at unit scope. |
| Assembly routine body | Instructions, labels, and directives through a line beginning with `.endroutine`. A private `data Name;` block holds `.byte` and `.word` entries through `.enddata`. |
| Last line | `end.` closes the unit. Each Pascal routine body or declaration before it has its own semicolon. |

For a routine with no arguments, omit the parentheses or write `()`. In a parameter group, separate names of the same type with commas. A semicolon starts another group, which can have its own type and `var` marker. For instance, `procedure Calib(a, b: word; var outval: word);` has three logical parameters. A type that crosses a call may occupy several words in the native calling sequence.

```pascal
function Sum(x, y: word): word; external Math.Add;
var total: word; external Shared.Count;
function ReadBand(n: word): word; forward;
```

Use the first two declarations in the implementation after their providers are registered. Supply the third with a matching local definition later in the same source. The punctuation before `external` and `forward` ends the heading, and the punctuation after the alias or `forward` ends that declaration. [Routine lookup examples](pascal.md#routines-and-calls) · [Whole-unit example](pascal.md#a-complete-unit)

## Pascal word index

The parser recognizes these words by context. For example, the `of` in an `array` type is followed by an element type, while `case ... of` is followed by arms. Contextual forms such as `Result` and `Length` also have their own rules. Identifiers are case-insensitive. Start an identifier with a letter and keep its letters, digits, and underscores within eight characters.

| Words | Where to find the rules |
| --- | --- |
| `unit`, `interface`, `implementation` | [Sections of a source file](#sections-of-a-source-file) |
| `function`, `procedure`, `forward`, `external`, `uses`, `Exit`, `Result` | [Routines and calls](pascal.md#routines-and-calls) and [return statements](pascal.md#statements-and-flow) |
| `type`, `var`, `const`, `reu` | [Declarations and scope](pascal.md#state-and-scope). A `reu` scalar declaration owns expansion-memory storage. |
| `byte`, `char`, `word`, `integer`, `boolean`, `true`, `false` | [Scalars and constants](pascal.md#scalars-constants-and-arithmetic) |
| `record`, `array`, `of`, `string`, `nil`, `Length` | [Array, string, Record, and pointer forms](data.md) |
| `begin`, `end`, `if`, `then`, `else`, `while`, `do`, `repeat`, `until` | [Statements and flow](pascal.md#statements-and-flow) |
| `for`, `to`, `downto`, `step`, `break`, `continue` | [Loop forms](pascal.md#statements-and-flow) and [loop exercises](../tutorial/03-pascal.md#make-loop-endpoints-and-case-values-explicit) |
| `case`, `of`, `else`, `Ord` | [Case forms](pascal.md#statements-and-flow) and [private ordinal types](pascal.md#ordinals) |
| `div`, `mod`, `not`, `and`, `or` | [Arithmetic and Boolean precedence](pascal.md#scalars-constants-and-arithmetic) |
| `assembly`, `data` | [Native Assembly headers, private data, and relocation](assembly.md#data-relocation-and-reachability) |

Use a bare `break` or `continue` for loop control. `Break()` or `Continue()` instead requests a routine call if you have deliberately declared a routine with that name. `Exit` is intrinsic when normal routine lookup leaves the name unclaimed. `Length(...)` is recognized in an expression after ordinary call lookup. Prefer distinct names for your own routines so the meaning is visible at the call site.

## Match punctuation to its position

| Mark | In context |
| --- | --- |
| `;` | Ends a declaration or separates Pascal statements. A routine body closes with `end;`. In an Assembly body, a semicolon begins a comment after a label, operand, or instruction. |
| `.` | Ends the unit after `end`. Within a name such as `Grid.Cells` or `Item.Total`, it selects a member of a unit or a Record. At the start of an Assembly directive it introduces the directive name. |
| `..` | Inclusive bounds, as in `array[128..130] of word`, a subrange declaration, or a `case` label interval. |
| `:` | Separates a type or result type from a declaration, or a `case` label from its arm. It terminates a local Assembly label, as in `Done:`. |
| `:=`, `=` | Assignment uses `:=`. Type, constant and initializer declarations use `=`. In a condition, `=` compares two values. |
| `<>`, `<`, `<=`, `>`, `>=` | Comparison operators. The types of the operands determine which comparisons are available. |
| `,`, `(`, `)` | Separate names, arguments and initializer items. Parentheses also group expressions, including Boolean conditions and whole-string concatenations. In `lda ($20),y`, they describe a 6502 indirect mode. |
| `[`, `]` | Declare fixed-array bounds or string capacity. In a designator they select an array element, a character, or a signed relative scalar-pointer element. |
| `^`, `@` | `^word` declares a pointer type and `p^` dereferences a value. `@cells[i]` captures an eligible address. In native Assembly, `@Count` can also name near owned state in an instruction operand. |
| `+`, `-`, `*` | Arithmetic. In a bounded text expression, `+` can concatenate text and byte operands. The signed 6502 branch offsets `-2` and `+0` are relative to the next instruction. |
| `$`, `%`, `'` | A dollar prefix starts hexadecimal, a percent prefix starts binary, and an apostrophe encloses text or a character. `''''` is one apostrophe and `''` is an empty string in a string position. |
| `#`, `&`, `<`, `>` in Assembly | `#` makes an immediate operand or marks a constant in a directive. `&Name` is a relocatable routine or data address. `<` and `>` select its low or high byte. |
| `(* ... *)`, `{ ... }` | Pascal comments. Each form closes at its own first matching delimiter. Comments count toward the editor's source offsets. |

Try the [numeric and lexical diagnostics lab](pascal.md#recognize-numeric-and-lexical-diagnostics) to see invalid radix digits, a literal outside its width, a misplaced sign, and an overlong identifier at Build.

## Native Assembly directive index

| Directives | Where to find the rules |
| --- | --- |
| `.endroutine`, `.enddata`, `.byte`, `.word`, `.keep` | [Routine and data layout](assembly.md#data-relocation-and-reachability) |
| `.bcc`, `.bcs`, `.beq`, `.bmi`, `.bne`, `.bpl`, `.bvc`, `.bvs` | [Strict and widening branches](assembly.md#strict-and-widening-branches) |
| `.local`, `.loadarg`, `.load`, `.store`, `.return`, `.depth`, `.call` | [Frames and scalar calls](assembly.md#abi-frames-and-scalar-calls) |
| `.prepare`, `.prepbyte`, `.prepbool`, `.prepref`, `.callprep` | [Preparing a typed call](../architecture/calling.md#prepared-calls-from-assembly) |
| `.loadvar`, `.storevar`, `.loadref`, `.storeref`, `.setptr` | [Owned state, references and typed values](assembly.md#owned-state-references-and-typed-values) |
| `.macro`, `.endmacro`, `.mcall`, `.if`, `.else`, `.endif`, `.repeat`, `.endrep`, `.assert`, `.mlib` | [Macros and macro libraries](assembly.md#macros-and-macro-libraries) |

`.call Target => Output, Args` and `.callprep Target => Output` capture a supported managed result. `.return Value` supplies the declared Record or bounded-string result from a managed-result routine. Check the [type and call forms](types-and-calls.md) for storage and lifetime. For raw instructions, look up the [mnemonic and addressing mode tables](instruction-set.md).

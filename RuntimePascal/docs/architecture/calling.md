# Calls, frames and type contracts

A DLL call has two descriptions. A **logical signature** describes what each source argument means and what the routine returns. Its **physical layout** gives the compiler or assembly frontend the number of hardware stack bytes, the order of those bytes, and the return registers. The two descriptions meet at bind time. A matching word count alone gives the linker too little information to bind a reference or a compound value safely.

## Native scalar call layout

A word is low byte in A and high byte in X on return. A byte or character returns in A. A Boolean returns in A as zero or one. A procedure has no result. Callers should treat Y, the flags, and unused return registers as volatile. Enter generated code with decimal mode clear and the shell's expected memory mapping in effect.

The caller pushes arguments from left to right in declaration order. Within each word it pushes the low byte, then the high byte. It issues a JSR and reclaims the argument bytes after the return. A scalar byte or Boolean passed in a typed word gets a zero high byte.

For a two-word call, use the stack pointer as it is at callee entry before the callee pushes any bytes.

```text
higher address
  $0100 + SP + 6   argument 1 low
  $0100 + SP + 5   argument 1 high
  $0100 + SP + 4   argument 2 low
  $0100 + SP + 3   argument 2 high
  $0100 + SP + 2   JSR return high
  $0100 + SP + 1   JSR return low
                   SP points to next free byte
lower address
```

The 6510 stack is page one and wraps within that page. Generated code checks stack space where its frame or calling path requires it. Its stack preflight can report runtime status `$18`. The assembler's typed helpers recompute argument offsets when a frame or saved-register sequence changes.

## A Pascal unit and its Assembly caller

This is a minimal provider with the same `Math.Add` signature as the disk example.

```pascal
unit Math;
interface
function Add(a,b: word): word;
implementation
function Add(a,b: word): word;
begin
  Add := a + b
end;
end.
```

Build the provider first. This Assembly unit provides a no-argument callable value and uses an explicit alias for the imported routine. The alias and a direct qualified call resolve to the same DLL export.

```asm
assembly unit Bridge;
interface
function Value: word;
implementation
uses Math;
function Sum(a,b: word): word; external Math.Add;
function Value: word;
    .local Saved: word = $fedc
    .call Forward, Saved, #$0110
    .return
.endroutine
function Forward(a,b: word): word;
    .call Sum, a, b
    .return
.endroutine
end.
```

The first call targets a private routine and the second targets the stable import gate for `Math.Add`. In both cases the frontend emits native argument pushes, a JSR, cleanup, and return code. `Bridge.Value` returns `$FFEC` in A/X. A third Pascal unit can use `Bridge.Value() + 1` and returns `$FFED`, as in `ABICALL.PAS`.

For an Assembly routine with a frame, `.local` reserves initialized or zeroed invocation storage, `.loadarg` loads a declared argument, and `.load` and `.store` address named locals. `.return` emits the appropriate frame unwind. The assembler tracks pushes and pulls across supported instructions, so `pha` ahead of `.loadarg` changes the generated offset. When using deliberate raw stack operations such as `txs`, `.depth` tells the assembler the correct transient depth. Take particular care with early exits that also need to unwind the frame.

## Argument kinds and wire descriptors

An early scalar signature fits a one-byte import or export field. Its low two bits give byte result (`1`), word result (`2`), or procedure (`3`). Bits two and three give the scalar argument count. A word function taking two word arguments therefore uses the value `$0A`.

The original full typed descriptor is a little-endian word. Its four nibbles in ascending significance encode argument 1, argument 2, argument 3, and the result. Zero ends the argument list. Any following argument nibble is also zero. A Pascal signature `function F(n: word; flag: boolean): byte` uses `$1031` in this descriptor family, stored as `31 10`.

| Argument kind in the base typed descriptor | Code | Physical words |
| --- | --- | ---: |
| Word value | `$1` | 1 |
| Byte or character value | `$2` | 1 |
| Boolean value | `$3` | 1 |
| Borrowed byte pointer | `$4` | 1 |
| Borrowed word pointer | `$5` | 1 |
| Borrowed byte array | `$6` | 2 |
| Borrowed word array | `$7` | 2 |
| Borrowed string | `$8` | 2 |
| Writable word reference | `$9` | 1 |
| Writable byte or character reference | `$A` | 1 |
| Writable Boolean reference | `$B` | 1 |

Result codes `$1` through `$4` give byte, word, procedure, and Boolean. Supported later versions add borrowed pointer result codes `$A` and `$E` for byte and word pointees. Extended descriptors use counted words and extra tags for bounds and schemas. The object version selects how to decode these extensions. Read its descriptor table using that version before locating relocations or comparing signatures. [Canonical objects and relocations](objects.md)

## Prepared calls from Assembly

A prepared call allows an assembly routine to compute actual values before it emits the typed call packet. Prepare arguments in declaration order.

```asm
    .loadarg first
    .prepare
    lda #1
    .prepbyte
    .callprep Target
```

Here `Target` takes a word followed by a byte. `.prepare` queues a word from A/X, `.prepbyte` uses A with a zero high byte, and `.prepbool` normalizes A. Use `.prepref` with a declared reference operand and `.callprep` with the typed target. The physical stack allocation follows the signature. Two open arrays and one string reference can, for example, occupy six words even though there are three logical arguments. Keep a pending queue within one straight-line preparation sequence. The assembler checks kind, arity, and lifetime of the queue and consumes it at `.callprep`. The signed cases exercise Pascal-to-Assembly, Assembly-to-Pascal, and private Assembly calls.

## References follow the object that owns the bytes

A checked reference routes operations to a specific object, view, or invocation. Numeric CPU addresses have a different contract. The borrowed representation can carry an owner or storage class and, for an open array or string view, a bound. Read and write helpers use that metadata to select CPU or REU access and check the range.

| Source construct | What crosses a supported call |
| --- | --- |
| `value: word` | A two-byte copy |
| `var value: word` | A checked writable reference that updates the original storage |
| `p: ^word` | A width-checked pointer value or `nil` |
| `values: array of word` | A checked view plus bound |
| Bounded `string[N]` value or fixed array value | A typed copy with capacity or shape checked at the boundary |
| Supported Record value | A typed copy derived from its nominal shape |
| Supported borrowed Record | An owner-bearing checked reference with a nominal shape |

A scalar `var` argument can capture compatible unit storage, a local frame slot, a writable array element or record field, or a checked pointer dereference. A qualified scalar DLL variable uses its declared state access contract. A borrowed public pointer result is valid under the lifetime of its owner and backing. Forward it to a compatible pointer argument, dereference it through the checked access, or compare it with `nil`. To test checked arguments from the shell, put the call in a wrapper unit with a scalar export and run that export.

Named public Record identity includes its declaring unit and type name. Aliases retain that identity. Its schema also specifies the ordered field names and kinds and the shapes of nested fields. A type copied into a second unit with identical fields has a different identity. The binder checks both identity and the defined shape. Check record and structured call forms against the signed language matrix before mixing frontends.

Structured results use caller-owned result storage in their supported object families. This is the storage for the result value even when the callee needs scratch or frame space during the call. A borrowed pointer result still uses A/X and retains its owner-bearing representation. Keep those two lifetimes separate when writing an Assembly shim.

## Private ordinal types and the public boundary

A provider can use a checked enum or subrange internally and still expose an ordinary scalar interface.

```pascal
unit OrdLocal;
interface
function Value: word;

implementation
type Window = 256..258;
     Shade = (Red, Green);
var input, k: word;

function Produce(x: word): Window;
begin Exit(x) end;

function Take(x: Window): word;
begin Exit(x) end;

function Value: word;
begin
  input := 257;
  for k := 1 to 3 step 2 do input := input + Ord(Green) - 1;
  Exit(Take(Produce(input)))
end;
end.
```

Here the public result is an ordinary word and the `Window` type stays private to the provider. `ORDLOCAL.PAS` returns `$0101`. Private ordinal value arguments, results, and unit storage use checked lowering. Routine locals use native scalar stack slots and check the full assigned value before writing the slot. [OrdLocal source](../../examples/ordlocal.pas) · [Range-check relocation](objects.md#relocation-classes)

The named ordinal preview supports public value signatures such as `function GetWindow: Window` and `procedure SetWindow(value: Window)` by storing enum identity or numeric bounds in the DLL signature. The standard build diagnoses these signatures during source checking. The combined preview also enables checked loop controls, ordinal array index types, `Succ`, and `Pred`. The private reference preview uses the ordinary scalar reference slot and keeps the ordinal descriptor in compiler metadata. Public ordinal writable-reference signatures require an extension to the shared object contract. [Ordinal language reference](../reference/pascal.md#ordinals) · [Preview build recipes](../build.md#build-the-ordinal-previews)

## Inspecting a call in a monitor

1. Build the provider, dependent, and any optional diagnostic caller on the same profile. Keep the expected scalar result with the example.
2. Run the dependent once so the gate and linked code are installed. Break on the gate using the symbol map and directory or a trace of your own image.
3. Check the three-byte gate. Its active form is a JMP absolute to the provider entry. At that entry compare stack bytes with the left-to-right layout above.
4. Inspect A/X on return and check the caller's restored stack pointer after argument cleanup. For a state reference, also inspect the documented owner or heap handle path.
5. Release linked RAM with F6 and repeat. The provider's linked address may move. The call's interface, the stable gate, and the live declared state give you the expected comparison points.

[Architecture index](README.md) · [Library and runtime state](library.md) · [ReadyOS and diagnosis](readyos.md)

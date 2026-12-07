# Type and call forms

[Reference home](README.md) · [Source syntax](syntax.md) · [Storage and access](data.md)

Choose a type in two steps. First decide where the bytes live. Then decide whether a routine receives a fresh value, a writable reference, or a checked pointer. A type name can be valid in a variable declaration and have a more specific spelling at the call boundary. For example, a caller owns `string[20]`, a copying argument declares `string[20]`, and a borrowing argument declares `var S: string`.

## Values, writable references, and checked pointers

| Source formal | Example actual | What the callee can do |
| --- | --- | --- |
| `n: byte`, `c: char`, `n: word`, `n: integer`, `ok: boolean` | A compatible expression or constant | Use its own value. `char` has byte storage and `integer` has the same unsigned word representation as `word`. |
| `var n: word` or `var n: byte` | A compatible writable variable, field, element, or dereference | Read and store the original scalar. A conversion can produce a word value, while a writable word argument needs a word cell. |
| `var ok: boolean` | A writable Boolean cell | Read and modify the same flag, with the declared Boolean kind. |
| `var items: array of word` or `var items: array of byte` | A compatible fixed scalar array or a borrowed view | Read and write the original elements with zero-based indices and the caller's element count. |
| `items: Row`, with `Row = array[7..9] of byte` | A fixed array with the declared element width and bounds | Work on a by-value array copy. Its first element is still index 7. |
| `var text: string` | A writable bounded string or forwarded borrow | Edit the original string. The current length and capacity both come from the caller. |
| `text: string[8]` | A compatible string expression, including a character in a supported text position | Receive bounded content in a value argument. The argument has a declared capacity. |
| `item: Reading` | An eligible Record with the same nominal identity | Work on a copy. The Record layout used for a call is part of its typed signature. |
| `p: ^word` or `p: ^Reading` | A compatible address, pointer value, or `nil` | Access the designated scalar or Record during the call. The pointer's kind controls dereference and field selection. |
| `n: Window`, where `Window = 256..258` | An eligible private ordinal expression | Use a checked ordinal value in a private routine. For a public wrapper, accept a scalar and validate it inside the provider. |

The named-argument prompt can collect ordinary word arguments. To test a typed byte, Record, string, array, or reference argument, write a Pascal or Assembly caller with a parameterless scalar `Value` routine and run that with F3. Chapter 10 uses this technique to observe a string result through a length and character code. [Console argument rules](editor.md#running-a-named-export) · [Status label exercise](../tutorial/10-report-label.md#inspect-text-on-the-40-column-shell)

To lend a whole Record, use a pointer of the matching Record type and pass `@item`, a valid row address, or another compatible pointer. To lend just one writable scalar from a Record, use a scalar `var` formal with an eligible field designator. To give the callee an independent copy, declare a matching Record value formal. These three spellings let a reader see the owner and intended scope from the call.

## Storage choices before a call

| What you own | Declaration and placement | How to expose it |
| --- | --- | --- |
| A near scalar | A unit variable such as `var Count: word;` | Declare it in `interface` to publish getter and setter gates, or keep it private and publish a routine. |
| An REU scalar | A unit variable such as `var Count: reu word;` | Typed scalar access works through the owner. Use a routine when callers should see an operation such as `Next` or `Read`. |
| A frame scalar or typed pointer | A `var` declaration between a routine header and its body | Return a scalar result, pass an eligible local by reference during the call, or pass a compatible pointer with its applicable owner. Each invocation has its own frame. |
| A fixed array of scalars | `array[lo..hi] of byte` or a named fixed shape. The count form `array[N]` is zero-based. | Use an open-array `var` formal for a borrow, or a supported fixed shape for a value argument or result. Public fixed scalar arrays also support qualified indexed access. |
| A bounded string | `string[N]` in supported unit or routine-local storage | Use a borrowing or bounded-value signature, or expose only the scalar operation the caller needs. |
| A packed Record or indexed Record row | A named Record and, for indexed storage, a fixed array of that type | Export the type name where another DLL needs its nominal identity. The owner can expose a pointer or copy with a typed routine. |
| A subrange or enum | A named type and private checked unit storage | Use a scalar public contract. A private routine can take or return an eligible checked ordinal value. |
| A separately allocated REU block | A `word` handle returned by `Heap.Alloc` | Pass the handle and byte offset to the Heap operations. A stored handle also needs a documented policy for who can free it. |

An alias of a scalar retains its underlying representation. A fixed array shape includes bounds as well as width. A bounded-string value signature includes the declared capacity as well as its kind. A named Record carries its declaring unit and type name, plus its field schema. A qualified name such as `Owner.Reading` resolves the published type in that unit. An identical local Record declaration introduces a different identity. [Publish and replace a DLL](pascal.md#publication-and-lifetimes)

## Choose a result and inspect it

| Function result | Sample operation on the caller side |
| --- | --- |
| Scalar or Boolean | Use the result as a normal expression. A parameterless first export can also give the shell a byte or word result with F3. |
| `^word` | Read `Owner.Home()^`, pass the pointer to an eligible `^word` formal, or use `Owner.Home()[1]` within its original array view. |
| `^Reading` | Guard or compare with `nil` where appropriate, then select a scalar field through the checked pointer. A matching forwarding call keeps the original owner. |
| `string[8]` | Assign to bounded string storage, use `Length`, index a valid character, or compare with another string in an eligible expression. |
| Named fixed array | Assign the returned value to storage of the matching shape, then use the declared indices in that destination. |
| Named Record | Assign the value to a matching named Record and read its fields. In supported return and argument positions, a routine can also forward a matching Record-valued call. |
| Private ordinal | Return or forward within the unit using the matching type, then use an ordinary scalar export for the public boundary. |

Record value calls use up to eight eligible byte or word leaves, including leaves reached through a named child Record. The routine's frame flattens those leaves into word slots. A Record with eight byte fields can already consume eight argument words. Ordinary owned Record storage has its own width limit, so a valid type for storage may need to cross the call boundary as a checked address or as individual values. [Aggregate limits](limits.md#count-aggregate-bytes-at-their-destination) · [Call frame rules](../architecture/calling.md#references-follow-the-object-that-owns-the-bytes)

A Pascal scalar or pointer result can leave the routine using `Exit(expression)` or the supported assignment to its result name. For a Record result, assigning fields through `Result.Field` requires the compiler to prove every returned leaf is assigned on each path. Returning a complete matching Record is often shorter. In Assembly use `.return` for a scalar or `.return Item` for a supported managed result, and use the `=>` destination form at a managed-result call site. [Pascal return forms](pascal.md#statements-and-flow) · [Assembly managed values](assembly.md#owned-state-references-and-typed-values)

## Trace the ownership after the call

Suppose a provider hands the caller a report reading. The original value belongs to the provider, and both kinds of call below have a clear consequence.

```text
Copy       Provider's reading ── value result ──► receiver-owned Record
Borrow     Provider's reading ◄── checked pointer ── receiver's handle
```

If you want a caller to experiment with the number and keep the authoritative reading available, use a value result. If the caller should act on the original record while a particular owner is available, use an eligible pointer. Keep pointers derived from borrowed arguments inside the supported call lifetime. A unit's publication, code restored by Run, and mutable data have separate lifetimes. A fresh DLL load replays its initializers. F6 drops execution pages and leaves the registered owners available.

Some supported type operations require a scalar library wrapper to reach from `Ctrl-F`. For example, build `GRID.PAS` and [CALLIDX.PAS](../../examples/callidx.pas), then use F3 for `$246A`. `CallIdx` exercises a pointer result and checks a writable indexed target before returning the numeric check. For a Record copied into another DLL and then into a by-value parameter, see [the report inspection lab](../tutorial/13-report-record.md).

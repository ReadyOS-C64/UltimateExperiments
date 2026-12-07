# 4. Work with arrays, strings, records and pointers

[Previous chapter](03-pascal.md) · [Workshop map](README.md) · [Next chapter](05-contracts.md)

In this chapter, work out where a value lives before deciding how to pass it. A unit can own storage, a routine can have fresh frame data, a borrowed parameter can refer to a caller's storage, and a result can return a checked reference to owned storage. Keep these lifetimes in view while following each exercise.

## Choose a fixed array and track its origin

An owned fixed array has an inclusive interval. In an implementation section, for example, the following two forms both allocate three words.

```pascal
var
  window: array[300..302] of word;
  zeros: array[3] of word = (10, 20);
```

The count form starts at zero. The second declaration initializes cells 0 and 1 and leaves cell 2 at zero. In an indexed expression, `window[300]` names the first element and `window[302]` names the last. Subscripts are checked and may use supported arithmetic and calls. Use a label or constant when the lower bound is part of your algorithm.

Build [SEEDED.PAS](../../examples/seeded.pas), run for `$0015`, release code with F6, and run again for `$0016`. The initialized array data survives release and restore. A new build or a fresh object load will apply the declared initial values again. Read [PAGEINIT.PAS](../../examples/pageinit.pas) to see an initialized word crossing one CPU-memory page boundary. Its first two results are `$CAFF` and `$CB00`, including a code release between them.

For a routine that borrows a sequence, prefer an open array when the two parties need only its element type and extent. Build [ARRMATH.PAS](../../examples/arrmath.pas), then [ARRCALL.PAS](../../examples/arrcall.pas). Compare the definitions.

- The actual in `ArrCall` has declared bounds `10..12`.
- `ArrMath.Bump` accepts `var items: array of word`. Its `items[0]` refers to the element named `data[10]` by the caller.
- Running `ArrCall` adds 2 to that cell, first returning `$000C` and then `$000E`.

```text
Owner names:       data[10]   data[11]   data[12]
Borrower names:    items[0]   items[1]   items[2]
Storage:             10         20          0
                      ▲
                Bump writes here
```

The borrowed form is a view into the existing cells. In the signed value-call form, a named fixed array can instead be passed as a copy, or returned as a fixed array result. The exact inclusive origin travels in that public type. Chapter 5 walks through the two-module value example, including a same-width ABI change that the linker rejects.

Unit-owned arrays, strings and packed records share the unit's 512-byte aggregate arena. The initialization image also needs room within the compiled payload. A local array follows the routine's own packed frame budget. Build [BIGFRAME.PAS](../../examples/bigframe.pas) and run twice for `$1234` each time to observe fresh local storage. When planning a larger unit, sketch the byte layout and result sizes before writing declarations. A large source buffer and a large object are different resources.

## Read, write and compare bounded text

Build and run [TEXTDEMO.PAS](../../examples/textdemo.pas). It starts with the following storage.

```pascal
var title: string[12] = 'Don''t';
```

This is a 12-character-capacity string holding five characters initially. The doubled apostrophe is one of the characters. Runtime Pascal retains a length byte and the capacity's worth of data. `Length(title)` returns a word. `title[1]` names the first byte. A character write needs an index within the current length, and index zero is invalid. Use a whole-string assignment such as `title := 'NEW'` to replace the contents and length. `''` denotes an empty string in a string context.

The first run observes `D` and returns `$0105`, then replaces that character with `W`. The second run returns `$0005`. Only the high byte changes, because length is measured separately from the first-character predicate.

Use [COPYDEMO.PAS](../../examples/copydemo.pas) to see independent copies. On first run the result is `$0103`, and on second run it is `$0002`. `saved := note` copies the value. The later assignment to `note` changes the next run's input and leaves that run's copy intact. [JOINDEMO.PAS](../../examples/joindemo.pas) uses concatenation and grouped operands. It returns `$0103` then `$0004`. String comparison uses text bytes in order, with a shorter matching prefix preceding a longer one. Equal text can live in different-sized buffers.

An empty or multicharacter named quotation can be an immutable text constant. Build [TXTCONST.PAS](../../examples/txtconst.pas) for `$0306`, then build [TXTCALL.PAS](../../examples/txtcall.pas) for the same value through a DLL call. The source shows plain text, an escaped apostrophe, a blank string, a character constant and a parameter shadowing the constant name. Keep case-dependent text in quoted storage. Find and identifier lookup fold case for their own purposes.

## Borrow text for a mutation lab

Build [WRAPSTR.PAS](../../examples/wrapstr.pas), then [TRYWRAP.PAS](../../examples/trywrap.pas). The actual is a bounded string of capacity 20. The provider accepts `var text: string` and operates against the caller's current capacity and contents. Run the caller three times and record the footer.

| Run | Starting text | Result |
| --- | --- | --- |
| First | `AB` | `$0106`. The six characters are `[AB]AB`. |
| Second | `[AB]AB` | `$010E`. The new length is fourteen. |
| Third | Fourteen characters | `ERROR $16`. The required concatenation exceeds capacity, and the previous contents remain. |

When learning bounds, make a small string overflow before integrating it into a larger program. Oversized assignment literals can fail at Build. Dynamic lengths are checked at Run. Byte-valued operands contribute one character to string expressions and are evaluated in source order. Inspect `TryWrap` to see the caller verify the last character through `item[Length(item)]`.

For a second cross-module example, build [STRCOUNT.PAS](../../examples/strcount.pas) before [COUNTUSE.PAS](../../examples/countuse.pas). The caller begins with `ABC`. The provider measures two copies of the text and one exclamation mark for `$0007`. Replace the provider using [STRCNT2.PAS](../../examples/strcnt2.pas), select the original caller, and expect `$0008`. Its borrowed-text contract remained stable. See [chapter 5](05-contracts.md) for the alternative bounded value signature, where capacity belongs to the public ABI.

## Give a record a named identity

Build [RECASGN.PAS](../../examples/recasgn.pas) for `$022A`. It declares a named `Entry` with `tag: byte` and `count: word`, then defines `Alias = Entry`. Two routine-local records use positional initializers. The assignment `target := origin` copies the record. The later write to `origin.count` leaves the copy's count at `$0229`, and the return adds one.

A named record carries the identity of its declaration. An alias is another spelling for that identity. Two independently declared shapes can have the same byte layout and still describe distinct types for record copying and typed interfaces. For a public definition, name its owner and type in the consumer, as in `type Cell = Provider.Cell;`, where the qualified type is published. A caller using that type can pass a matching value without guessing field offsets.

Records can be initialized as positional lists in field order. Omitted parts start at zero. Build [ROWSEED.PAS](../../examples/rowseed.pas), for example. Its `Table` is an array with origin 5, and its initializer supplies one list per row. The empty list in the middle leaves row 6 clear. The left and right declarations get independent copies. The first two runs are `$2669` and `$266A`. Release code between them to see that both arrays still have the expected values.

Work through [RECORDAR.PAS](../../examples/recordar.pas) for index-dependent field projection. Its early padding makes placement of the fields interesting on a C64. It evaluates an index expression, updates the named field, and reads the adjacent row. Expect `$1235` and then `$1236`. The signed aggregate forms also cover supported nested records and bounded fields. For a worked cross-DLL example that mixes a Record and a bounded string, see [chapter 5](05-contracts.md#mix-a-nominal-record-with-a-bounded-string).

## Use a checked pointer with a visible lifetime

Build [PTRARRAY.PAS](../../examples/ptrarray.pas). The first call takes `@cells[first]` while the first index is 4, writes through `p^`, and returns `$1235`. Release with F6 and run for `$1236`. The saved pointer refers to the selected element. A later change to `first` can affect a future address expression, while the existing pointer still refers to the earlier target.

A pointer's target type controls the width of a dereference. Pointers can be compared with `nil` or with another matching typed pointer. Use a short-circuit guard when a pointer value may be nil. A nil dereference reports `$17`. Taking the address of an out-of-range element reports `$16` before you can use the result as a valid reference.

There are three useful patterns.

| Pattern | Source shape | When to choose it |
| --- | --- | --- |
| Unit-owned pointer | `p := @cells[i]; p^ := p^ + 1` | The same unit retains a checked reference to supported owned storage. |
| Borrowed pointer argument | `Sink.Put(1, 2, @target)` | A routine needs to work on a caller's pointee during the call. |
| Pointer result | `Provider.Home()^` or passing `Provider.Home()` as an actual | An export yields a checked reference to its owned storage for immediate use. |

A Runtime Pascal reference is a typed handle with a lifetime and owner. Treat a borrowed call reference as valid within that call chain. Later chapters show how to use Assembly helpers on the same references. The public interface includes the pointee kind or nominal Record identity as appropriate. Consult the reference for the supported positions and selectors before combining several reference forms.

Build [RECPTR.PAS](../../examples/recptr.pas) to trace a private record pointer through a field access. Build [RECFRAME.PAS](../../examples/recframe.pas) for a second lesson. The latter creates fresh pointer locals and retains a separate unit-owned pointer, all pointing at the same owned record. `second^.count` reads the 42 stored through `first^`. Expect `$002A` each run. The frame locals initialize for every call, while the record belongs to the session's published unit.

## Exercises and checks

1. **Open-array indexing.** Predict what happens if you pass the same three words with bounds `300..302` to the `Bump` signature. The callee still accesses index 0 and reaches the caller's index 300. Width stays part of the contract.
2. **Text bounds.** Change a copied `TEXTDEMO.PAS` to assign through index 0, then use index 1. Check `$16` for the invalid access and a valid result for index 1. Use a fresh publication between attempts to reset the text to its declared value.
3. **Record ownership.** In `RecAsgn`, create a second named declaration with the same fields and use it for `target`. You have changed the type of the copy destination. Use an alias of the original `Entry` to recover the compatible assignment.
4. **Pointer validity.** In `PTRARRAY.PAS`, change `first: word = 4` to `first: word = 7`. Build and press F3 for `$16`. `@cells[first]` tries to take an address outside `4..6`. Restore the initializer and rebuild to recover `$1235`. In [chapter 17](17-grid-tune.md#write-a-sample-and-test-the-end-of-the-grid), you will use `$17` to recognize an out-of-range offset through a pointer that already has a target.

[Next chapter](05-contracts.md)

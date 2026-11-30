# 7. Write a native Assembly DLL

[Previous chapter](06-state.md) · [Workshop map](README.md) · [Next chapter](08-assembly-tools.md)

Your C64 assembles a whole unit with the same public interface grammar as a Pascal DLL. It publishes machine code in the same library. Begin with eight lines of straightforward NMOS 6502 code, then call Pascal using the checked ABI helpers.

## Replace an Assembly provider with Pascal

Build [NATIVE.PAS](../../examples/native.pas). It declares an Assembly unit and uses a Pascal-style export declaration. The implementation of that export is 6502 code terminated by `.endroutine`.

```asm
assembly unit Native;
interface
function Value: byte;
implementation

function Value: byte;
    lda #$29
    clc
    adc #1
.endroutine

end.
```

F3 returns `$2A`. The low byte in A is the result. `.endroutine` emits a return for fallthrough. Choose F2 and build [ASMUSE.PAS](../../examples/asmuse.pas), which calls `Native.Value()` from Pascal and adds one. Expect `$2B`.

Change `#$29` in `NATIVE.PAS` to `#$2A` and publish the changed provider. F8 back to the existing `AsmUse` and expect `$2C`. Now build [NATPAS.PAS](../../examples/natpas.pas). Its declaration is `unit Native;`; it supplies the same public byte function through Pascal and returns `$2D`. The already-compiled `AsmUse` returns `$2E`. Rebuild the original unmodified `NATIVE.PAS` to bring the caller back to `$2B`.

The runtime binds compiled calls to a common export identity and signature. The source front end can change while the public names, order and types stay compatible. Use Pascal interface declarations in Assembly with the same care you would in a Pascal provider.

## Read the register and stack contract

Both languages use the native 6510 stack and normal `JSR`/`RTS`. Word arguments are pushed left to right, low byte then high byte. At entry to a routine taking two words, before it adds a frame or pushes any temporaries, the layout is as follows.

```text
SP + 6    first argument low
SP + 5    first argument high
SP + 4    second argument low
SP + 3    second argument high
SP + 2    return address high
SP + 1    return address low
SP        next free stack position
```

These offsets wrap within the hardware stack page. A word result returns with low byte in A and high byte in X. A byte or Boolean result uses A alone. Boolean values at the ABI boundary are 0 or 1. Y and arithmetic flags are volatile, X is volatile for a byte result, and decimal mode must be clear at ABI boundaries. The caller removes its arguments and preserves the result registers during cleanup. A procedure has no value result.

Use `.loadarg` in a new routine to avoid hard-coded stack offsets. It knows the declared argument position, what's already prepared for an outgoing call, and the temporary depth above the frame. Assemble `pha` and `pla` in balanced pairs and keep the same depth at each control-flow join. If you use `TXS` or an opaque stack change, later stack helpers require a matching `.depth N` assertion. That assertion describes your stack layout to the assembler. It does not move the stack pointer for you.

## Call Pascal with a named word and an immediate

Start with a clean session and build [ABIMATH.PAS](../../examples/abimath.pas), [ASMCALL.PAS](../../examples/asmcall.pas), and [ABICALL.PAS](../../examples/abicall.pas). This version of `Math` exports a word addition and an `Idle` procedure. Keep it with this exercise when putting files onto a disk. Another sample defines a different DLL with the same `Math` unit name.

```text
Pascal Caller.Value ──► Assembly Bridge.Value ──► Bridge.Forward
                                                           │
                                                           ▼
                                                     Pascal Math.Add
```

Inside `Bridge.Value`, `.local Saved: word = $fedc` reserves a stack local and initializes it on entry. The next two lines call a private routine declared later and return its word.

```asm
    .call Forward, Saved, #$0110
    .return
```

`Forward` takes words `a` and `b`, then calls the alias `Sum` of `Math.Add` with those two named arguments. Run `Bridge` directly for `$FFEC`, then run `Caller` for `$FFED` after its own addition. The assembler emits the stack setup, call and cleanup. It checks argument kinds against the resolved signatures during the build.

Use `.return` to release a frame and return according to the declared result type. With helpers enabled, a routine that falls through to `.endroutine` gets an equivalent return. Raw `RTS` inside a framed routine is rejected. Local declarations go before the first label or instruction. The frame guard reports `$18` if there isn't enough 6510 stack for the call.

## Prepare register arguments without losing them

`Bridge.Echo` illustrates how to call with a value already calculated in a register. Use Ctrl-F in the shell on `Bridge`, choose `Echo`, and supply `0004` and `0007`. The first prepared call invokes `Add(4, 7)`. The subsequent calls discard that result, invoke the procedure, then reconstruct the final arguments for `Forward(4, 1)`. Expect `$0005`.

| Operation | What goes on the call's argument stack |
| --- | --- |
| `.prepare` | The word in A/X. |
| `.prepbyte` | The byte in A with a zero high byte. |
| `.prepbool` | A canonical Boolean from A. |
| `.prepref Name` | The named typed reference and its required descriptor words. |
| `.callprep Target` | Consumes the prepared arguments and checks the result of matching them to the callee's signature. |

Complete a prepared sequence before reaching a branch, label, raw JSR, or return. Save or prepare a register value before running another helper that can clobber it. Build [ASMFRAME.PAS](../../examples/asmframe.pas) and use Ctrl-F to run `Mix` with `1111`, `2345`, `6789`. Expect `$2345` even though `Mix` pushes temporary stack bytes before loading its second named argument. `Last` returns the third argument, `$6789`. `Flag` writes `$80` to a Boolean local and returns canonical true.

## Access owned or borrowed state

Build [ASMSTATE.PAS](../../examples/asmstate.pas). Run for `$0101` and then select `RemoteV` with Ctrl-F for `$FE06`. The code increments both public near `Count` and private REU `Remote`; `.loadvar` and `.storevar` implement the storage choice using the same typed interface as Pascal. Build [ASMXVAR.PAS](../../examples/asmxvar.pas) after those first runs. It loads the near count through the public variable access, increments it by two, and stores via an explicit `external` alias. It returns `$0103`. Code release preserves both units and the owned count.

For direct 6502 access to an assembly-owned near scalar, read [ASMNEAR.PAS](../../examples/asmnear.pas). It uses `@Flag` and `@Count` as named near addresses. `DEC @Count+1` alters the high byte. Its first two runs return `$1134` and `$1034`. Use the typed helpers when the storage can live in REU or come from a public variable in another unit. The raw near operand is a storage address for 6502 instructions. The Pascal-style checked pointer value used in a typed call has separate capture and dereference operations.

For checked sharing, build [ASMPTR.PAS](../../examples/asmptr.pas), [ASMAGG.PAS](../../examples/asmagg.pas), and [REFOPS.PAS](../../examples/refops.pas). In `RefOps`, F3 returns `$1200` after mutating pointer targets and touching an array word across two pages. Choose `Letter` with Ctrl-F to return `$5A` after writing and reading a borrowed string character. `.loadref` and `.storeref` understand the typed reference. An open array indexes from zero and a string indexes from one, exactly as in the corresponding Pascal borrowed form.

Read [STACKPTR.PAS](../../examples/stackptr.pas) when constructing a checked pointer in Assembly. After building [PTRSINK.PAS](../../examples/ptrsink.pas), build `StackPtr` and run `Value` for `$1300`. It assigns a checked array element to a local pointer and passes the pointer to a Pascal export. It then records an owned pointer in `Handle`. `Fault` tries to set that handle from an out-of-range index and reports `$16`; `Read` still returns `$3456` from the last successful assignment. A suspended DLL can preserve an owned pointer into its own live storage. Passing a frame-borrowed reference around is limited to the lifetime of that frame.

## Exercises and checks

| Change | Expected check |
| --- | --- |
| Change `Native` to use `lda #$23` and `asl a`. | The provider returns `$46` and an existing `AsmUse` returns `$47`. |
| Change `Bridge.Value`'s local initializer to `$00F0` and keep the next argument `#$0110`. | The existing Pascal `Caller` returns `$0201` after the compatible replacement. |
| In `Frames.Mix`, load argument `c` instead of `b` while keeping the frame and pushes. | With `1111`, `2345`, `6789`, the selected export now returns `$6789`. |
| Use `.loadarg` for both words in Echo before any `.prepare`. | Both loads use A/X, so the later value overwrites the first. Keep the supplied example's load-then-prepare ordering. |
| F6 after the successful Run of `StackPtr.Value`, then run its `Read` export. | Restored code can still use the previously captured owned pointer for `$3456`. |

[Next chapter](08-assembly-tools.md)

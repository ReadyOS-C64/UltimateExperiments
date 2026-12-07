# 8. Relocate, relax and expand Assembly

[Previous chapter](07-assembly.md) · [Workshop map](README.md) · [Next chapter](09-capstone.md)

A Runtime Pascal DLL can occupy a different CPU address after F6, after loading from disk, or when another DLL already owns its previous pages. This chapter shows how to write code and tables whose addresses move with them, reach a distant label, reuse source macros, and keep the emitted object small.

## Pick the lab for your launcher

| Source | Downloadable demo D81 | Boot-time REU cache build |
| --- | --- | --- |
| `ASMADDR.PAS` | Use ReadyOS. In the standalone release this source can return to BASIC during Build. | Verified in standalone and ReadyOS. |
| `ASMDSP.PAS` | Use `DATATAB.PAS` for the reachability exercise. In PAL VICE the original standalone Build gave `$04`, and ReadyOS gave `$02`. | Verified in standalone and ReadyOS. |
| `ASMBRANCH.PAS`, `ASMCTL.PAS`, `ASMLIB.PAS`, `DATATAB.PAS` | The starting examples ran in standalone and ReadyOS in PAL VICE. | Follow the macro staging notes below when editing an external library. |

If you are already in standalone on the downloadable disk, begin with [widening branches](#choose-a-strict-branch-or-a-relaxable-branch) and use the named `DATATAB.PAS` dispatch table later in the chapter. See [how to identify the two disk formats](01-editor.md#choose-the-instructions-for-your-disk).

## Store target addresses symbolically

In ReadyOS on the downloadable demo, or in either launcher with the cache build, build [ASMADDR.PAS](../../examples/asmaddr.pas). It declares unit `Image`. Run it for `$2A`, press F6, and run it again for `$2A`. F6 forces restore. The allocator can reuse the same page if nothing else takes it. You can perform a cold load from disk in a different load order to exercise a different layout.

The example uses the same target in three forms.

```asm
Vector: .word Data+1
Span:   .byte Data-Vector
        ; Further down, in executable code
        lda #<Data+1
        cmp Vector
        bne Bad
        lda #>Data+1
        cmp Vector+1
        bne Bad
```

`.word Data+1` keeps an address to patch when the DLL is placed. The two projections load the low and high bytes of the full `Data+1` expression. In particular, calculate the addition before selecting the high byte. `Data-Vector` is a distance within the same routine. Both labels move by the same amount, so that distance is already known. The test returns zero if the loaded bytes disagree with the stored word. Finally, `lda Data-1,x` with X equal to 2 reads the second data byte, 42.

```text
canonical address      page-aligned base   linked address
Data + 1         +     selected CPU base   = address of the second byte

Data - Vector    =     the same distance before and after placement
```

Local labels are scoped to a routine. An absolute instruction operand or a stored word can keep a relocation for a label. An immediate needs an explicit low or high projection if it depends on a movable label. Use symbolic addresses inside the DLL even if a debugger shows the same placement across several runs. A numeric operand is appropriate for a deliberate fixed machine address or a numeric constant.

The [instruction set reference](../reference/instruction-set.md) lets you start from an operand such as `Data-1,x` and find its mode, opcode, and width. It also shows when a small address uses an absolute opcode because the chosen instruction has no matching zero-page form.

## Choose a strict branch or a relaxable branch

Build [ASMBRANCH.PAS](../../examples/asmbranch.pas). The code loads zero and takes `.beq Target` over 128 data bytes. A plain `beq Target` has a signed-byte displacement measured from the byte after the instruction. Its forward range is 0 through 127 and its backward range is −128 through −1. The dotted form can widen. This example produces the effective sequence below and returns `$2A`.

```asm
    bne Skip
    jmp Target
Skip:
    ; original intervening bytes
```

The dotted form stays two bytes if it fits. A long form takes five bytes and uses a relocation for the absolute JMP. The inverse branch tests the same flags and jumps just over the JMP when the requested condition is false. Multiple branches can affect one another as the body grows. The assembler recalculates layout and checks strict branches against the final offsets. Treat the final body size and relocation count as the object budget.

Try replacing `.beq` with `beq`. Build should reject the distance, locate the branch, and leave the original DLL callable for `$2A`. Remove one data byte and the forward displacement becomes 127, so the corresponding strict branch can build. For the long branch, keep the dotted spelling so an extra byte in a table doesn't break it. Use a strict branch when an exact two-byte instruction matters and check its reach after edits.

## Expand a small macro with local labels

Build [ABIMATH.PAS](../../examples/abimath.pas), then [ASMMAC.PAS](../../examples/asmmac.pas). This time the assembly code invokes a macro carrying two operands. Read the definitions of `AddPair` and `Add` next to the call.

```asm
    .mcall AddPair, #20, #21

    .macro AddPair 2
        .mcall Add, \1
        .mcall Add, \2
    .endmacro

    .macro Add 1
        .call Math.Add, Total, \1
        .bne @@Save
        nop
        @@Save: .store Total
    .endmacro
```

The number after the macro name is its parameter count. `\1` and `\2` substitute the written operands, including the immediate prefix. Each expansion of `Add` gets its own label for `@@Save`, so the two branches and their labels stay paired. `Total` starts at 1. The final result is 1 + 20 + 21 = 42, or `$002A`.

A macro expands source during Build. It consumes space in each expanded machine-code site. Use an ordinary routine call for large shared behavior or when an argument is a live value to compute at runtime. Use a macro where substitution, repeated instruction patterns, or local labels make the source easier to read.

Replace the inner `nop` with an unknown mnemonic to try a diagnostic from expanded source. The shell can identify the definition's source offset and Ctrl-G locates the outer invocation. Repair the definition, rebuild, and run again. The old `AsmMac` DLL remains callable during the failed attempt.

## Select or repeat emitted code

Build [ASMCTL.PAS](../../examples/asmctl.pas) for `$2A`. It starts with A equal to 7. Its enabled arm repeats an addition of 7 five times. The disabled arm and a zero-count repeat both omit their invalid calls.

- `.if Value`, `.else`, and `.endif` select on a resolved nonzero or zero build-time value.
- `.repeat Count` and `.endrep` repeat a block during expansion. The documented count range is 0–255, subject to expansion and object limits.
- `.assert Value` requires a nonzero value during the build. Use it for an assumption the compiler can check before emitting code.

Control operands can refer to Pascal constants or substituted macro parameters. Branch labels whose final offsets depend on emitted code are resolved later. Keep repeats short and measure emitted bytes alongside the source length.

## Share a SEQ macro library

Put [SAMPLE.MAC](../../examples/sample.mac) and [ASMLIB.PAS](../../examples/asmlib.pas) on the same drive. Build `ASMLIB.PAS` and run `MacLib` for `$2A`. The relevant lines are `.mlib sample.mac` and `.mcall AddMany, #9, 4`. The library asserts a nonzero count, repeats the nested macro, and contributes 9 each time to the starting value 6.

This first edit works on either disk. In `ASMLIB.PAS` change the macro invocation's last argument from 4 to 3. Press F1 and F3 for 6 + 3 × 9 = 33, or `$21`.

On the downloadable demo, you can also get that result by editing the library itself. Restore the invocation to its original count of 4. Load `SAMPLE.MAC` with F2, replace `.repeat \2` with `.repeat 3`, leave Edit, and press Ctrl-K to update the file on a writable disk. Reload `ASMLIB.PAS` and build. F1 fetches the edited library and F3 gives `$21`. On a boot-time cache disk, library definitions come from the admitted archive. To rebuild with edited macro definitions on that disk, package the updated input and start a fresh session. [Stage macro libraries](../reference/assembly.md#macros-and-macro-libraries)

Saving the published DLL writes expanded code, its metadata, and ordinary runtime dependencies. `SAMPLE.MAC` is a Build dependency. Try a cold session with `MACLIB.RPD` on a test copy of the disk from which you have removed the two source files. Ctrl-L can load the DLL and F3 returns `$21`. Keep the source and library together on the development disk if you want to rebuild.

## Keep only reachable bodies and data

On a boot-time cache disk, build [ASMDSP.PAS](../../examples/asmdsp.pas), whose unit is `Dispatch`. `Value` jumps through its local table to a private `Route` function. That routine jumps through a second table to `Result`. Both tables and both private routines remain reachable. A different private routine that calls an unavailable provider is discarded. Build and run for `$2A`. F6 and another Run give the same value.

```asm
    jmp (First)
First: .word &Route
```

The ampersand identifies a routine or named data block in a symbolic expression. That creates a reachability edge in addition to a relocatable address. An indirect jump only knows where to go at runtime. Its data entry tells the compiler which linked routine must remain.

On either disk, build [DATATAB.PAS](../../examples/datatab.pas). The byte `$6C` is the opcode for an indirect JMP. The next two bytes come from `.word &Vectors`, a relocation to the named table. The `data Vectors` block retains `Answer` and the returned value is `$2A`. Another named table `Unused` points to a private routine with an unresolved external dependency. The unused table and its dependency are omitted. Change its table entry to `.byte 256` and Build rejects the invalid byte even though the table is unreachable. The assembler validates declarations and encoding before deciding which bodies and imports to retain. A unit's exports are the roots of that decision.

Build [TRIMINIT.PAS](../../examples/triminit.pas), then [TRIMUSE.PAS](../../examples/trimuse.pas). The Pascal caller returns `$BF00` from the Assembly provider's array word `$1234`, public variable `$ABCD`, and REU word `$00FF`. Unused private declarations and the omitted routine's data initializers leave room in the object. Keep your actual API observable through one or more public routines so the compiler can identify the values and code the application needs.

## Exercises and checks

| Exercise | Expected check |
| --- | --- |
| In `Image`, change the second byte in `Data` from 42 to 43. | Both address checks still pass and the library returns `$2B`. |
| Count the forward range in `Branch` with 127 and 128 intervening bytes. | The strict branch can jump 127 bytes. The 128-byte case needs the dotted branch or a change to layout. |
| In `AsmMac`, call `AddPair` with `#10, #30`. | Both private labels still resolve, and the sum becomes `$0029`. |
| Try `.assert 0` in the taken arm of a macro, then move it to a disabled arm. | The taken arm errors at Build. The disabled arm contributes no assertion. |
| In `DataTab`, replace `.word &Answer` by an immediate numeric code address. | The table no longer expresses a dependency on `Answer`. Undo the change before running and use a symbolic entry for the movable target. |

[Next chapter](09-capstone.md)

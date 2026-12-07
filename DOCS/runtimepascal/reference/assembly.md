# Native Assembly units

Runtime Pascal can assemble a whole 6502 module on the C64. Its interface uses the same typed declarations as a Pascal unit. The assembler emits an ordinary Runtime Pascal DLL. Pascal and Assembly can call each other, share a registered dependency graph, and coexist on a DLL disk. The shell uses the same Load, Build, Run, Release and Save DLL commands for either language.

```pascal
assembly unit Native;
interface
function Value: byte;
implementation
function Value: byte;
    lda #$2a
    rts
.endroutine
end.
```

Save as a SEQ source file, load it with F2, build with F1 and run with F3. The displayed byte result is `$2A`. A linked Pascal caller can use its typed export. [Native unit](../examples/native.pas) · [Pascal caller](../examples/asmuse.pas) · [Compatible Pascal replacement](../examples/natpas.pas)

The `assembly unit` header selects the language for the entire source. Use Pascal declarations for interfaces, constants, types, owned state, imports and each routine heading. Use assembly statements between the implementation heading and `.endroutine`. A module ends in `end.`. A raw body has an implicit terminal RTS. Put explicit returns on the executed paths that require clear control flow.

## Instructions and operands

The encoder covers the 151 documented opcode forms of the NMOS 6502. Mnemonics, identifiers and register names fold case. Put one statement on a line, or put an instruction after a label. A semicolon starts a comment outside a character literal. `Loop:` is a routine-local label. The unit can have up to 32 labels, each up to eight characters.

| Form | Example | Meaning |
| --- | --- | --- |
| Implied | `clc` | The instruction has a fixed operand or no operand |
| Accumulator | `asl a` | Operate on A |
| Immediate | `lda #$2a` | Constant byte |
| Zero page and absolute | `lda $20`, `lda $0400` | The encoder uses zero page for a small literal where the instruction supports it |
| Indexed | `lda $0400,x`, `ldx $0400,y` | Address plus the named register, using a supported mode |
| Indexed indirect | `lda ($20,x)` | Index the zero-page pointer location by X |
| Indirect indexed | `lda ($20),y` | Read the zero-page pointer, then add Y |
| Absolute indirect | `jmp (Table)` | Jump through a two-byte address at the specified location |
| Relative | `bne Loop`, `bne -2`, `bcc +0` | Branch to a label or use an explicitly signed offset from the next instruction |
| Image projection | `lda #<Table+1`, `ldx #>Table+1` | Select the low or high byte of the relocated expression |
| Near unit scalar | `bit @Flag`, `dec @Count+1` | Use the absolute address of a unit-owned near scalar or the high byte of a word |

Decimal, dollar-prefixed hexadecimal, percent-prefixed binary, Pascal scalar constants, and single-quoted characters are accepted in operands. A quote denotes a stored source byte. An expression can combine two terms with one plus or minus. A movable address can be combined with a constant offset. A difference between two local labels is permitted within their routine. A label-dependent unprojected address uses a word-width operand. Use the explicit high or low projection for an immediate byte. A movable label is ineligible as a zero-page indirect pointer location.

| Instruction family | Mnemonics |
| --- | --- |
| Load and store | `LDA LDX LDY STA STX STY` |
| Transfers | `TAX TAY TSX TXA TXS TYA` |
| Stack | `PHA PHP PLA PLP` |
| Arithmetic and compare | `ADC SBC CMP CPX CPY` |
| Logic | `AND ORA EOR BIT` |
| Increment and decrement | `INC DEC INX INY DEX DEY` |
| Shift and rotate | `ASL LSR ROL ROR` |
| Branch | `BCC BCS BEQ BMI BNE BPL BVC BVS` |
| Jump, call and return | `JMP JSR RTS RTI` |
| Status | `CLC CLD CLI CLV SEC SED SEI` |
| System and idle | `BRK NOP` |

Each mnemonic accepts the modes documented for that instruction. For example, `LDX` can read an absolute address indexed by Y, `STX` has a zero-page Y mode, and `BIT` accepts zero page or absolute. Raw code uses the active C64 memory map and the documented NMOS behavior. Keep its machine-state and stack responsibilities in view when writing raw instructions within a typed routine. [Complete opcode and mode table](instruction-set.md) · [Instruction and local-symbol example](../examples/asmaddr.pas)

### Strict and widening branches

Undotted `bne Loop` is a strict two-byte instruction. It succeeds for a displacement from −128 to +127. The displacement starts at the byte after the instruction. Use its dotted form to permit an automatic long branch.

```asm
    cmp #$2a
    .bne Other
```

`.bcc`, `.bcs`, `.beq`, `.bmi`, `.bne`, `.bpl`, `.bvc`, and `.bvs` accept a local label. A nearby target generates the usual instruction. A distant target generates the inverse condition over an absolute JMP, preserving the flags. One widening can move a later branch out of range, so the assembler repeats layout before emitting the final branches. A unit can request up to 40 dotted branches, subject also to DLL payload and relocation limits. [Branch example](../examples/asmbranch.pas)

### Data, relocation and reachability

`.byte expr, expr` emits bytes. `.word expr, expr` emits little-endian words. A word containing a label or `&Name` retains an image relocation. `.byte <Label, >Label` emits the two projections. The high projection is calculated after applying any displacement, including a page carry.

```asm
    jmp (Table)
Table:
    .word &Handler
```

`Table` is local to the routine. `&Handler` can refer to a private routine, exported routine, or a private named data block. A `data Name;` block is declared in the implementation and ends at `.enddata`. It contains `.byte` and `.word` entries. Its name shares the private routine namespace.

The assembler starts from exports and explicit `.keep Name` roots and follows normal calls and addresses in live code and tables. A live table can keep its handlers and their dependencies. Use `.keep Name` for an indirect target that is otherwise obscured by raw machine code. Use the typed call directives to call a module routine by name. The linker resolves the relocations again if the image moves to a different execution page. [Inline dispatch](../examples/asmdsp.pas) · [Named dispatch data](../examples/datatab.pas)

## ABI, frames and scalar calls

A carries a byte result. A carries the low byte and X the high byte for a word. Y and status flags are volatile. An ABI boundary expects the decimal flag clear and the page-one hardware stack balanced. A framed routine should use the typed return helper to release its frame.

| Syntax | Effect |
| --- | --- |
| `.local Name: Type [= constant]` | Declare a frame cell before the first instruction or label. A byte, char, word, integer or Boolean local reserves one word and defaults to zero |
| `.loadarg Name` | Read the named formal with the correct stack offset. A word or an explicitly supported handle arrives in A/X |
| `.load Name`, `.store Name` | Read a local into A/X, or write A for a byte or Boolean and A/X for a word. A Boolean write maps nonzero to 1 |
| `.call Target, #constant, Name` | Call with source operands in declared order. `Target` resolves as a local routine, external alias, qualified export or export found through `uses` |
| `.prepare`, `.prepbyte`, `.prepbool` | Queue the current A/X word, A byte with zero high byte, or normalized Boolean |
| `.callprep Target` | Call with the current prepared argument list |
| `.return` | Release the frame and return the declared scalar result, normalizing a Boolean. Helper-aware scalar fallthrough emits the same sequence |
| `.depth N` | Assert the current temporary stack depth above the frame, from 0 through 64 bytes |

The assembler tracks pushes, pulls, known local branches and the argument queue. Complete a prepared call before a label, branch, raw JSR or return. Use `.depth` after an opaque transfer or stack operation, such as TXS, before further stack-relative helpers. Raw RTS inside a framed body raises a diagnostic. The runtime guards frame allocation and can report `ERROR $18`. `.store` uses working registers to index the frame. Test a returned word in A and X before storing it, or reload the local to test it later. [Frame and Boolean return example](../examples/asmframe.pas) · [Calling a Pascal export](../examples/abicall.pas) · [Packing the report in Assembly](../tutorial/18-report-buffer.md#pack-the-two-words-and-pass-the-handle)

## Owned state, references and typed values

Use `.loadvar Name` and `.storevar Name` for typed state, including eligible REU state and published scalars. A qualified scalar such as `Other.Count` or an explicit `external Other.Count` alias uses the getter and setter entries in the target interface. Use raw `@Name` in an instruction operand for a unit-owned near byte or word only. `@Count+1` addresses the high byte of a word, while absolute indexing leaves the range check to the raw code. [Raw near state](../examples/asmnear.pas) · [Typed state](../examples/asmstate.pas) · [Imported state](../examples/asmxvar.pas)

| Syntax | Effect |
| --- | --- |
| `.loadref P`, `.storeref P` | Checked read or write through a typed byte or word handle |
| `.loadref Items, Index`, `.storeref Items, Index` | Access a borrowed or eligible owned aggregate. Assembly helper array indices start at zero and string indices start at one |
| `.prepref Name` | Queue a typed reference, preserving the owner and bounds it carries. A legacy signature places its optional borrow last |
| `.local P: ^word = nil` | Create a typed pointer local |
| `.setptr P, @Count`, `.setptr P, nil` | Capture a compatible owner-backed target or clear the pointer |
| `.setptr P, @Rows[Index].Field` | Capture a selected field after the checked row index. An invalid capture preserves P |
| `.call Bump, P^` | Borrow a scalar through a checked dereference for a matching `var` formal |
| `.loadref P^.Child.Field` | Read a scalar field through a compatible typed Record pointer in the signed build |

Use `#constant`, a scalar local, or a scalar parameter for a helper index. A checked selector such as `Items[Index]` can serve as a matching scalar `var` actual. A frame cell or a by-value word formal can be borrowed for a call. A nominal pointer borrows a matching Record target. Use `.loadarg` or `.prepref` for its handle and the checked field helpers for a projection. Include `nil` in a typed call when the signature expects a null pointer. Bounds and pointer checks use the same `$16` and `$17` statuses as Pascal. [Reference helpers](../examples/asmrefs.pas) · [Owned aggregates](../examples/asmagg.pas) · [Indexed pointers](../examples/asmindex.pas) · [Runtime memory services](../examples/asmbuf.pas)

For a runnable boundary check, try `.loadvar` on an owned array and then use `.loadref` on one of its elements. The scalar helper gives `$19` for the array operand. [Assembly helper diagnostic](diagnostic-labs.md#distinguish-a-scalar-assembly-helper-from-a-checked-field-or-element-access)

The signed ABI also supports typed managed arguments and results for supported Record and bounded-string layouts.

| Feature | Syntax and contract |
| --- | --- |
| Typed Record value | `.call Target, Item` or `.prepare Item` followed by `.callprep Target`. The callee gets a copy of the matching nominal Record. Eligible operands include a formal, owned value, child, indexed row or dereferenced pointer |
| Typed Record result | `.return Item` supplies a matching value. `.call Target => Output, Args` or `.callprep Target => Output` captures a valid destination |
| Bounded-string value | `.call Target, Text` or `.prepref Text` followed by `.callprep Target`. The published signature determines whether a string is passed by value or borrowed |
| Bounded-string result | `.return Text` supplies an eligible formal or owned string. `.call Target => Output, Text` or `.callprep Target => Output` commits to the bounded destination after validation |

Managed-result routines use an explicit `.return Value`. Argument and destination checks use the declared shape and access path. Keep source types and public signatures compatible across replacement. [Pascal data shapes](data.md) · [DLL publication and lifetimes](pascal.md#publication-and-lifetimes)

### Managed results on the demo disks

The formatter in chapter 10 declares `Make(Prefix: string[8]; Total: word): string[8]`. Its Pascal caller assigns the result to bounded text and checks it successfully. A VICE probe using owned Assembly variables `Prefix` and `Output`, both `string[8]`, stopped at Build with `ERROR $06 0000` on the following call.

```asm
    .call TagFmt.Make => Output, Prefix, #$2055
```

The prepared form using `.prepref Prefix`, a word argument, and `.callprep TagFmt.Make => Output` gave the same error. These checks used standalone and ReadyOS on both the downloadable demo and the boot-time cache disk. A separate probe successfully read the fourth character of an initialized `Output` with `.loadref Output, #4` on those same builds.

For this report, let Pascal receive the managed result. `Report.Tag` already exposes the length and final character as a word, so an Assembly client can use the scalar call pattern. The Record inspection chapter uses the same approach with `Inspect`. For a working checked Record borrow in either launcher, start with `LOCALCH.PAS`, where the Record and pointer type stay private to one Assembly unit. [Pascal formatter and scalar result](../tutorial/10-report-label.md#inspect-text-on-the-40-column-shell) · [Assembly scalar bridge and direct Record result probe](../tutorial/14-report-assembly.md#direct-managed-destinations-and-the-released-disk) · [Private child Record lab](disk-examples.md#read-a-private-child-record)

## Macros and macro libraries

Put a line-leading `.macro Name [N]` definition inside a routine and close it with `.endmacro`. Definitions are visible across the unit, including before the definition appears in the source. Numbered parameters substitute the operands passed to `.mcall`. Each invocation gives its `@@` labels independent identities. Names beginning with two underscores are reserved in macro-bearing sources.

```asm
    .macro AddN 2
    .repeat \2
    clc
    adc \1
    .endrep
    .endmacro

    lda #6
    .mcall AddN, #9, 4
```

A remains `$2A` after the expansion executes. A nested macro can forward operands. Expansion accepts up to eight definitions and four nested invocations, with up to three arguments of up to 19 characters apiece. Quoted and grouped text protects embedded commas. The prepass limits expanded source to 4,096 bytes. The compiled payload and diagnostic metadata have their own limits.

| Directive | Behavior |
| --- | --- |
| `.if Value`, `.else`, `.endif` | Include the nonzero or zero arm at Build |
| `.repeat Count`, `.endrep` | Include the body up to 255 times |
| `.assert Value` | Report a compiler error when the expression is zero |
| `.mlib SAMPLE.MAC` | Use another file's macro definitions from the boot-staged REU cache |

Conditional operands accept unsigned 16-bit decimal, hex, binary, Pascal scalar constants, or substituted parameters, with an optional `#`. Control blocks can nest four levels and the prepass can apply up to 1,024 control directives. A disabled arm is skipped.

A macro library is a SEQ file containing definitions and comments. A unit can import two libraries of up to 768 bytes each. Names accept up to 16 letters, digits, periods, hyphens or underscores. Put the import between routine statements. The assembler reports source-library offsets starting at `$4000` and `$4300`. Ctrl-G can jump to the import site for a library catalog error or to the invocation for an expansion error. A saved DLL needs its runtime DLL dependencies for loading and running. [Nested macros](../examples/asmmac.pas) · [Conditional expansion](../examples/asmctl.pas) · [Library caller](../examples/asmlib.pas) · [Library file](../examples/sample.mac)

Package up to two project libraries with the signed disk builder's repeatable `--macro-library NAME=FILE` option. It stages `SAMPLE.MAC` by default. The cold launcher checks the archive and places the named inputs into separate REU slots. During F1, `.mlib` looks up the name and reads its source from those slots. A name missing from the staged inputs gives `ERROR $0C` at the import. To change the staged macro text, update the boot archive and start a new session. The previously published disk reads macro libraries from the source drive during Build. [Diskless requirement](../requirements.md#no-code-loads-from-disk-after-startup) · [Signed disk builder](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/build_support/stock/public-record-abi/implicit-assembly-handoff/pack_signed_disk.py)

## Errors and disk workflow

F1 Build validates the new candidate before publication. An unknown mnemonic, illegal addressing mode, malformed directive, or invalid branch usually reports `ERROR $02`. A table or phase can exceed its capacity and report `$03`. An operand form beyond the assembler's supported typed grammar can report `$19`. Use Ctrl-G to open the location for a Build diagnostic. Resolve dependent units and recompile, then use Ctrl-O to save a working DLL on the configured drive. In a fresh session, Ctrl-L can load a saved dependency closure. [Shell keys and diagnostic meanings](editor.md#diagnostics)

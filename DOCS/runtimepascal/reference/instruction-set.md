# NMOS 6502 instruction set

[Reference home](README.md) · [Native Assembly source](assembly.md) · [Relocation workshop](../tutorial/08-assembly-tools.md)

Runtime Pascal assembles all 151 documented NMOS 6502 opcode forms for the C64's 6510. Use the first table to choose an operand form. The second table tells you which forms a mnemonic accepts and which byte the assembler emits. The ABI rules still apply when the code runs as a DLL. [Working with registers, frames, and typed calls](assembly.md#abi-frames-and-scalar-calls)

## Read the operand

| Mode in the opcode table | How you write it | Bytes emitted | How the operand is used |
| --- | --- | ---: | --- |
| Implied | `clc` | 1 | The instruction itself supplies any operand. |
| A | `asl a` | 1 | Operate on the accumulator. |
| # | `lda #$2A` | 2 | Use the following literal byte. |
| zp | `lda $21` | 2 | Use the address in page zero. |
| zp,X | `lda $21,x` | 2 | Add X and wrap the address within page zero. |
| zp,Y | `ldx $21,y` | 2 | Add Y and wrap the address within page zero. |
| abs | `lda $1234` | 3 | Use the following 16-bit address. |
| abs,X | `lda $1234,x` | 3 | Add X to a 16-bit address. |
| abs,Y | `lda $1234,y` | 3 | Add Y to a 16-bit address. |
| (abs) | `jmp ($1234)` | 3 | Read the destination address from the given memory location. |
| (zp,X) | `lda ($21,x)` | 2 | Add X within page zero, then read the pointer at that location. |
| (zp),Y | `lda ($21),y` | 2 | Read the pointer from page zero, then add Y to its 16-bit value. |
| rel | `bne Loop` or `bne -2` | 2 | Add a signed byte to the address immediately after the branch. |

Every instruction begins with one opcode byte. For a word operand the low byte comes first. `lda $1234,x` becomes `BD 34 12`. `asl a` becomes `0A`. In `bne -2` the second byte is `FE`, so a taken branch goes back to the same instruction. A named branch to the next instruction and the explicit `bne +0` both emit displacement zero.

A numeric address below `$0100` first tries the matching zero-page mode. If that mode is absent for the mnemonic, the assembler tries the corresponding absolute mode. This is why `lda $21,x` emits `B5 21` while `lda $21,y` emits `B9 21 00`. Writing more leading zeroes leaves the value the same. When a label contributes a movable address, the assembler starts with a word operand and records the fixup. An immediate such as `#<Table+1` explicitly selects a byte of that address.

Use the register that the addressing mode permits. `ldx $21,y` fits the row for LDX, but `ldx $21,x` has no opcode. Indirection through a zero-page pointer requires a fixed location in page zero. Long dotted branches are assembler directives with their own size and relocation rules. [Symbols and strict or widening branches](assembly.md#strict-and-widening-branches)

## Opcode bytes by mnemonic

Only the allowed modes appear. A missing mode gives a Build diagnostic unless a short numeric address can use the absolute form described above. All byte values in this table are hexadecimal.

| Mnemonic | Mode and opcode byte |
| --- | --- |
| `ADC` | # `$69` · zp `$65` · zp,X `$75` · abs `$6D` · abs,X `$7D` · abs,Y `$79` · (zp,X) `$61` · (zp),Y `$71` |
| `AND` | # `$29` · zp `$25` · zp,X `$35` · abs `$2D` · abs,X `$3D` · abs,Y `$39` · (zp,X) `$21` · (zp),Y `$31` |
| `ASL` | A `$0A` · zp `$06` · zp,X `$16` · abs `$0E` · abs,X `$1E` |
| `BCC` | rel `$90` |
| `BCS` | rel `$B0` |
| `BEQ` | rel `$F0` |
| `BIT` | zp `$24` · abs `$2C` |
| `BMI` | rel `$30` |
| `BNE` | rel `$D0` |
| `BPL` | rel `$10` |
| `BRK` | Implied `$00` |
| `BVC` | rel `$50` |
| `BVS` | rel `$70` |
| `CLC` | Implied `$18` |
| `CLD` | Implied `$D8` |
| `CLI` | Implied `$58` |
| `CLV` | Implied `$B8` |
| `CMP` | # `$C9` · zp `$C5` · zp,X `$D5` · abs `$CD` · abs,X `$DD` · abs,Y `$D9` · (zp,X) `$C1` · (zp),Y `$D1` |
| `CPX` | # `$E0` · zp `$E4` · abs `$EC` |
| `CPY` | # `$C0` · zp `$C4` · abs `$CC` |
| `DEC` | zp `$C6` · zp,X `$D6` · abs `$CE` · abs,X `$DE` |
| `DEX` | Implied `$CA` |
| `DEY` | Implied `$88` |
| `EOR` | # `$49` · zp `$45` · zp,X `$55` · abs `$4D` · abs,X `$5D` · abs,Y `$59` · (zp,X) `$41` · (zp),Y `$51` |
| `INC` | zp `$E6` · zp,X `$F6` · abs `$EE` · abs,X `$FE` |
| `INX` | Implied `$E8` |
| `INY` | Implied `$C8` |
| `JMP` | abs `$4C` · (abs) `$6C` |
| `JSR` | abs `$20` |
| `LDA` | # `$A9` · zp `$A5` · zp,X `$B5` · abs `$AD` · abs,X `$BD` · abs,Y `$B9` · (zp,X) `$A1` · (zp),Y `$B1` |
| `LDX` | # `$A2` · zp `$A6` · zp,Y `$B6` · abs `$AE` · abs,Y `$BE` |
| `LDY` | # `$A0` · zp `$A4` · zp,X `$B4` · abs `$AC` · abs,X `$BC` |
| `LSR` | A `$4A` · zp `$46` · zp,X `$56` · abs `$4E` · abs,X `$5E` |
| `NOP` | Implied `$EA` |
| `ORA` | # `$09` · zp `$05` · zp,X `$15` · abs `$0D` · abs,X `$1D` · abs,Y `$19` · (zp,X) `$01` · (zp),Y `$11` |
| `PHA` | Implied `$48` |
| `PHP` | Implied `$08` |
| `PLA` | Implied `$68` |
| `PLP` | Implied `$28` |
| `ROL` | A `$2A` · zp `$26` · zp,X `$36` · abs `$2E` · abs,X `$3E` |
| `ROR` | A `$6A` · zp `$66` · zp,X `$76` · abs `$6E` · abs,X `$7E` |
| `RTI` | Implied `$40` |
| `RTS` | Implied `$60` |
| `SBC` | # `$E9` · zp `$E5` · zp,X `$F5` · abs `$ED` · abs,X `$FD` · abs,Y `$F9` · (zp,X) `$E1` · (zp),Y `$F1` |
| `SEC` | Implied `$38` |
| `SED` | Implied `$F8` |
| `SEI` | Implied `$78` |
| `STA` | zp `$85` · zp,X `$95` · abs `$8D` · abs,X `$9D` · abs,Y `$99` · (zp,X) `$81` · (zp),Y `$91` |
| `STX` | zp `$86` · zp,Y `$96` · abs `$8E` |
| `STY` | zp `$84` · zp,X `$94` · abs `$8C` |
| `TAX` | Implied `$AA` |
| `TAY` | Implied `$A8` |
| `TSX` | Implied `$BA` |
| `TXA` | Implied `$8A` |
| `TXS` | Implied `$9A` |
| `TYA` | Implied `$98` |

## Follow an opcode in an existing DLL

For this exercise use ReadyOS on the downloadable demo, or either launcher with the boot-time cache disk. Open [ASMADDR.PAS](../examples/asmaddr.pas) and find `lda Data-1,x`. It uses absolute X indexing and starts with `$BD`. Its next two bytes form the relocated address of `Data-1`. With X set to 2, the instruction reads the second byte at `Data`, which is 42. Build and run for `$2A`. Press F6 and run again. The table address is fixed up for the restored placement and the result is still `$2A`. [Launcher and disk compatibility for this lab](../tutorial/08-assembly-tools.md#pick-the-lab-for-your-launcher)

If you change the instruction to `ldx Data-1,x`, Build should give `$02` because the LDX row has no absolute X mode. F3 can still run the previous publication. Restore `lda` to make the source build again. This is a convenient way to distinguish an encoding error from a bad value at runtime.

The [Build timing replay](../architecture/timing.md#reproduce-the-measurements) accepts `--fixture opcode-forms`. It assembles all 151 forms into one DLL, checks every emitted byte, then runs its first export for `$2A`. Its test returns before the machine can execute the opcode probes. [Assembler table](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/src/asmopcodes.asm) · [VICE encoding fixture](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/tests/build_timing_vice.py)

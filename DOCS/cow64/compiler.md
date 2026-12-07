# COW64 compiler and language reference

COW64 compiles the twelve original COW instructions on a stock Commodore 64. The compiler lives in 6510 assembly and emits machine code that calls a small runtime in the resulting PRG. A BASIC `SYS` line launches the result. [Native compiler source](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/COW64/native/compiler.asm) · [Original COW language reference](https://bigzaphod.github.io/COW/)

## Source on drive 8

Put source in a sequential file containing case-sensitive ASCII command spellings. Source filenames on the workshop disk end with `.MOO`. Copy a file from the host into the D64 with VICE’s disk utility.

```sh
c1541 -attach cow64.d64 -write my.moo my.moo,s
```

The compiler recognizes tokens anywhere in the byte stream and ignores intervening text. Tokens can be adjacent or separated by whitespace. A comment must avoid the exact instruction spellings, even as part of a word. A first-line `; @C64` or `; @PASTURE` comment selects an I/O adapter. Both adapters use the same instruction set and tape. [C64 runtime guide](runtime.md)

## Compile, save, and run

Mount the workshop on drive 8 and type `LOAD"COW64",8,1` followed by `RUN`. Enter the complete source filename, then enter a new output name of up to 16 characters. The filename prompt accepts letters, digits, spaces, periods, and hyphens. The 1541 refuses an existing output name. After a successful save, press **Y** to load the result from disk and run it, or **N** or **Return** to keep compiling. An empty source name returns to BASIC.

| Message | Meaning |
| --- | --- |
| `NO COW INSTRUCTIONS` | The source contains no recognized case-sensitive tokens. |
| `UNMATCHED LOOP AT RECORD` | A loop search could not resolve its destination. The number is a zero-based record index. Consecutive identical moves or arithmetic instructions can share a record. |
| `SOURCE HAS TOO MANY TOKEN RUNS` | The source exceeded the 4,095-record limit. |
| `COMPILED CODE DOES NOT FIT` | The runtime and emitted code exceeded the space from `$0801` up to `$4000`. |
| `DRIVE 8 ERROR` | The following status is from the drive. `62` means file not found and `63` means file exists. |

## Tape and instructions

The C64 implementation has 256 unsigned byte cells, initially zero, with the position at cell zero. Arithmetic wraps at 256. Moving beyond either end exits the program. The save register starts empty and holds one byte.

| Code | Instruction | Behavior |
| --- | --- | --- |
| 0 | `moo` | Searches backward for the matching `MOO`, skipping the immediately preceding instruction, then executes the opener. |
| 1 | `mOo` | Moves one cell left. |
| 2 | `moO` | Moves one cell right. |
| 3 | `mOO` | Executes the current cell as an instruction number. Value 3 and values above 11 exit the program. |
| 4 | `Moo` | Prints the current cell as a PETSCII character when it is nonzero. On zero, reads a character from the keyboard. |
| 5 | `MOo` | Subtracts one from the current cell. |
| 6 | `MoO` | Adds one to the current cell. |
| 7 | `MOO` | Continues if the cell is nonzero. On zero, skips the immediately following instruction while searching for the matching `moo`, then resumes after the closer. |
| 8 | `OOO` | Clears the current cell. |
| 9 | `MMM` | Copies the cell into the save register if empty. Otherwise writes the saved byte into the cell and empties the register. |
| 10 | `OOM` | Writes the current byte through the selected runtime’s numeric output. |
| 11 | `oom` | Reads through the selected runtime’s numeric input and replaces the current cell. |

Give a loop at least one body instruction between the opener and closer. A common pattern is `MOO OOM MOo moo`, which prints a countdown and stops when the cell reaches zero. The workshop’s `COUNT.MOO` starts at three.

```text
MoO MoO MoO
MOO OOM MOo moo
```

## How code is emitted

The native compiler streams the source from disk, scans tokens, and combines consecutive identical tape moves or arithmetic operations. A first pass assigns a 6510 address to each record. A second pass emits runtime calls, relative tests, and absolute loop jumps. The compiler saves the completed program to disk after successful compilation. A separate copy of the selected runtime travels with each output PRG.

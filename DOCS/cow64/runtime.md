# COW64 runtime and C64 I/O

The output PRG includes the tape, keyboard character I/O, and one numeric I/O adapter. Choose an adapter with the first comment in the source file.

| First line | Numeric input and output |
| --- | --- |
| Ordinary COW source | Decimal input and output through the C64 screen editor. |
| `; @C64` | Commands for the screen and VIC-II, plus keyboard or joystick polling. |

`Moo` uses the C64 screen editor in both modes. A nonzero cell prints as PETSCII, and value 10 prints as Return. A zero cell reads the first character of a line entered with **Return** and consumes the rest of that line. A bare Return becomes value 10. `ECHO.MOO` on the workshop disk demonstrates the character path with `Moo Moo`.

## Console adapter

`OOM` prints the unsigned byte in decimal, followed by Return. `oom` reads a line from the keyboard, accumulates decimal digits, and wraps the result at 256. `ONE.MOO` prints `1` and `COUNT.MOO` prints a countdown. [Compiler and language reference](compiler.md)

## C64 adapter

`OOM` sends one byte at a time. Start with the command number, then send its arguments in order. An address is two bytes, low byte first. An unknown command number is ignored. `oom` reads the selected input, or returns the result of a pending masked read.

| Command | Arguments | Effect |
| --- | --- | --- |
| `0` | None | Clear the screen through the KERNAL screen editor. |
| `1` | Color | Set the border at `$D020` from the low four bits. |
| `2` | Color | Set the background at `$D021` from the low four bits. |
| `3` | PETSCII byte | Send one character or control code to KERNAL `CHROUT`. |
| `4` | None | Wait for raster line 249 and then for the raster to leave it. |
| `5` | None | Select KERNAL `GETIN`, the default. `oom` returns a PETSCII key or zero. |
| `6` | None | Select joystick port 2. `oom` returns its active-high state mask. |
| `7` | Address, byte | Write one byte to RAM or an I/O register. |
| `8` | Address, mask | On the next `oom`, read one byte, AND it with the mask, and resume the selected input after that read. Use mask `255` for an unfiltered read. |
| `9` | Address, length low, length high, data bytes | Upload that many bytes to consecutive addresses. Each subsequent `OOM` supplies one data byte until the upload is complete. |
| `10` | Source, destination, width, height, source stride, destination stride | Copy a byte rectangle from left to right and top to bottom. Zero width or height copies nothing. |
| `11` | Address, byte, count | Fill consecutive addresses. An 8-bit count of zero fills 256 bytes. |
| `12` | Line | Wait for the specified raster line from 0 through 255. |
| `13` | Address, number | Write three decimal digits with leading zeroes to consecutive addresses. |
| `14` | Line, address, byte, address, byte | Wait for the raster line, then perform both writes. |

The `MEMORY.MOO` example fills one RAM page, uploads text across a page boundary, copies a rectangle into a buffer with a different stride, and prints `A` after a masked read. [Memory example source](examples/memory.moo) · [C64 shim source](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/COW64/native/c64_io.asm)

### Set VIC-II colors

`BORDER.MOO` sends command 1 with color 7 (yellow), then command 2 with color 6 (blue). The first `OOM` sends command 1. The next six increments turn 1 into its argument, 7.

```text
; @C64
MoO OOM
MoO MoO MoO MoO MoO MoO OOM
OOO MoO MoO OOM
MoO MoO MoO MoO OOM
```

### Clear, print, and wait

This program sends command 0 to clear the screen, command 3 with PETSCII 33 to print `!`, and command 4 twice to wait two frames before returning. Keep the adapter comment on the first line so the compiler selects C64 I/O.

```text
; @C64
OOO OOM
MoO MoO MoO OOM
MoO MoO MoO MoO MoO MoO MoO MoO MoO MoO
MoO MoO MoO MoO MoO MoO MoO MoO MoO MoO
MoO MoO MoO MoO MoO MoO MoO MoO MoO MoO OOM
OOO MoO MoO MoO MoO OOM OOM
```

### Poll the keyboard and joystick

`KEY.MOO` polls with `oom` until the result is nonzero and then prints that key using `Moo`. It does not wait for Return. `JOY.MOO` selects port 2 by sending 6 with `OOM`. It polls with `oom` and turns the border green when any direction or fire is down. Sequential polls return the held joystick state, so a game that needs a single action per press should remember the previous state.

| Mask | Joystick input |
| --- | --- |
| `1` | Up |
| `2` | Down |
| `4` | Left |
| `8` | Right |
| `16` | Fire |

Multiple active inputs add together. A value of 20 means left and fire. Zero means idle. [KEY.MOO source](examples/key.moo) · [JOY.MOO source](examples/joy.moo)

## How Pasture Hop uses the shim

Pasture Hop selects `; @C64`. Its COW source supplies the screen and sprite addresses, bitmap data, PETSCII map, raster lines, and every VIC-II register value. The same commands are available to any `@C64` program. [Pasture Hop source](examples/pasture.moo)

- **Set up the sprites and scenery.** Command 9 uploads sprite masks to `$3F80` and `$3FC0`. Command 7 sets the VIC sprite pointers and coordinates. The header, prompt text, and terrain strips are character data in RAM.
- **Read controls and collisions.** `oom` polls the KERNAL for Space. Command 8 reads the fire bit from `$DC00` and the sprite/background collision bits from `$D01F`. The COW program remembers the previous fire state to produce one jump per press.
- **Scroll and draw.** Command 14 writes `$D016` and `$D018` at lines 235 and 125. The upper part of the screen uses the mixed-case font with zero scroll. The pasture uses the graphics font and scroll offsets of `0`, `2`, `4`, or `6` pixels. When the offset wraps, the COW program copies the terrain one column left and inserts the next map column with command 10.
- **Update the cow and score.** The COW program looks up the sprite Y position using the remaining jump frames, writes the same Y to both sprite registers, and uses command 13 to display its distance as three digits.

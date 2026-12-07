# COW64 runtime and C64 I/O

The output PRG includes the tape, keyboard character I/O, and one numeric I/O adapter. Choose an adapter with the first comment in the source file.

| First line | Numeric input and output |
| --- | --- |
| Ordinary COW source | Decimal input and output through the C64 screen editor. |
| `; @C64` | Commands for the screen and VIC-II, plus keyboard or joystick polling. |
| `; @PASTURE` | Pasture Hop’s frame input and rendering protocol. |

`Moo` uses the C64 screen editor in all three modes. A nonzero cell prints as PETSCII, and value 10 prints as Return. A zero cell reads the first character of a line entered with **Return** and consumes the rest of that line. A bare Return becomes value 10. `ECHO.MOO` on the workshop disk demonstrates the character path with `Moo Moo`.

## Console adapter

`OOM` prints the unsigned byte in decimal, followed by Return. `oom` reads a line from the keyboard, accumulates decimal digits, and wraps the result at 256. `ONE.MOO` prints `1` and `COUNT.MOO` prints a countdown. [Compiler and language reference](compiler.md)

## C64 adapter

`OOM` sends the current byte as a command. Commands 1 through 3 take a second byte, which is consumed by the next `OOM`. Unknown command numbers are ignored. `oom` polls the selected device and replaces the current cell.

| Command sent with `OOM` | Effect |
| --- | --- |
| `0` | Clears the screen through the KERNAL screen editor. |
| `1`, then a byte | Sets the border color at `$D020`. The low four bits select the color. |
| `2`, then a byte | Sets the background color at `$D021`. The low four bits select the color. |
| `3`, then a byte | Sends one PETSCII byte to the KERNAL, including screen-editor controls. |
| `4` | Waits for raster line 249 and then for the raster to leave it. Repeated calls pace at the display’s frame rate. |
| `5` | Selects keyboard polling, the default. `oom` returns a PETSCII key code or zero when the queue is empty. |
| `6` | Selects joystick port 2. `oom` returns an active-high state mask. |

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

## Pasture Hop adapter

The `; @PASTURE` adapter wires the same numeric instructions to the game’s display and controls. The COW source owns jump timing, scoring, and game state. The runtime owns the screen buffers, VIC-II register writes, raster split, and input sampling. [Pasture Hop source](examples/pasture.moo) · [Display adapter source](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/COW64/pasture.asm)

At startup, `OOM` emits 724 asset bytes in this order.

| Bytes | Data |
| --- | --- |
| 64 + 64 | Sprite 0 ink and sprite 1 body, each with a 63-byte mask and one padding byte. |
| 32 | Sprite height by remaining jump frame. |
| 4 × 30 | Mixed-case header rows, including the greeting, credits, and score label. |
| 2 × 30 | Ready and retry messages. |
| 6 × 64 | PETSCII strips for the upper and lower clouds, hills, fence, grass, and soil. |

Each frame reads two bytes with `oom`. The first reports a new **Space** or joystick fire press, and the second reports the previous frame’s sprite/background collision. Both use `0` for false and `1` for true. It then sends six values with `OOM` in this order.

| Field | Meaning |
| --- | --- |
| Mode | `0` ready, `1` playing, `2` crashed. |
| Reset | `1` redraws the start of the pasture. |
| Jump | Index into the height table, from `0` to `31`. |
| Phase | Fine-scroll phase `0` through `3`, rendered at `0`, `2`, `4`, or `6` pixels. |
| Shift | `1` advances the map by one character column. |
| Distance | Score byte displayed as three decimal digits. |

The VIC-II uses the mixed-case font above the raster split and the graphics font below it. Register `$D016` moves the pasture smoothly while the greeting and score stay fixed. Two monochrome sprites share one set of coordinates. The runtime feeds the VIC-II collision latch back into the next COW frame. [VIC-II register reference](https://c64.wiki/wiki/VIC-II)

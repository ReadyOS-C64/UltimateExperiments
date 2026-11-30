# C64 modular doubling benchmark

Start at 12,345 and apply `x = 2x mod 16,381` 5,000 times. Each update doubles the current value and subtracts the modulus if needed. The maximum intermediate is 32,760, within the range of a signed 16-bit integer. The expected result is **10,545 ($2931)**.

The inline programs do the update in the loop. The call variants invoke it once per iteration. Pascal and C take one 16-bit value and return one 16-bit value. Runtime Pascal Assembly uses its word argument and return ABI. BASIC V2 uses `X%` and `M%` for integer storage, with ROM floating-point expression evaluation and a conventional `FOR` counter. The GOSUB uses `RETURN`, and the GOTO version jumps back to a fixed continuation line.

## Timing and size

VICE x64sc 3.10 ran in PAL mode at 100% speed with warp disabled. The monitor stopwatch measured emulated cycles with the display and IRQs enabled. The times use 985,248 cycles per second. BASIC starts at the ROM's `RUN` handler and stops as it enters `PRINT`. The standalone native builds start at their program body and stop after writing the two checksum bytes. Runtime Pascal measures a second run through the normal runtime entry with the required DLLs resident, on a 128 KiB REU. Compilation and disk I/O sit outside the intervals.

BASIC, C and TRSE sizes are complete PRG files, including the two-byte load address. Runtime Pascal file sizes include the smallest applicable RPD format and both files for a cross-DLL case. DLL payload is the byte count recorded in the objects, summed across the participating units. The shared standalone host is a separate 50,669-byte PRG.

cc65 used `-Oirs -Cl` to place local variables in static storage. An additional run used automatic locals. Oscar64 1.32.273 used `-O2` with its native C64 target and `__noinline` on the step. TRSE used the local macOS build and the included OrgAsm settings. The TRSE function uses unit-level scratch storage. The Runtime Pascal function uses a routine-local word. The harness checks the C and TRSE call sites in their generated listings and checks the checksum for every sample.

Runtime Pascal calls a resident DLL export through a gate. cc65 statically links the separately compiled C file. Oscar64 compiles both source files into one PRG and can optimize across them. TRSE compiles the imported `.tru` into the main PRG.

## Results

Each cell gives VICE cycles and file bytes. The two runs for each case returned the same checksum and cycle count.

| Implementation | Inline | Local call | Separate source or DLL |
| --- | ---: | ---: | ---: |
| BASIC V2 | 43,181,678 / 99 B | 50,734,338 / 115 B (GOSUB) | 52,446,103 / 118 B (GOTO) |
| Runtime Pascal | 636,191 / 381 B | 1,991,355 / 514 B | 2,007,719 / 863 B |
| Runtime Pascal Assembly | 221,693 / 319 B | 582,037 / 351 B | 597,812 / 612 B |
| cc65 | 423,243 / 373 B | 1,019,022 / 421 B | 1,019,022 / 421 B |
| Oscar64 | 207,399 / 195 B | 423,909 / 214 B | 423,909 / 214 B |
| TRSE | 390,520 / 142 B | 626,648 / 174 B | 626,648 / 174 B |

The BASIC GOSUB and GOTO variants each stay in a single program. With automatic locals, cc65 took 943,224 cycles inline (402 B) and 1,946,179 cycles with calls in either source layout (435 B).

Runtime Pascal's inline, local and cross-DLL payloads were 122, 253 and 255 bytes. Assembly's payloads were 60, 92 and 94 bytes. The cross-DLL Pascal pair takes 863 bytes on disk because its 165-byte provider exceeds the compact single-page file limit. Across 5,000 calls, the DLL version added 16,364 cycles in Pascal and 15,775 in Assembly over the corresponding local calls.

The [raw results](results.json) include both samples, PRG hashes, and the object sizes and import counts per DLL. The [cc65 automatic-locals results](cc65-automatic-locals.json) cover the alternate storage mode. The [comparison chart](c64-benchmark-comparison.png) uses the main results. Regenerate it with `python3 benchmarks/moddouble/plot-comparison.py` and Matplotlib.

## Reproduce

From the Runtime Pascal project directory, build the Runtime Pascal standalone image with `make combined`. Put `x64sc`, `petcat`, `acme`, `cc65` and `cl65` on PATH. Supply the Oscar64 and TRSE executable paths if those tools are outside PATH.

```sh
python3 benchmarks/moddouble/run.py \
  --oscar /path/to/oscar64 --oscar-include /path/to/oscar64/include \
  --trse /path/to/trse --samples 2
```

The driver saves PRGs, RPDs, compiler listings where available, monitor logs and `results.json` under `build/moddouble`. Pass variant names such as `pas-local trse-cross` to run a subset. Pass `--cc65-stack-locals` for the automatic-locals comparison.

## Run the disk image

Attach [moddouble.d64](moddouble.d64) as drive 8. The `B-*` files are BASIC, `CC-*` are cc65, `OS-*` are Oscar64, and `TR-*` are TRSE. Load a PRG and enter `RUN`. BASIC prints the result. The other standalone programs leave it at `$C000–$C001` for `PRINT PEEK(49152)+256*PEEK(49153)`.

For Runtime Pascal, enable a 128 KiB REU, load `RPSTAND` and enter `RUN`. Use Ctrl-L to load `PASIN.RPD`, `PASLOCAL.RPD` or `PASCROSS.RPD` for Pascal, or `ASMIN.RPD`, `ASMLOCAL.RPD` or `ASMCROSS.RPD` for Assembly. Ctrl-L loads the required step DLL for the cross-module programs. Press F3 for `RESULT $2931`.

# Measured Build and DLL call performance

[Architecture index](README.md) · [Phase ownership and memory profiles](phases.md)

Build time and runtime call time measure different paths. F1 enters the compiler, mounts and runs its phases, and publishes a candidate. F3 activates the selected dependency graph before it enters the first export. Once the graph is active, an imported call follows the linked gate from the caller to the provider.

The fixtures run on the signed Runtime Pascal disk in VICE 3.10's cycle-accurate C64 emulator. Use the PAL clock of 985,248 cycles per second to convert the emulated measurements on this page. A host running VICE at warp speed can finish the test in a different amount of wall time. [VICE C64 clock rates](https://vice-emu.sourceforge.io/vice_17.html)

## Compiling a 500-line module

The source line count describes physical lines after conversion to C64 line endings. Source bytes, parsed records, emitted code, initializers and canonical object payload are separate budgets. A 500-line source with comments, data, or short statements can fit where 500 statements that each emit a sequence of instructions hit a compiler or object limit.

The 5,375-byte source buffer applies to standalone and backed ReadyOS. Bankless ReadyOS allows 2,303 normalized source bytes. Each DLL has a maximum compiled payload of 511 bytes. The [phase guide](phases.md#backing-and-placement) gives the placement and overlay constraints for each profile.

The stopwatch starts at the resident F1 Build entry and stops when it returns to the shell. It includes Parse, Emit, validation, publication, and any stock transfers or IEC reads those stages request. F2 has already loaded the source, and the shell draws its completion message after the stop. First Build uses a fresh VICE session for each fixture. The next F1 immediately rebuilds the same source in the same session, where the compiler can reuse eligible caches and replace the currently published unit. VICE used an emulated 1581 with true drive enabled. [VICE stopwatch](https://vice-emu.sourceforge.io/vice_12.html)

| 500-line module | Normalized source | DLL payload | Run result |
| --- | --- | ---: | ---: |
| Pascal table | 1,438 B, 400 initialized array entries and one array lookup | 443 B | $09 |
| Native Assembly increment sequence | 2,083 B, 493 explicit instructions | 497 B | $EB |

| PAL profile | Fixture | First F1 | Immediate rebuild |
| --- | --- | ---: | ---: |
| Standalone, 128 KiB REU | Pascal | 61,719,676 cycles · **62.64 s** | 1,491,213 cycles · **1.51 s** |
| Standalone, 128 KiB REU | Assembly | 72,603,156 cycles · **73.69 s** | 14,064,767 cycles · **14.28 s** |
| ReadyOS, 128 KiB REU, bankless | Pascal | 50,559,596 cycles · **51.32 s** | 45,954,963 cycles · **46.64 s** |
| ReadyOS, 128 KiB REU, bankless | Assembly | 56,503,134 cycles · **57.35 s** | 55,757,192 cycles · **56.59 s** |
| ReadyOS, 1 MiB REU, backed | Pascal | 50,439,996 cycles · **51.20 s** | 45,191,080 cycles · **45.87 s** |
| ReadyOS, 1 MiB REU, backed | Assembly | 56,313,894 cycles · **57.16 s** | 51,113,435 cycles · **51.88 s** |

The Pascal table uses 89 blank lines. The Assembly source has 491 `INX` instructions, bracketed by `LDX #0` and `TXA`. A 464-entry version kept the same 500-line total and grew the DLL payload to 507 bytes. It took 62.75 seconds on first Build and 1.61 seconds on immediate rebuild. At 480 entries, F1 reported the limit diagnostic `ERROR $03`. Both timed sources fit in the primary source buffer, so neither measures a long-source extension transfer. Each row is one first/rebuild pair. Both standalone cases were repeated and their times agreed within 0.03 seconds. The fixtures exercise different compiler workloads. The longer ReadyOS rebuilds are combined Build times. These measurements group CPU work, overlay/cache transfers and IEC waits together.

An additional Pascal unit with ten word updates, a conditional and fourteen executable statements returned `$0A0B`. Its 500 physical lines include 476 blanks. It built a 254-byte payload in **56.88 s** and rebuilt in **1.00 s** on standalone PAL. This gives a second Pascal workload with executable arithmetic and branching.

## Repeated DLL calls

A statically linked inter-unit scalar call uses a `JSR` to a stable export gate. The gate contains an absolute `JMP` whose destination is the provider's current linked entry. The provider's `RTS` returns directly to the caller. A comparable local call uses a `JSR` to the target and has no gate jump. The absolute `JMP` costs three 6510 instruction cycles.

The benchmark compiled and published eight units through the shell and verified all six benchmark cases with ordinary Run before timing them. It reached each already linked entry from a calibrated 6510 harness using cascaded CIA2 timers. The harness disabled display fetches and interrupts for these CPU-cycle readings. The native loop made 16 blocks of 255 calls to a byte function returning 42. The Pascal loop made the same 4,080 calls and accumulated their result in a word. The harness and shell checked both results. Three measurements of every loop agreed.

| 4,080 iterations | Inline value, cycles | Same-unit call, cycles | Cross-DLL call, cycles | Extra cycles per cross-DLL call |
| --- | ---: | ---: | ---: | ---: |
| Native Assembly | 28,657 | 77,617 | 89,857 | 3 |
| Pascal | 261,967 | 449,647 | 461,887 | 3 |

On standalone PAL, the native cross-DLL loop took **91.20 ms** and the Pascal cross-DLL loop took **468.80 ms**. That is about **44,736** and **8,703** calls per second in these specific loops, including the loop body and result handling. The gate added **12,240 cycles** across 4,080 calls in both languages, or **3.05 µs per call** at the PAL clock. The native same-unit call added 12 cycles per iteration over its inline baseline, from the JSR and RTS alone. The cycle counts matched across standalone, bankless ReadyOS, and backed ReadyOS in both PAL and NTSC. At 1,022,730 Hz, the cross-DLL fixtures took 87.86 ms and 451.62 ms, with 2.93 µs of gate cost per call.

A loop that calls an already active DLL measures the steady-state call path. Restoring parked code, relocating the graph, mounting providers, copying aggregates, preparing arguments, and accessing REU state have their own costs. See [activation](library.md#activation-and-library-commands) and [calling conventions](calling.md) for where those operations occur.

## Reproduce the measurements

From the Runtime Pascal directory, [build the signed release](../build.md#rebuild-the-signed-disk) to obtain its symbol maps under `build/release`. Use the exact matching D81. The two scripts copy the disk to temporary storage and generate their sources there.

```sh
python3 tests/build_timing_vice.py --profile standalone --standard pal
python3 tests/call_timing_vice.py build/release --profile standalone --standard both
```

The scripts verify the return values and print the fixture configuration, cycle counts and converted times as JSON. Pass `--fixture near-cap` for the 464-entry Pascal variant or `--fixture arithmetic` for the word update example. Select `--profile bankless` for 128 KiB ReadyOS or `--profile backed` for 1 MiB ReadyOS. [Build benchmark source](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/tests/build_timing_vice.py) · [Call benchmark source](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/tests/call_timing_vice.py)

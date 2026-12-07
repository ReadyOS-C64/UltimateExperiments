# Measured Build and DLL call performance

[Architecture index](README.md) · [Phase ownership and memory profiles](phases.md)

Build time and runtime call time measure different paths. F1 enters the compiler, mounts and runs its phases, and publishes a candidate. F3 activates the selected dependency graph before it enters the first export. Once the graph is active, an imported call follows the linked gate from the caller to the provider.

The original fixtures ran on the previously published signed Runtime Pascal disk in VICE 3.10's cycle-accurate C64 emulator. Use the PAL clock of 985,248 cycles per second to convert the emulated measurements on this page. A host running VICE at warp speed can finish the test in a different amount of wall time. [VICE C64 clock rates](https://vice-emu.sourceforge.io/vice_17.html)

The [current diskless Build results](#default-disk-with-fixed-array-results) include both 500-line fixtures. The [pinned stock measurements](#pinned-readyos-nested-record-compiler) include cold startup.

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

### Boot-time stock cache candidate

In a follow-up trace of the original standalone Pascal build, the 23 KiB Record compiler packet took about 55 seconds to read and the Link catalog took about 5 seconds. The immediate Pascal rebuild reused both packets. The original native Assembly rebuild still fetched its Assembly value workers. Several ReadyOS packets were reread on each Build. [No-disk release requirement](../requirements.md#no-code-loads-from-disk-after-startup)

The diskless build stages and checks compiler packets before the shell prompt. After loading each source, the VICE test detached drive 8 and watched the serial-bus ROM entry points through first Build, immediate rebuild, and Run. Both fixtures produced the results in the table above. Both launchers also ran the fixtures from their REU objects after F6 released the linked RAM. ReadyOS rebuilt again after suspend and resume.

The same difference appears when rebuilding an example from the editor. In PAL VICE with ReadyOS and a 16 MiB REU, Ctrl-L loaded `CHECKD.RPD`, F2 loaded `D.PAS`, and Ctrl-E opened Edit. The original `module-session.d81` took **49.51 s** on the first editor F1 and **45.18 s** on the second. The second Build reopened `RPNEST2`, `RPVALH`, `RPVALEH`, and `RPCATH`. The boot-time-cache `module-session-reu.d81` took **2.15 s** and **2.13 s** with drive 8 detached after the source was loaded. Its serial-bus checks stayed clear. Running `CHECKD` after republishing `D.PAS` returned `$40` in place of the saved graph's `$42`.

| Profile | 500-line PAL fixture | First F1 | Immediate rebuild |
| --- | --- | ---: | ---: |
| Standalone, 256 KiB REU | Pascal table | 2,409,684 cycles · **2.45 s** | 1,490,487 cycles · **1.51 s** |
| Standalone, 256 KiB REU | Assembly increment sequence | 4,640,840 cycles · **4.71 s** | 3,952,002 cycles · **4.01 s** |
| ReadyOS, 256 KiB REU, backed | Pascal table | 4,087,944 cycles · **4.15 s** | 3,415,808 cycles · **3.47 s** |
| ReadyOS, 256 KiB REU, backed | Assembly increment sequence | 6,150,216 cycles · **6.24 s** | 5,516,441 cycles · **5.60 s** |
| ReadyOS, 1 MiB REU, backed | Pascal table | 4,087,203 cycles · **4.15 s** | 3,416,211 cycles · **3.47 s** |
| ReadyOS, 1 MiB REU, backed | Assembly increment sequence | 6,164,670 cycles · **6.26 s** | 5,532,709 cycles · **5.62 s** |

These measurements cover the timed fixtures. The diskless source build has a 256 KiB minimum.

Cold cache admission on the emulated 1581 took **89.88 s** on standalone and **125.59 s** on ReadyOS in a follow-up build. The stopwatch began at Runtime Pascal's startup entry and ended at the shell's first keyboard poll. It excluded loading the launcher or application PRG and included streaming and validating the compiler assets. These measurements predate the addition of two macro input slots to the archive.

### Decoded ReadyOS phases and faster opcode lookup

The follow-up ReadyOS build loads its main Parse and Emit images directly from the admitted REU bank. Both builds use indexed reads for the assembler's mnemonic-table scan. PAL VICE at 256 KiB returned the same fixture values with drive 8 detached and the IEC guard active.

| Profile | 500-line fixture | First F1 | Immediate rebuild |
| --- | --- | ---: | ---: |
| Standalone | Pascal table | 2,409,048 cycles · **2.45 s** | 1,491,150 cycles · **1.51 s** |
| Standalone | Assembly increment sequence | 4,224,007 cycles · **4.29 s** | 3,536,542 cycles · **3.59 s** |
| ReadyOS, backed | Pascal table | 3,397,326 cycles · **3.45 s** | 3,416,941 cycles · **3.47 s** |
| ReadyOS, backed | Assembly increment sequence | 5,020,005 cycles · **5.10 s** | 5,077,597 cycles · **5.15 s** |

Cold startup reached the ReadyOS shell's first keyboard poll in **146.45 s** on the emulated 1581 with a 1 MiB REU, excluding the initial program load. The new ReadyOS archive includes 8,448 bytes for decoded Parse and Emit and the two macro input slots. Those reads occur before the shell prompt. A Build trace put 1.06 million cycles of remaining ReadyOS time in the Record and signature helper setup before the user module's Parse. This work includes checking and decoding the helper packets from REU on each Build.

### Decoded ReadyOS Record and signature helpers

ReadyOS now checks and restores the Record and signature Parse helpers from REU as a single decoded stock packet. The two dense PAL fixtures kept the same results and saved byte-identical DLL images. Drive 8 was detached for first Build, rebuild, Run, F6 restore and a repeat Build after ReadyOS resume.

| ReadyOS, 256 KiB REU | First F1 | Immediate rebuild |
| --- | ---: | ---: |
| 500-line Pascal table | 2,706,678 cycles · **2.75 s** | 2,725,249 cycles · **2.77 s** |
| 500-line Assembly increment sequence | 4,330,228 cycles · **4.40 s** | 4,386,837 cycles · **4.45 s** |
| Pascal word arithmetic with 476 blank lines | 2,258,317 cycles · **2.29 s** | 2,276,449 cycles · **2.31 s** |

The arithmetic run used VICE's IEC trap for startup and source loading, then detached the disk and used the same cycle counters and IEC guard. A separate true-drive test changed one byte of the decoded stock in REU after startup. F1 reported the stock error and left the module registry empty. The test restored the byte in REU and verified Build and Run with drive 8 still detached.

### Standalone cache preparation at startup

The standalone cold loader now fills the existing decoded Parse and Emit cache from the compact phase seeds that it has already loaded into REU. Cold initialization does the decode once. F1 retrieves the main phase images with DMA. The stock archive size stays at 36,864 bytes.

| Standalone PAL, 256 KiB REU | First F1 | Immediate rebuild |
| --- | ---: | ---: |
| 500-line Pascal table | 1,723,595 cycles · **1.75 s** | 1,491,362 cycles · **1.51 s** |
| 500-line Assembly increment sequence | 3,538,803 cycles · **3.59 s** | 3,536,285 cycles · **3.59 s** |

A smaller Assembly module with a staged macro library and 490 blank lines produced an 18-byte payload. The compile and rebuild took **2.08 s / 2.08 s** on standalone and **2.91 s / 2.96 s** on ReadyOS. These runs used the IEC trap for boot and explicit source loading and detached the drive for F1 and Run.

The combined disk's cold startup at 256 KiB took **94.52 s** on standalone and **149.43 s** on ReadyOS in true-drive PAL VICE. These readings start after the launcher program loads and end at the first shell keyboard poll.

### Assembly mnemonic groups and mapped source scans

The signed assembler now indexes its opcode rows by the first letter of the mnemonic. The macro scanner reuses the current CPU or REU-backed source page while skipping a line. It returns to the ordinary page loader when the logical cursor crosses a page boundary. The archive sizes and the 256 KiB minimum stay the same.

| 500-line Assembly increment sequence, PAL | First F1 | Immediate rebuild |
| --- | ---: | ---: |
| Standalone | 2,951,697 cycles · **3.00 s** | 2,949,380 cycles · **2.99 s** |
| ReadyOS, backed | 3,768,247 cycles · **3.82 s** | 3,825,142 cycles · **3.88 s** |

The 493-instruction fixture still emits a 497-byte payload and returns `$EB`. With drive 8 detached, both launchers built, rebuilt, ran and restored the DLL after F6. ReadyOS also rebuilt after suspend and resume. Both launchers emitted the expected bytes for all 151 opcode forms. The macro fixture with a staged library took **2.06 s** on standalone and **2.89 s** on ReadyOS. The 4,803-byte macro fixture with REU-parked source took **2.68 s** on standalone, down from **3.04 s** with the same source and boot protocol.

### Assembly reachability scan

The reachability scan now skips ordinary three-letter instruction lines in code bodies using the mapped source page. When a token crosses a page or needs label, directive, or data handling, the regular scanner takes over. The encoder still validates every instruction and operand.

| 500-line Assembly increment sequence, PAL | First F1 | Immediate rebuild |
| --- | ---: | ---: |
| Standalone | 2,766,709 cycles · **2.81 s** | 2,764,219 cycles · **2.81 s** |
| ReadyOS, backed | 3,584,328 cycles · **3.64 s** | 3,641,152 cycles · **3.70 s** |

The trace shows about 194,000 fewer cycles between graph checkout and release. The full Build saves about **0.19 s** on each launcher. Both figures use the same source at 256 KiB, with drive 8 detached for the Build, Run, and F6 checks. The 497-byte payload still returns `$EB`. Both launchers also checked all 151 opcode forms, relocation through three-character labels, a rejected mnemonic, and macro source parked in REU. The smaller staged macro example took **2.07 s** on standalone and **2.89 s** on ReadyOS. These results use VICE.

### Decoded Assembly macro-control worker

The backed compiler can retrieve the Assembly macro-control worker already decoded from its boot stock. The exact PAL diskless measurements at 256 KiB save about **0.11 s** per dense Build.

| Assembly fixture and launcher | First F1 | Immediate rebuild |
| --- | ---: | ---: |
| Dense 500-line module, standalone | 2,657,387 cycles · **2.70 s** | 2,654,990 cycles · **2.69 s** |
| Dense 500-line module, ReadyOS | 3,478,544 cycles · **3.53 s** | 3,535,331 cycles · **3.59 s** |
| Small staged macro library, standalone | 1,927,127 cycles · **1.96 s** | 1,924,617 cycles · **1.95 s** |
| Small staged macro library, ReadyOS | 2,745,800 cycles · **2.79 s** | 2,802,175 cycles · **2.84 s** |

Both launchers built, rebuilt, ran, and restored the fixture DLLs with drive 8 detached. ReadyOS also resumed and built again with the drive detached. A ReadyOS session with the optional work bank reserved ran the staged macro using the packed REU seed. Flipping a byte of decoded stock after startup caused a diskless Build error before publication. Restoring the same REU byte allowed the session to build and run. Both launchers passed the 151-form opcode and parked-source fixtures.

Standalone admits 2,048 additional bytes at startup. Backed ReadyOS admits a 2,304-byte supplemental archive and its launcher PRG is 5,792 bytes smaller after omitting duplicate packed Parse and Emit bodies. Cold startup measured **98.56 s** standalone and **155.75 s** ReadyOS in true-drive PAL VICE from application startup code to the first shell keyboard poll, excluding the initial program load. Previously those readings were 94.52 s and 149.43 s.

### ReadyOS Record workspace and verification

The initial Record workspace now comes from checked decoded stock when ReadyOS has its optional compiler bank. Its checkout dropped from about 314,000 to 117,000 cycles. The later Record and signature installer still checks the full 48-page payload. Grouped checksum reads and deferred DMA to RAM under I/O cut that checkout from about 437,000 to 317,000 cycles.

| ReadyOS Build at 256 KiB, PAL | First F1 | Immediate rebuild |
| --- | ---: | ---: |
| Dense 500-line Pascal initializer | 2,390,063 cycles · **2.43 s** | 2,408,175 cycles · **2.44 s** |
| Dense 500-line Assembly module | 3,161,681 cycles · **3.21 s** | 3,218,701 cycles · **3.27 s** |
| Small Pascal arithmetic example | 1,941,166 cycles · **1.97 s** | 1,959,700 cycles · **1.99 s** |
| Small Assembly macro example | 2,428,776 cycles · **2.47 s** | 2,485,306 cycles · **2.52 s** |

The dense fixtures used true drive through boot and source loading. The smaller fixtures used VICE's IEC trap for those two steps. In both cases drive 8 was detached and IEC entry points were monitored through Build, Run, F6 restoration, and the ReadyOS resume and rebuild. Cold ReadyOS startup to the first shell poll rose to **164.56 s** in true-drive PAL VICE, excluding the initial program load. The supplemental archive adds 4,352 bytes over the previous build.

### ReadyOS hardware verification with a spare REU bank

At 512 KiB, ReadyOS can reserve a 64 KiB bank and fill it with copies of the checked Record payload, Record workspace and Array helpers during startup. Build can then compare both copies with the REU VERIFY command. This saves approximately 328,000 PAL cycles, or **0.33 s**, on the dense fixtures compared with the same disk in the 256 KiB configuration.

| ReadyOS Build at 512 KiB, PAL | First F1 | Immediate rebuild |
| --- | ---: | ---: |
| Dense 500-line Pascal initializer | 2,065,266 cycles · **2.10 s** | 2,083,751 cycles · **2.11 s** |
| Dense 500-line Assembly module | 2,837,203 cycles · **2.88 s** | 2,893,795 cycles · **2.94 s** |
| Small Pascal arithmetic example | 1,616,349 cycles · **1.64 s** | 1,634,801 cycles · **1.66 s** |
| Small Assembly macro example | 2,104,277 cycles · **2.14 s** | 2,160,584 cycles · **2.19 s** |

Both dense fixtures used true drive during startup and explicit source loading. Each benchmark detached drive 8 and monitored the IEC entry points during Build, rebuild, Run, F6 restoration, and ReadyOS resume and rebuild. The same packaged disk compiled the dense fixtures at **2.43/2.45 s** for Pascal and **3.21/3.27 s** for Assembly when available REU was 256 KiB. In the 1 MiB NTSC test, the small arithmetic and staged macro examples built in **1.59 s** and **2.07 s**. With the same disk on standalone PAL at 256 KiB, those examples built in **1.23 s** and **1.96 s**.

Cold ReadyOS startup on the emulated 1581 took **165.55 s** at 512 KiB, excluding the initial application PRG load. Startup reads the same stock archives. The temporary bootstrap occupies one more disk block and creates the extra copies from admitted REU data. These measurements use VICE.

### Assembly mapped-page copying

The decoded macro worker copies ordinary source bytes while its input and output pages are mapped. The macro reader still handles page changes, quoted characters, parameters, and generated labels. ReadyOS uses its packed REU worker with the ordinary reader when the optional compiler bank is unavailable. The Assembly graph also reads the short mnemonic directly from the mapped page.

| First Build in PAL VICE | Standalone, 256 KiB | ReadyOS, 512 KiB |
| --- | ---: | ---: |
| Dense 500-line Assembly module | 2,634,661 cycles · **2.67 s** | 2,814,879 cycles · **2.86 s** |
| Short macro expanded to 492 instructions | 4,544,175 cycles · **4.61 s** | 4,716,945 cycles · **4.79 s** |

The dense explicit-instruction case saves about 22,000 cycles per Build. The macro fixture saves about 191,000 cycles, or **0.19 s**, on both launchers. It crosses multiple expanded output pages. The test checks the complete emitted instruction sequence and runs the resulting DLL to verify `$EA`. Reproduce it with `--fixture macro-dense`.

### Decoded Assembly encoder

Standalone and backed ReadyOS admit the decoded Assembly encoder in a seven-page startup packet. Emit transfers it from REU and checks the linked seal before execution. Both launchers save about 134,000 PAL cycles, or **0.14 s**, on the tested Assembly builds.

| First F1 in PAL VICE | Standalone, 256 KiB | ReadyOS, 512 KiB |
| --- | ---: | ---: |
| Dense 500-line Assembly module | 2.67 s → **2.54 s** | 2.86 s → **2.72 s** |
| Small staged Assembly macro | 1.95 s → **1.82 s** | 2.13 s → **2.00 s** |
| Short macro expanded to 492 instructions | 4.61 s → **4.48 s** | 4.79 s → **4.65 s** |

The dense fixtures used true drive through explicit source staging. Build, immediate rebuild, Run, and F6 restoration used the detached drive and IEC entry-point checks. The ReadyOS run also exercised suspend, resume and another Build. The dense ReadyOS first Build took **2,680,526 cycles** and the rebuild took **2,737,364 cycles**. The small ReadyOS macro measured **1,967,782 cycles** on first Build and **2,024,345 cycles** on rebuild.

Startup stock grows by 1,792 bytes per launcher. On the emulated 1581, cold startup from application entry to the shell poll measured **102.76 s** on standalone and **168.78 s** on ReadyOS. The prior recorded values were **99.07 s** and **165.55 s**.

### Standalone startup expansion of the Macro worker

Standalone prewarms the main Assembly Macro worker from its existing packed REU seed. Startup uses seven additional stock pages and adds no disk reads. ReadyOS still expands the worker from REU during Build.

| Standalone PAL at 256 KiB | First F1 | Immediate rebuild |
| --- | ---: | ---: |
| Dense 500-line Assembly module | 2,372,252 cycles · **2.41 s** | 2,369,482 cycles · **2.40 s** |
| Small Assembly module with a staged macro library | 1,662,414 cycles · **1.69 s** | 1,658,925 cycles · **1.68 s** |

The first Build saves about 128,000 PAL cycles, or **0.13 s**, on each workload. The emulated 1581 cold start took **103.02 s** from application entry to the prompt. The previous standalone start took **102.76 s**. The disk was detached after explicit input staging. Build, rebuild, Run and F6 restoration completed with zero IEC activity. In a separate 256 KiB ReadyOS test with the optional work bank reserved, the staged macro built in **2.92 s** and rebuilt in **3.15 s**, also with drive 8 detached. A one-byte mutation of the decoded Macro worker triggered `ERROR $01` before object publication. Restoring the byte restored the ordinary Build and Run paths.

### Decoded bounded-string Assembly worker

Both launchers transfer the five-page decoded bounded-string worker from the boot archive and verify it under KERNAL. This saves about 80,000 PAL cycles per Assembly Build and adds one 256-byte archive page per launcher.

| PAL profile | Fixture | First F1 | Immediate rebuild |
| --- | --- | ---: | ---: |
| Standalone, 256 KiB | Dense 500-line Assembly | 2,292,365 cycles · **2.33 s** | 2,289,614 cycles · **2.32 s** |
| Standalone, 256 KiB | Small staged Assembly macro | 1,582,043 cycles · **1.61 s** | 1,579,279 cycles · **1.60 s** |
| ReadyOS, 512 KiB, backed | Dense 500-line Assembly | 2,598,566 cycles · **2.64 s** | 2,655,218 cycles · **2.69 s** |
| ReadyOS, 512 KiB, backed | Small staged Assembly macro | 1,886,089 cycles · **1.91 s** | 1,942,601 cycles · **1.97 s** |

Build, rebuild, Run, and restoration had zero IEC activity with drive 8 detached. The bounded-string fixture kept a private managed-result routine, read the fourth byte of its initialized string through an Assembly helper, and returned `$44` on both launchers. A corrupted ReadyOS worker failed with `ERROR $01` before publication. Restoring it restored Build and Run. With the optional ReadyOS work bank reserved at 256 KiB, the small staged macro took **2.84 s** on first Build and **3.07 s** on rebuild. True-drive startup took **103.77 s** on standalone and **169.55 s** on ReadyOS, excluding the initial PRG load. Each launcher added about **0.75 s** to cold startup.

### Direct Assembly encoding for ordinary instruction bodies

For an unpaged module with one parameterless scalar export and no declarations, Assembly preflight checks the existing source span for ordinary instruction lines. Eligible units can enter the common encoder without mounting the Macro and reachability workers. Both launchers check out the opcode worker as decoded bytes. The standalone archive grows by five pages. ReadyOS fits the worker into the existing app-bank REU seed.

| PAL profile | Fixture | First F1 | Immediate rebuild |
| --- | --- | ---: | ---: |
| Standalone, 256 KiB | Dense 500-line Assembly | 1,861,698 cycles · **1.89 s** | 1,862,641 cycles · **1.89 s** |
| Standalone, 256 KiB | All 151 opcode forms with raw branches | 1,827,582 cycles · **1.85 s** | 1,827,629 cycles · **1.85 s** |
| Standalone, 256 KiB | Small staged Assembly macro | 1,531,706 cycles · **1.55 s** | 1,529,856 cycles · **1.55 s** |
| ReadyOS, 512 KiB, backed | Dense 500-line Assembly | 2,037,497 cycles · **2.07 s** | 2,097,441 cycles · **2.13 s** |
| ReadyOS, 512 KiB, backed | All 151 opcode forms with raw branches | 2,002,591 cycles · **2.03 s** | 2,062,557 cycles · **2.09 s** |
| ReadyOS, 512 KiB, backed | Small staged Assembly macro | 1,836,887 cycles · **1.86 s** | 1,893,248 cycles · **1.92 s** |

The dense Assembly fixture returns `$EB`. Both opcode tests compare the complete emitted body against all 151 NMOS forms and return `$2A`. The symbolic branch variant still uses the full graph path. Each timing session monitored IEC with drive 8 detached through Build, rebuild, Run and DLL restoration. ReadyOS also resumed and rebuilt with the drive detached. When the ReadyOS work bank was reserved at 256 KiB, the dense Assembly fixture took **2.89 s** on first Build and **2.93 s** on rebuild. Cold startup after the PRG load on the emulated 1581 took **106.00 s** for standalone and **169.55 s** for ReadyOS.

### Assembly source reads in the common encoder

The encoder checks the page before checking the final byte offset. The statement and line handlers reuse their current source byte when scanning a name or skipping whitespace. This also speeds up Assembly that uses the full graph path. The startup archive sizes stayed the same.

| PAL profile | Fixture | First F1 | Immediate rebuild |
| --- | --- | ---: | ---: |
| Standalone, 256 KiB | Dense 500-line Assembly | 1,788,407 cycles · **1.82 s** | 1,789,304 cycles · **1.82 s** |
| ReadyOS, 512 KiB, backed | Dense 500-line Assembly | 1,962,990 cycles · **1.99 s** | 2,023,034 cycles · **2.05 s** |
| ReadyOS, 512 KiB, backed | All 151 opcode forms with raw branches | 1,947,681 cycles · **1.98 s** | 2,007,690 cycles · **2.04 s** |
| ReadyOS, 512 KiB, backed | All 151 opcode forms with symbolic branches | 3,066,127 cycles · **3.11 s** | 3,122,933 cycles · **3.17 s** |

The ReadyOS dense Pascal fixture measured **2.10 s** on first Build and **2.11 s** on rebuild. Reserving the ReadyOS compiler work bank at 256 KiB brought the dense Assembly result to **2.81/2.85 s**. The package was exercised with drive 8 detached and IEC entry-point monitoring. Opcode byte comparisons, parked source, macros, typed provider calls, and resume all passed in VICE.

### Pinned ReadyOS nested Record compiler

ReadyOS now checks out its nested Record compiler from boot-admitted REU stock for every Pascal and Assembly Build. Backed ReadyOS compares each row with an independent copy pinned at startup. This removes the retry through scratch REU and the per-byte CPU checks for those rows. The final packed compiler portion retains its linked check. [Stock residency and overlay swaps](phases.md#boot-time-system-stock)

| PAL profile | Fixture | First F1 | Immediate rebuild |
| --- | --- | ---: | ---: |
| Standalone, 256 KiB | Dense 500-line Pascal | 1,723,143 cycles · **1.75 s** | 1,490,792 cycles · **1.51 s** |
| Standalone, 256 KiB | Dense 500-line Assembly | 1,788,140 cycles · **1.81 s** | 1,788,888 cycles · **1.82 s** |
| ReadyOS, 512 KiB, backed | Dense 500-line Pascal | 1,985,505 cycles · **2.02 s** | 1,982,569 cycles · **2.01 s** |
| ReadyOS, 512 KiB, backed | Dense 500-line Assembly | 1,883,211 cycles · **1.91 s** | 1,921,984 cycles · **1.95 s** |
| ReadyOS, 256 KiB, stock only | Dense 500-line Assembly | 2,764,653 cycles · **2.81 s** | 2,803,386 cycles · **2.85 s** |

For the PAL timings above, boot and explicit input staging used an emulated 1581 in true-drive mode. VICE then detached drive 8 and monitored IEC throughout Build, rebuild, Run, F6 restore and ReadyOS resume. On backed ReadyOS, the first arithmetic Pascal Build took **1.56 s**, the small staged Assembly macro took **1.78 s**, and the 151-opcode comparison with symbolic branches took **3.03 s**. The dense Pascal and Assembly fixtures first built in **1.96 s** and **1.86 s** in NTSC. Corruption in either the primary or mirrored nested Record stock produced `ERROR $0C` before publication. Restoring the damaged byte restored Build and Run.

Cold startup from application entry to the prompt on the emulated 1581 took **106.08 s** on standalone and **169.79 s** on backed ReadyOS. These readings exclude the initial PRG load. The 4 KiB mirror addition is copied from REU at startup and adds zero disk reads.

### Default disk with fixed-array results

The guarded PAL replay measured the default disk with the fixed-array result stock request. It staged source first, detached drive 8, then verified Build, rebuild, Run, and F6 with zero IEC activity. ReadyOS also returned through the launcher and rebuilt with the drive detached.

| Profile | 500-line fixture | First F1 | Immediate rebuild |
| --- | --- | ---: | ---: |
| Standalone, 256 KiB | Pascal | 1,732,917 cycles · **1.76 s** | 1,500,571 cycles · **1.52 s** |
| Standalone, 256 KiB | Native Assembly | 1,796,657 cycles · **1.82 s** | 1,797,461 cycles · **1.82 s** |
| ReadyOS, 512 KiB, backed | Pascal | 1,986,525 cycles · **2.02 s** | 1,983,984 cycles · **2.01 s** |
| ReadyOS, 512 KiB, backed | Native Assembly | 1,883,262 cycles · **1.91 s** | 1,922,053 cycles · **1.95 s** |

[Build timing replay](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/tests/build_timing_vice.py) · [Fixed-array result replay](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/tests/fixed_array_results_vice.py)

### Combined ordinal preview

The mixed `STEPMIX.PAS` replay builds a checked counted loop with `Succ` in its endpoint. The same unit uses a fixed-array index, a qualified public enum call, and a Record value result selector. These timings use the combined disk with checked private ordinal references enabled. Every measured build ran with drive 8 detached and zero IEC activity. The unit returned `$3458` after Build and after F6. ReadyOS also returned through the launcher and rebuilt with the drive still detached.

| Profile | Build cycles | Emulated C64 time | DLL payload |
| --- | ---: | ---: | ---: |
| Standalone PAL, 256 KiB | 5,759,480 | 5.85 s | 447 B |
| ReadyOS PAL, 256 KiB | 7,699,452 | 7.81 s | 443 B |
| ReadyOS NTSC, 512 KiB | 7,012,913 | 6.86 s | 443 B |

[Fixture and stopwatch](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/tests/ordinal_steps_vice.py) · [Build the combined preview](../build.md#build-checked-private-ordinal-references)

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
python3 tests/build_timing_vice.py --disk build/release/runtimepascal.d81 \
  --profile standalone --reu-kib 256 --standard pal --require-diskless --detach-disk --verify-reload
python3 tests/build_timing_vice.py --disk build/release/runtimepascal.d81 \
  --profile backed --reu-kib 512 --standard pal --require-diskless --detach-disk --verify-reload
python3 tests/call_timing_vice.py build/release --profile standalone --reu-kib 256 --standard both
```

The scripts verify the return values and print the fixture configuration, cycle counts and converted times as JSON. Pass `--fixture near-cap` for the 464-entry Pascal variant or `--fixture arithmetic` for the word update example. Pass `--fixture opcode-forms` to compare the emitted bytes for all 151 documented NMOS instruction forms. Pass `--fixture plain-opcodes` to repeat that check using raw branch displacements so the ordinary-instruction shortcut can apply. Use `--fixture macro-pages` to compile a macro unit with source parked in REU and comments crossing source pages. Use `--profile backed` for a diskless ReadyOS build. The `bankless` benchmark profile at 128 KiB applies to the earlier published disk. [Build benchmark source](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/tests/build_timing_vice.py) · [Call benchmark source](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/tests/call_timing_vice.py)

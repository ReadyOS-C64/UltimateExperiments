# Runtime Pascal reference

Use this section to look up a source form, shell command, runtime service, or diagnostic. The examples assume the signed Runtime Pascal distribution for the C64. Features identified as signed extensions require that distribution. Keep its compiler companions with the boot program on the working disk.

| Looking for | Open |
| --- | --- |
| Unit structure, expressions, declarations, control flow, functions and calls | [Pascal language](pascal.md) |
| Declaration order, keywords, punctuation and Assembly directive names | [Source syntax at a glance](syntax.md) |
| Choose a declared type, a parameter mode or a result shape | [Type and call forms](types-and-calls.md) |
| Arrays, strings, Records, pointers, and ownership | [Pascal data types](data.md) |
| Instructions, relocation, macros, typed calls and Assembly references | [Native Assembly](assembly.md) |
| The encoded opcode byte, operand width, and legal modes for each mnemonic | [NMOS 6502 instruction set](instruction-set.md) |
| Keyboard commands, Edit and Run handoffs, source and DLL files, troubleshooting | [Editor, shell, and status codes](editor.md) |
| Reproduce a named export, source lookup, local call cycle, or DLL load failure | [Diagnostic labs](diagnostic-labs.md) |
| Diagnose a capacity problem during source load, Build, or Run | [Build, publication, and Run limits](limits.md) |
| Heap, per-unit buffers, counters, and runtime errors | [Runtime providers](providers.md) |
| Source filenames, build orders, and outcomes by feature | [Example finder](examples.md) |
| Look up a source by filename, unit name, or disk availability | [Example files by name](example-files.md) |
| An example that starts with an empty session | [Tutorial](../tutorial/README.md) |
| A language feature's contract, example, and checks | [Verification by feature](../verification.md) |
| CPU and REU phases, object backing, and call frames | [Architecture and ABI](../architecture/README.md) |

## Three rules worth keeping nearby

1. **Build registers a unit.** Load source with F2, then F1 compiles and publishes a candidate. Build its dependencies first. A registered provider can stay in REU between builds and still supply signatures.
2. **Run starts from a selection.** F8 changes the selected unit. F3 invokes its first export if that export takes no arguments. Ctrl-F in the shell lets you choose a supported scalar entry by name. F6 releases linked execution pages. Run can restore the graph from REU, including the providers it needs.
3. **An interface is a DLL contract.** A compatible rebuild leaves existing callers usable. Keep their exported signatures and ordering stable. Successful replacement initializes the replaced unit's declared state. A failed Build leaves the previously published unit available.

## Core sizes for a signed session

| Resource | Limit |
| --- | --- |
| Identifier | 1–8 characters, beginning with a letter |
| Registered user DLLs | 8 |
| Routine body declarations | 8 per unit, including public definitions |
| Export table | 4 entries per DLL. Public state getters and setters also use export entries |
| Source-level arguments | 3 per routine. Aggregates can occupy multiple physical words |
| Distinct live imports | 13 per unit. Published helper calls can contribute imports |
| Owned variable IDs | 8 per unit. Some control-flow constructs use hidden slots |
| Named type and constant entries | 16 shared entries |
| Source buffer with compiler REU backing | Up to 5,375 text bytes |
| Bankless ReadyOS source buffer | Up to 2,303 text bytes |
| Parse tables | Up to 176 expression terms and 160 statement records per routine with compiler backing. Bankless ReadyOS shares the limits across the unit |
| Canonical DLL payload | Up to 511 bytes across code, scratch and aggregate initializer data |

CPU execution space and REU object backing have separate limits. A source file can fit easily and still compile beyond the payload budget. A sparse, compact second object page uses less cache storage than a full extension. [Editor capacity and recovery](editor.md#diagnostics) · [DLL publication and data lifetimes](pascal.md#publication-and-lifetimes)

## Check the package before choosing a lab

| If you see this | Go here |
| --- | --- |
| F1 makes the drive work during a rebuild, or the shell takes a long time to first appear | [Identify the disk edition and its startup behavior](../tutorial/01-editor.md#choose-the-instructions-for-your-disk) |
| An Assembly lab stops during relocation or dispatch on the downloadable demo | [Choose the working Assembly lab for your launcher](../tutorial/08-assembly-tools.md#pick-the-lab-for-your-launcher) |
| A managed result call fails in native Assembly | [Compare the tested formatter and Record call paths](assembly.md#managed-results-on-the-demo-disks) |
| A frame-local counted loop returns a different result on standalone | [Read the counted-loop compatibility note](pascal.md#statements-and-flow) |
| An Assembly projection fixture uses a child Record address | [Read the observed results for the disk's typed-reference fixtures](disk-examples.md#what-runs-on-the-module-session-disk) |
| A Fetch or Stash fails, or you want to identify which DLL owns a Buffer | [Check the Heap range and Buffer owner](providers.md#check-a-bulk-transfers-two-ranges) |

## Check the handbook against the package

From the Runtime Pascal project directory, `python3 tools/audit_handbook.py` checks the Pascal words, Assembly directives and opcode bytes, provider entries, shell shortcuts, status codes, and example filenames against the source and packaged disk. The [listing replay](../build.md#compile-the-handbooks-listings) compiles the complete units printed in the book and checks their behavior in VICE. The [report replay](../tutorial/12-report-handoff.md#find-the-first-bad-edge) covers the longer project, including the saved dependency tree.

# Runtime Pascal reference

Use this section to look up a source form, shell command, runtime service, or diagnostic. The examples assume the signed Runtime Pascal distribution for the C64. Features identified as signed extensions require that distribution. Keep its compiler companions with the boot program on the working disk.

| Looking for | Open |
| --- | --- |
| Unit structure, expressions, declarations, control flow, functions and calls | [Pascal language](pascal.md) |
| Arrays, strings, Records, pointers, and ownership | [Pascal data types](data.md) |
| Instructions, relocation, macros, typed calls and Assembly references | [Native Assembly](assembly.md) |
| Keyboard commands, Edit and Run handoffs, source and DLL files, troubleshooting | [Editor, shell, and status codes](editor.md) |
| Heap, per-unit buffers, counters, and runtime errors | [Runtime providers](providers.md) |
| An example that starts with an empty session | [Tutorial](../tutorial/README.md) |
| CPU and REU phases, object backing, and call frames | [Architecture and ABI](../architecture/README.md) |

## Three rules worth keeping nearby

1. **Build registers a unit.** Load source with F2, then F1 compiles and publishes a candidate. Build its dependencies first. A registered provider can stay in REU between builds and still supply signatures.
2. **Run starts from a selection.** F8 changes the selected unit. F3 invokes its first parameterless export, and Ctrl-F in the shell names a scalar export. F6 releases linked execution pages. Run can restore the graph from REU, including the providers it needs.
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

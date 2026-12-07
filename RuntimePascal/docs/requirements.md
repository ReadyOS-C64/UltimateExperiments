# Runtime Pascal requirements

[Project overview](../README.md) · [Overlay architecture](architecture/phases.md)

## No code loads from disk after startup

**RP-OVL-01 is a release requirement.** Runtime Pascal must load and validate every required system-code asset before it reports ready. The ready prompt marks the end of startup. Both standalone and ReadyOS must then retrieve all system code from resident CPU RAM or REU. This covers the editor, Pascal compiler, native assembler, helper workers, linker, runtime provider slices and every recovery copy required after a workspace loan.

- The first Build, immediate rebuild, and any later Build must complete without disk access. A cold compiler phase, a feature's first use, evicted CPU pages, changed source, and a compiler error must all obey the same rule.
- A Run, phase change, DLL activation or restoration from REU, and ReadyOS suspend and resume must never read system code from disk. The ReadyOS cache must survive resume or be reconstructed from already-owned memory.
- A required system-code packet that is missing, unsupported, or fails validation must give a clear diagnostic. A command must never recover by fetching it from disk after startup.
- Explicit user disk commands may load or save source text and user DLLs. Any external Assembly macro source needed for Build must be in memory before F1 starts. Running a parked DLL uses its in-session canonical object. Loading a user's requested DLL from a named file remains an explicit disk operation.
- The diskless release requires a 256 KiB or larger REU. Standalone reserves bank 2 for system stock. ReadyOS needs one free app-owned bank for system stock in addition to its snapshot bank. Profiles with auxiliary compiler stock reserve another bank, bank 3 on standalone or another free app-owned bank on ReadyOS. Publication, live state, cached DLLs and compiler overlay backing have separate ownership and must survive the documented phase changes.
- The backed ReadyOS timing profile uses 512 KiB with free banks for both compiler work and an independently verified stock mirror. The stock-only fallback must still support diskless Build and Run when those banks are unavailable.

### Acceptance

- Boot each supported standalone and ReadyOS profile from a fresh disk and verify that its first prompt follows successful preload and validation.
- Stage source and macro inputs, detach the disk, and exercise Build, failed Build, rebuild, Run, F6 restore and editor round trips. Monitor the actual IEC entry points in VICE throughout those commands, including any automatic recovery path.
- Exercise every stock loader with representative Pascal and native Assembly features, including typed calls, Records, strings, arrays, pointers, ordinal types, macros and provider activation. Verify language behavior and object compatibility after the diskless change.
- Suspend and resume ReadyOS after using compiler and runtime overlays, then repeat Build and Run without reading system code. Verify that source, live DLLs and mutable state survive.
- Inject malformed preload input and invalidated or damaged REU stock. Verify a diagnostic or repair from an already-admitted memory copy. Keep error paths free of post-startup disk fallback.
- Report PAL C64 Build cycles and elapsed time for the existing 500-line Pascal and Assembly fixtures, with source loading and startup reported separately. Aim for roughly two seconds for small modules. A benchmark pass requires zero IEC activity even if its timing meets the target.

The timing record includes the published baseline and drive-detached measurements of the diskless source build. [Build timings](architecture/timing.md)

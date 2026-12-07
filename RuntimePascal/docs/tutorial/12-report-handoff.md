# 12. Reopen the report on a fresh machine

[Previous chapter](11-report-snapshot.md) · [Workshop map](README.md) · [Next chapter](13-report-record.md)

You now have eight published DLLs, an edited grid cell, and a captured report. Prepare a disk someone else can open at `REPORT.RPD`. This chapter distinguishes portable compiled code, the initial state it contains, and the readings that exist only in the session. It also gives you a quick method for finding a broken dependency one branch at a time.

## Write down the live checkpoints

With `Report` selected, compare these values before writing any DLL file.

| Probe | In your live session | Why |
| --- | --- | --- |
| F3 for `Value` | `$202E` | The grid's second value was changed to `$0003`. |
| Ctrl-F `TAG` | `$0449` | The revised formatter produced `G:HI`. |
| Ctrl-F `SAVED`, then `0` | `$2055` | The last capture was taken before the grid change. |
| Ctrl-F `SAVED`, then `1` | `$0449` | The label code was copied with that captured number. |

If you see `$2055` for the live reading and `$0000` for the saved one, you are in a session where the initializers are still in effect. Run `Report.Save` and then `ViewGrid.Change` to recreate the live checkpoints.

## Save each compiled unit once

Use the writable workshop disk prepared in chapter 10. At the shell, use F8 to select one of the units below and confirm the `UNIT` name on screen. Press Ctrl-O, type the filename from the same row, and press Return. Wait for `DLL SAVED` before selecting the next unit. Repeat for each of the eight units. `SAVE` from the previous chapter is a program export that captures data. Ctrl-O is the Runtime Pascal command that writes a compiled file.

| Published unit | File to enter at the `NAME` prompt | Source revision to keep for rebuilding |
| --- | --- | --- |
| `Grid` | `GRID.RPD` | `GRID2.PAS` |
| `RowRead` | `ROWREAD.RPD` | `ROWREAD.PAS` |
| `ViewGrid` | `VIEWGRID.RPD` | `VIEWGRID.PAS` |
| `Native` | `NATIVE.RPD` | `NATIVE.PAS` |
| `AsmUse` | `ASMUSE.RPD` | `ASMUSE.PAS` |
| `Session` | `SESSION.RPD` | `SESSION2.PAS` |
| `TagFmt` | `TAGFMT.RPD` | `TAGFMT2.PAS` |
| `Report` | `REPORT.RPD` | `REPORT2.PAS` |

Save order is flexible because each publication is already in memory. Dependency filenames matter at load time. `Report` imports `TagFmt` by unit name, so the dependency loader asks for `TAGFMT.RPD` even though the successful source was `TAGFMT2.PAS`. The filename of the root can differ because you enter it in the load prompt.

Keep a working-copy disk for the source edits and tests. The handoff copy needs the matching signed boot package and the eight compiled `.RPD` files. A source handoff also keeps the revisions in the rightmost column, with the order from chapter 10. Record which revision of `Grid`, `Session`, `TagFmt`, and `Report` produced the intended results. A new filename by itself says little about an interface or initializer.

## Start with an empty library

Reset back to BASIC and boot `RPSTAND` or `PREBOOT` again from the workshop disk. In ReadyOS the launcher return key preserves the current session. A full boot is needed for this chapter's cold test. Press Ctrl-W and confirm the library has no selections. Then press **Ctrl-L**, enter **`REPORT.RPD`**, and wait for **`DLL LOADED`** and **`UNIT REPORT`**.

```text
REPORT
├── TAGFMT
└── SESSION
    ├── VIEWGRID
    │   ├── ROWREAD
    │   └── GRID
    └── ASMUSE
        └── NATIVE
```

Ctrl-W lists eight units. Press F3. You should see `$2055`. The report is using the `Grid` initializer `$2000 + $002A`, plus `$002B` from `AsmUse`. `TAG` still returns `$0449`. `SAVED` with `0` or `1` returns `$0000`. The compiled file contained the declaration and initializer for the archive, so a new publication starts it empty.

If you try Ctrl-I on the same root in an empty library, it reads that one file and expects its imports to be registered. It can report `$04` and a named import. Use Ctrl-L for the dependency walk. Both commands open a `NAME` prompt. Check the shortcut first if the root file is present and you see `UNIT NOT LOADED`.

## Find the first bad edge

Finish the saves and detach the image before copying it on your host. Use `c1541` to remove `TAGFMT.RPD` from a separate test copy. Boot the copy and use Ctrl-L on `REPORT.RPD`. Expect `ERROR $0C` and `FILE TAGFMT.RPD`. Ctrl-W still shows the empty library. Even if `TAGFMT2.PAS` is present, this command follows compiled object dependencies. Use the full working image to verify you can open `REPORT.RPD` again.

For the reverse test, copy the working disk and remove the report project sources from the copy. Keep its boot files, compiler companions and compiled objects. Cold-load `REPORT.RPD` and check for `$2055` and `$0449`. This proves that the object closure contains the built project. The verification script repeats this test without the sources.

If loading succeeds but a result differs, use the graph to isolate the calculation. Select the following units in the cold session and run their parameterless first exports.

| Unit to select | Expected F3 result | Check next if it differs |
| --- | --- | --- |
| `Native` | `$2A` | Check the source revision of the native immediate or its saved object. |
| `AsmUse` | `$2B` | Check `Native` and the one-byte addition in `AsmUse`. |
| `ViewGrid` | `$202A` | Check the two selected cells and their values after initialization. |
| `Session` | `$2055` | Check `ViewGrid` and `AsmUse` separately. |
| `Report` | `$2055` | Check `Session` first, then `TAG` for the formatter path. |

Use the [editor and diagnostics reference](../reference/editor.md#diagnostics) when the shell gives a file, source offset, or typed import error. The [architecture guide for canonical objects](../architecture/objects.md) explains why the same `.RPD` can be linked at a different CPU address on a fresh machine.

From a host checkout that has built the [signed release](../build.md#rebuild-the-signed-disk), run the replay below from the Runtime Pascal project directory. It uses the D81 and monitor symbols from that build. Pass `--profile standalone --standard pal` to run a single starting configuration, or `--profile backed --reu-kib 256` to cover ReadyOS with a work bank at 256 KiB. The replay adds the chapter sources to a temporary copy, builds and tests the report, saves it, removes the report sources from that copy, and exercises the cold load. With the original matching disk and symbols, the default also replays the original 128 KiB ReadyOS configuration.

```sh
python3 tests/workshop_vice.py build/release
```

## Describe the state you want to transport

The three working states you made are useful for different handoffs.

| What you want the next reader to receive | What to give them |
| --- | --- |
| A report they can rebuild and change | The source revisions, compatible boot package, and build order. |
| A report they can open and run right away | The eight compiled DLL files and matching boot package. |
| The particular captured number from your session | Record the two `SAVED` words alongside the disk or apply them through the [compact preset in chapter 15](15-report-preset.md). |

Run `SAVE` on the cold report and then `SAVED` with `0`. It now returns `$2055`. Use `ViewGrid.Change` again and verify the live value drops to `$202E` while the new snapshot still returns `$2055`. This repeats the essential behavior without access to the original live session.

[Next chapter · Return a complete reading](13-report-record.md)

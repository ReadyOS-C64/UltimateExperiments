# 10. Give the grid report a status label

[Previous chapter](09-capstone.md) · [Workshop map](README.md) · [Next chapter](11-report-snapshot.md)

`Session` already combines a reading from `ViewGrid` with the contribution from `AsmUse`. Someone reviewing the number also wants to know if it reached `$2000`. Add a text formatter and a report unit. Keep the numeric result available so you can compare the two exports at each step. By the end, all eight slots will be in use and you will have replaced two libraries while the report that calls them stays published.

## Prepare one workshop disk

For the results in this chapter, start from a fresh signed session and the original `GRID.PAS` and `NATIVE.PAS`. Use a writable copy of the [module session disk](../../releases/module-session.d81). The grid, its readers and the native provider are already there. Add the seven short sources below. Chapter 1 explains how to transfer them as SEQ files. Prepare the disk once and keep it for the remaining report chapters.

| File | When you use it |
| --- | --- |
| [SESSION.PAS](../../examples/session.pas) | Combine the two parts of the reading already developed in chapter 9. |
| [TAGFMT.PAS](../../examples/tagfmt.pas) | Build the first formatter. |
| [REPORT.PAS](../../examples/report.pas) | Publish the two report exports. |
| [TAGFMT2.PAS](../../examples/tagfmt2.pas) | Update the wording while preserving the call signature. |
| [TAGBAD.PAS](../../examples/tagbad.pas) | Try a formatter with an incompatible return capacity. |
| [SESSION2.PAS](../../examples/session2.pas) | Add a snapshot to the session in chapter 11. |
| [REPORT2.PAS](../../examples/report2.pas) | Add console commands to capture and inspect it. |

With the project directory open on your host, this makes a fresh working image under `build/`. If it already exists, the commands skip the copy and source transfer. Choose a fresh filename to start over.

```sh
mkdir -p build
if test ! -e build/workshop.d81; then
    cp releases/module-session.d81 build/workshop.d81
    for source in session tagfmt report tagfmt2 tagbad session2 report2; do
        c1541 -attach build/workshop.d81 \
            -write "examples/$source.pas" "$source.pas,s"
    done
fi
```

Mount the working image as drive 8 and boot Runtime Pascal. Build `GRID.PAS`, `ROWREAD.PAS`, `VIEWGRID.PAS`, `NATIVE.PAS`, `ASMUSE.PAS`, and `SESSION.PAS` in that order. F3 on `Session` should give `$1255`. Then build `TAGFMT.PAS` and `REPORT.PAS`. F3 still gives `$1255`, now from `Report.Value`. Press Ctrl-W and count eight registered DLLs. The demo disk contains the earlier `CHECKD.RPD` fixtures, so loading that graph as well would fill slots needed here.

## Keep the formatter call small

The formatter takes a bounded prefix and the numeric total. It returns a bounded string with the appropriate suffix. The threshold belongs to the formatter and can be revised independently of the units that compute the number.

```pascal
function Make(Prefix: string[8]; Total: word): string[8];
begin
  if Total >= $2000 then Exit(Prefix + Raised);
  Exit(Prefix + Normal)
end;
```

`Raised` and `Normal` are named string constants, `':HIGH'` and `':OK'`. The colon is part of the label. The report passes the single character `'G'` in a string argument position. The signed compiler treats it as one character of a bounded value. A string argument passed by value gives the formatter a copy with its own capacity, and `Exit` delivers a bounded result to the caller. The caller stays free to decide where to keep it.

The formatter declares capacity eight. `G:HIGH` uses six characters and `G:OK` uses four. A five-character prefix plus `':HIGH'` would need ten characters. An oversized result raises the checked range error `$16` at runtime. If your program accepts arbitrary prefixes, check the length or reserve a consistent larger capacity in the interface before compiling its callers.

The eight-byte capacity is part of the public signature. The current length varies at runtime. A result of length four and a result of length six both satisfy `string[8]`. Adding a character to the current output and changing the published capacity are different operations with different consequences for an existing caller.

## Inspect text on the 40-column shell

The shell displays scalar results in hex. `Report.Tag` lets you inspect a string result by packing the length into the high byte and the last character into the low byte. The actual `Ticket` is one local string in the activation of `Tag`.

```pascal
Ticket := TagFmt.Make('G', Session.Value());
Exit(Length(Ticket) * 256 + Ticket[Length(Ticket)])
```

Use Ctrl-F at the shell, enter `TAG` and press Return. `TAG` takes no arguments. `$044B` means four characters and a final `K`, the character we expect in `G:OK`. F3 continues to call `Value`, the first export listed in the interface. Use the order `F3`, `Ctrl-F TAG`, `F3` to check that a named export runs once without changing the default.

All labels built by this provider have a suffix, so the final index is at least one. Pascal string indices begin at one. For a formatter that might return an empty string, put a guard before indexing. The code below lets a zero result stand for an empty label.

```pascal
if Length(Ticket) = 0 then Exit(0);
Exit(Length(Ticket) * 256 + Ticket[Length(Ticket)])
```

Read the number as two separate checks. If the high byte is correct but the last character differs, inspect the selected suffix or the last index. If the numeric reading itself is wrong, press F3 and trace `Session` before checking the formatter. `Tag` includes the return from both subsystems, so it is a poor first test for a failing grid provider.

The same word result gives a native Assembly caller something it can inspect through A and X. Keep the bounded-string call in Pascal for this example. See the [Assembly result compatibility notes](../reference/assembly.md#managed-results-on-the-demo-disks) for the observed error on the direct native call to this formatter.

## Watch two replacements reach the same report

1. Build `GRID2.PAS`. It declares `unit Grid`, so Build replaces the existing grid. Press F8 until `UNIT REPORT` appears. F3 should now give `$2055`, and `Ctrl-F TAG` should give `$0648`, which reads as six and `H`. The reading crossed the threshold and the original formatter chose `G:HIGH`.
2. Build `TAGFMT2.PAS`. It declares `unit TagFmt` and keeps both argument types and the result capacity. Select `Report` again. F3 gives `$2055`. `TAG` gives `$0449`, four and `I`, for the revised label `G:HI`. The same report code used the updated formatter.
3. Load `TAGBAD.PAS` and build it from the shell. The candidate changes the result capacity to `string[7]`. The actual six-character or shorter outputs would fit either capacity, but a caller carries the published shape in its import. Expect `ERROR $04`. Press F8 if needed to select `Report`, then run `TAG` again for `$0449`.

Press F6 and run both report exports again. The expected values are still `$2055` and `$0449`. An F6 release drops the linked CPU images. The runtime can provision them again from the eight registered canonical objects in REU. The earlier source-based Build was a separate operation.

## Trace the call and plan one change

```text
Report.Value ──────────► Session.Value ──► ViewGrid and AsmUse
Report.Tag ────────────► Session.Value
           └───────────► TagFmt.Make ────► bounded Ticket in Report.Tag
```

For a new code, make a copy of `REPORT.PAS` under another filename and change `'G'` to `'GRID'`. With the revised formatter, `GRID:HI` has seven characters and ends in `I`. Build and expect `$0749`. Then build the supplied `REPORT.PAS` to restore `$0449` before chapter 11. Either file declares `unit Report`, so both replace the same slot.

For an exercise in capacity, use `'LONGER'` with the revised formatter and current `$2055` total. That label needs nine characters. The signed Build accepts the typed call; `TAG` reports `$16` when the formatter constructs the return. `Value` remains callable as a separate export. Restore `REPORT.PAS` after the test. Use the [bounded string reference](../reference/data.md#bounded-strings) for the rules on capacities, indices, equality, and borrowing an existing string for direct mutation.

Leave the current `Report`, revised `TagFmt`, and replacement `Grid` registered. The next chapter uses the same reading and label when it captures a snapshot.

[Next chapter](11-report-snapshot.md)

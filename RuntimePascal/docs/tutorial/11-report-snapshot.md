# 11. Keep a snapshot of the grid report

[Previous chapter](10-report-label.md) · [Workshop map](README.md) · [Next chapter](12-report-handoff.md)

The report from chapter 10 can show the current total and label. Now give it a way to capture the reading so a later change to the grid can be compared with it. Follow the data from the Pascal and Assembly calls into a record in `Session`, then check what happens when the report runs again, releases code, or returns through the ReadyOS launcher.

Start at the end of chapter 10. F3 on `Report` gives `$2055`, and `Ctrl-F TAG` gives `$0449`. Those checkpoints identify the replacement grid, the original Native provider, and the revised label formatter. If you resumed from another session, confirm both results before saving a reading.

## Reserve space for two readings

Build [SESSION2.PAS](../../examples/session2.pas) first. It still declares `unit Session`. It keeps `Value` as its first export and adds `Remember` and `Recall`. The original `Report` can still call `Value`. Then build [REPORT2.PAS](../../examples/report2.pas). It preserves the original `Value` and `Tag` entries and appends the `Save` procedure and `Saved` function. Press Ctrl-W and confirm that eight DLLs are still registered. The declared unit names select the two slots to replace.

```pascal
type Reading = record
  Total, TagCode: word
end;
var Draft, Archive: Reading;
```

`Session.Draft` is the working record. `Session.Archive` holds the most recent sample received by `Remember`. Each instance has two bytes for its total and two for the label code used by `Tag` in chapter 10. Both fields begin at zero. The two declarations use the same nominal type and get separate storage.

The formatter still returns a string. `TagFor` keeps that text in a local and converts it to a code before returning. The archive stores the two pieces of information the console displays for a label, its length and final character. A whole-record copy moves the number and the code together. If you later need to reproduce the full label, choose storage that retains every character.

The records belong to `Session`, so the archive lives across calls and follows that publication. If you moved an instance to a routine-local declaration, each call would get fresh storage. That suits a scratch value used only in one call. Keeping the archive in `Session` also gives `Report` room for its bounded string conversion within the per-DLL payload limit.

## Sample the grid once

`Report.Save` reads `Session.Value()` into a local word, formats that value, and sends both words to `Session.Remember`. The formatter receives the same number that reaches the archive. This makes the pair consistent even when reading a live value has side effects.

```pascal
Total := Session.Value();
Session.Remember(Total, TagFor(Total))
```

`Report.Tag` calls the same `TagFor` routine for a current display. Inside `Session`, `Remember` copies the pair into the archive. A routine receiving a compatible `^Reading` could operate on the original record. Copying that pointer would keep both handles aimed at the same owner. A whole-record value copy gives the archive its own values.

```pascal
Draft.Total := Total;
Draft.TagCode := TagCode;
Archive := Draft;
Draft.Total := 0
```

`Draft.Total := 0` demonstrates the two records have independent storage. In an actual report you could reuse the draft for the next reading. `Saved` takes one word, which the shell can construct from a hex argument. Enter `0` for the archived total or `1` for the archived label code. This lets a single named export expose both fields and keeps the interface within four export entries.

## Observe a saved value through a live change

Do the steps in order. `SAVE` and `SAVED` are names to enter after pressing Ctrl-F at the shell. Each name ends with Return. In the table, the `0` or `1` after `SAVED` is what to enter at the separate `ARG HEX` prompt, followed by Return.

| Step | What to press | Expect |
| --- | --- | --- |
| 1 | With `Report` selected, `Ctrl-F SAVED`, then `0` | `$0000` from the initialized archive. |
| 2 | `Ctrl-F SAVE` | `PROCEDURE COMPLETE`. The archive now holds the current report. |
| 3 | `Ctrl-F SAVED`, then `0`. Repeat with `1`. | `$2055` for the total and `$0449` for its label. |
| 4 | F8 until `UNIT VIEWGRID`, then `Ctrl-F CHANGE` | `PROCEDURE COMPLETE`. `Grid.Cells[129]` is now `$0003`. |
| 5 | F8 until `UNIT REPORT`, then F3 | `$202E`, the new reading. |
| 6 | `Ctrl-F TAG`, then `Ctrl-F SAVED` with `0` | `$0449` for the current label and `$2055` for the captured number. |

Work out the two totals before continuing. The captured grid contribution was `$2000 + $002A`. `AsmUse` adds `$002B` to that result. After `Change`, the grid contribution is `$2000 + $0003`. The Assembly contribution stays `$002B`, giving `$202E`. Both totals are in the high band, so the revised label stays `G:HI`. Two readings can have different numbers and share a label.

If the archive comes back zero after step 5, check which DLL is selected and whether `SAVE` completed. If the live result still gives `$2055`, run `Change` on `ViewGrid` and watch its status before changing the selection. Ctrl-W shows the selection with `>`.

## Check which operations keep the snapshot

Press F6 in the shell. Ctrl-W still lists the registered names. F3 should report `$202E` after the required DLLs are restored. Use `Ctrl-F SAVED` with `0` and expect `$2055`. The snapshot is data owned by the registered `Session`, so it survives this change in code residency along with the grid's change.

In ReadyOS, press Ctrl-B from the shell, then enter Runtime Pascal again from the launcher. Wait for `RUNTIME PASCAL RESUMED` and run `SAVED` with `0` and `Report` selected. The same session still has the archive. In standalone, F7 returns to BASIC. Booting the app again starts a fresh session, so reserve that step for chapter 12 after you have saved the DLLs.

Build `REPORT2.PAS` again, then run `SAVED` with `0`. The archived total still reads `$2055` because the report asks `Session` for it. Now build `SESSION2.PAS` again and switch back to `Report`. `SAVED` with `0` returns `$0000` because `Session` has a new instance of the archive. F3 still reads `$202E` from the separately owned grid. Use this comparison when diagnosing a real session. Which declaration owns the value that changed, and which unit did you actually replace?

To restore the archive to the state used in the next chapter after trying that last exercise, build `GRID2.PAS` again, select `Report`, run `SAVE`, and then run `ViewGrid.Change` as above. Verify F3 gives `$202E` and `SAVED` with `0` gives `$2055` before saving the DLLs.

## Extend the snapshot deliberately

An initial total of zero is a useful empty marker here because the demonstration always captures nonzero totals. If zero is meaningful in your application, add a `Valid: byte` field to `Reading`. Set it to `1` in `Draft` before copying the record and look at it before using the total. Extend `Session.Recall` to return the flag as a word for selector `2`. `Report.Saved` already forwards the selector. Using that entry saves an export slot because `Report` uses all four.

To store several readings, the same record can be the element type of a fixed array. Use an inclusive range for familiar record numbers and an unsigned index appropriate for the chosen range. [ROWSEED.PAS](../../examples/rowseed.pas) shows positional row initializers and empty rows. [ROWCOPY.PAS](../../examples/rowcopy.pas) shows a whole-row copy and how to make index evaluation order visible. Start with two rows and one `Reading` layout, then check the aggregate arena and emitted payload before making the archive larger.

Keep the live session open for chapter 12. The next lab saves the compiled report and opens it from a clean boot to find out which of these values live in the files.

[Next chapter](12-report-handoff.md)

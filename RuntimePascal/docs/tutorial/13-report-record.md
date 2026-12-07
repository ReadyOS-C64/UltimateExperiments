# 13. Return a complete reading to another DLL

[Previous chapter](12-report-handoff.md) · [Workshop map](README.md) · [Next chapter](14-report-assembly.md)

The report already exposes two numbers through `SAVED`, one selected field at a time. A reader that uses both fields can ask for the whole reading in one call. Publish `Session.Reading` as a named type, return a copy through `Capture`, and inspect it in a separate DLL. You will check that modifying either a returned Record or a by-value parameter has its own storage.

## Prepare the existing workshop disk

Keep the eight compiled files from chapter 12. With the image detached, add [SESSION3.PAS](../../examples/session3.pas), [INSPECT.PAS](../../examples/inspect.pas), and [INSPECT2.PAS](../../examples/inspect2.pas) as SEQ files. Follow the [source transfer instructions](01-editor.md#transfer-a-source-file-from-your-host). Boot the workshop disk, then use **Ctrl-L** on `REPORT.RPD` to restore the eight DLLs if you are starting cold.

The expected checkpoints use `GRID2.PAS` and the original `NATIVE.PAS`, with the grid freshly initialized. F3 on `Report` should read `$2055`, and `Ctrl-F TAG` should read `$0449`. If a previous exercise changed the live grid, build `GRID2.PAS` again and use F8 to select `Report` before checking.

## Append a result to the provider

Build `SESSION3.PAS`. The `Reading` type moves into the interface and `Capture` follows the original three entrypoints.

```pascal
type Reading = record
  Total, TagCode: word
end;
function Value: word;
procedure Remember(Total, TagCode: word);
function Recall(Which: word): word;
function Capture: Reading;
```

`Report` was built against `Value`, `Remember`, and `Recall`. Those gates keep their types and positions. At this point the old report can still run, and a new caller can use `Capture`. The archive belongs to the replaced `Session`, so its new initial value is zero. For a visible sample, select `Report` and use Ctrl-F `SAVE` to capture the current reading and tag. Check `Ctrl-F SAVED`, then enter `0` at the argument prompt for `$2055`. Enter `1` on a second call for `$0449`.

The new routine returns the whole stored value.

```pascal
function Capture: Reading;
begin
  Exit(Archive)
end;
```

`Archive` is a `Reading` owned by `Session`. `Exit(Archive)` copies the value into the caller's result storage. A checked pointer result would have a `^Reading` signature and a lifetime tied to the owner. Here a reader can copy, examine, or adjust the value without changing the archived reading.

## Give the reader a library slot

`Ctrl-W` should show eight DLLs. Select `Report` with F8, press **Ctrl-U**, and wait for `DLL UNLOADED`. This frees the presentation slot while `Session` and its archive remain registered. You can reopen `REPORT.RPD` later in the chapter.

A separate inspection DLL also gives this work its own payload budget. A workshop variant that combined the existing string formatter code and the new Record receiver in one `Report` DLL reached `$03` on the published compiler. Short source and small data shapes can still generate substantial call and copy code. Putting the inspection in its own slot lets you test it without combining those paths in one object.

Build `INSPECT.PAS`. Its implementation names the published type and declares the receiver.

```pascal
type Reading = Session.Reading;
var Copy: Reading;
```

That declaration gives `Copy` the nominal identity of `Session.Reading`. `Copy := Session.Capture()` therefore has a matching Record at both ends. The ordinary scalar probes in `Inspect` make each part visible from the shell.

| Keys | Result | Meaning |
| --- | --- | --- |
| F3 | `$2055` | `Value` calls `Read(0)`, reads the copied total, and returns it. |
| Ctrl-F `READ`, then `1` | `$0449` | The copied tag code is still four characters ending in `I`. |
| Ctrl-F `READ`, then `2` | `$2056` | The reader increments its own copy and returns that value. |
| F3 again | `$2055` | A new call to `Capture` returns the archived total. |

Select `Session` with F8 and run `Ctrl-F RECALL` with argument `0` if you want to inspect the original directly. It still reads `$2055`. The value received by `Inspect` was independent. Select `Inspect` again before continuing.

## Pass the copy by value again

Build `INSPECT2.PAS`. It keeps the same `Inspect` interface and changes how the trial adjustment works. `Read(2)` passes its `Copy` to a private routine.

```pascal
function Trial(Item: Reading): word;
begin
  Item.Total := Item.Total + 1;
  Exit(Item.Total)
end;
```

The caller supplies a Record value. `Trial` receives its own argument words and stores the increment into those words. After `Trial` returns, `Read` compares the adjusted total with its own `Copy.Total`. If they were equal, the probe would return zero. Use Ctrl-F `READ`, then `2`, for `$2056`. F3 yields `$2055`. There are now three distinct storage locations for the same reading at different points in the call chain.

```text
Session.Archive   Capture returns value   Inspect.Copy   Trial receives value   Item in the call frame
    $2055         ─────────────────────►     $2055      ─────────────────────►    $2055 → $2056
```

For a routine that modified part of a live Record, pass a `^Reading` whose owner permits that operation, or pass an eligible scalar field to a scalar `var` parameter. Passing the Record value gives the caller control over whether to use the modified result. See the [data and call reference](../reference/types-and-calls.md#values-writable-references-and-checked-pointers) for the available spellings.

## Check a same-size type mismatch

Open `INSPECT.PAS` and change its one-line type alias into a local declaration with the same fields.

```pascal
type Reading = record
  Total, TagCode: word
end;
```

This definition belongs to `Inspect`. The assignment `Copy := Session.Capture()` now has two different nominal types. Build from the shell so you can see the full diagnostic, and expect `$02`. F3 still uses the valid published `Inspect` and gives `$2055`. `Ctrl-G` can take you to the source diagnostic. Restore the qualified alias when you want to build the source again.

This check is separate from the four-byte layout. Two Records can have exactly the same byte width and field names while coming from different declarations. To make a deliberately different layout or identity part of an API, publish it as a different type and convert the fields explicitly in a routine.

## Reopen the console report

Press F6, then F3 with `Inspect` selected to get `$2055` after REU restores the code. To put the previous report back in the eighth slot, select `Inspect`, press Ctrl-U, and use Ctrl-I to open `REPORT.RPD`. The required providers are already registered. Check `Report.Saved(0)` from Ctrl-F for `$2055`. The current archive lives in the extended `Session` publication. A fresh boot with the original saved files replays the initializer from chapter 12.

## Reopen the typed result from disk

To reproduce the new call on a fresh boot, save `Inspect` under **`INSPECT.RPD`** and the extended `Session` under **`SESSION3.RPD`** while both are still registered. Do this before reopening `Report`, or unload it and build `INSPECT2.PAS` again. Use Ctrl-O with the corresponding unit selected for each save. Work on a copy of the disk after detaching it from the C64. On that copy, replace the older `SESSION.RPD` with the object just saved as `SESSION3.RPD`. The new filename supplies the compiled import's unit name during cold load.

```sh
if test ! -e build/workshop-typed.d81; then
    cp build/workshop.d81 build/workshop-typed.d81 &&
        c1541 -attach build/workshop-typed.d81 \
            -delete 'session.rpd,s' -rename session3.rpd session.rpd
fi
```

Mount the typed working copy, boot the compiler, and use Ctrl-L on `INSPECT.RPD`. Ctrl-W should show seven units. `Inspect` needs `Session`, its grid inputs, and its Assembly contribution. Its closure uses no formatter. F3 gives `$0000` from the new session's archive.

To test the typed result with known values from the keyboard, select `Session`. Press Ctrl-F, enter `REMEMBER`, and press Return. At the successive argument prompts enter `2055` and `0449`, pressing Return after each. Select `Inspect` to run F3 for `$2055` and `Ctrl-F READ` with `1` for `$0449`. Use F6, then `Ctrl-F READ` with `2` for `$2056`. The object loader has recovered the nominal type, the result description, and the call before Run.

The [workshop replay](12-report-handoff.md#find-the-first-bad-edge) checks both disk revisions after removing the example sources. It also verifies the interface addition, the nominal type error, and the return to the old report in the live session.

[Next chapter · Read the report in Assembly](14-report-assembly.md)

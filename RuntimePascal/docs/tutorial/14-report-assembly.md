# 14. Read the same report from 6510 Assembly

[Previous chapter](13-report-record.md) · [Workshop map](README.md) · [Next chapter](15-report-preset.md) · [Assembly reference](../reference/assembly.md)

The last chapter returned `Session.Reading` to `Inspect`. Now use `Inspect` as the interface a native tool can call. `Inspect` handles the nominal Record result and offers three useful observations through its word-returning entries. The new Assembly unit makes the same calls and lets you see exactly what goes into A and X at the boundary.

## Start with the typed working disk

Add [RECVIEW.PAS](../../examples/recview.pas) as a SEQ file to the typed working copy from chapter 13. With the image mounted, boot Runtime Pascal and use **Ctrl-L** on **`INSPECT.RPD`**. Confirm the seven registered units with Ctrl-W. The eighth slot is available for `RecView`.

Select `Session` with F8. At the shell, press Ctrl-F and enter `REMEMBER`. Enter `2055` and `0449` at the two argument prompts, pressing Return after each. Select `Inspect` and press F3 for `$2055`. This gives the Assembly lab a known captured reading without running the full formatter again.

Build `RECVIEW.PAS`. Its first line selects the native assembler. The interface still declares `function Value: word;`, alongside `Tag` and `Trial`. F3 executes `Value`. Ctrl-F with a name chooses one of the other two probes. The dependency path is now:

```text
RecView (6510 source)
  │ declares ordinary word calls
  ▼
Inspect (Pascal source)
  │ asks for the nominal Record Session.Reading
  ▼
Session (Pascal source)
  └─ Archive, with Total and TagCode
```

The saved root from chapter 13 already supplies the grid and native contribution units for `Session.Value`. `Remember` seeds the archive directly for this experiment. `RecView` adds only one DLL slot.

## Call a parameterless Pascal export

`RecView.Value` uses the routine name as a qualified target. `.call` resolves the signature, connects to the provider, and arranges the native call. `.return` completes the Assembly routine's typed return.

```asm
function Value: word;
    .call Inspect.Value
    .return
.endroutine
```

Press F3 for `$2055`. The called Pascal routine returns a word, which places `$55` in A and `$20` in X. `RecView` returns that pair to the shell. The caller can observe both bytes from the existing `Inspect` export while the archived Record stays owned by `Session`.

The argument list is empty here. For a routine taking a word with a value known at Build, use the direct call form `.call Inspect.Read, #2`. `#2` is a constant actual. The callee uses its `Read(Which: word)` signature to interpret it.

## Prepare a word in registers before the call

`RecView.Tag` shows the other way to supply an argument. It loads the two bytes itself, then queues that word for the next prepared call.

```asm
function Tag: word;
    lda #1
    ldx #0
    .prepare
    .callprep Inspect.Read
    .return
.endroutine
```

Just before `.prepare`, A holds the low byte `$01` and X holds the high byte `$00`. `.prepare` consumes the current register pair as one word. `.callprep Inspect.Read` uses the prepared list and the target's declaration. The result is again in A and X, in this case `$49` and `$04`. Use Ctrl-F `TAG` for `$0449`.

The scope of a prepared argument is the call that consumes it. Complete each list before starting a new one. When forwarding several values, prepare them in the declaration's order. A `.prepbyte` queues a byte value and `.prepbool` normalizes a Boolean argument. Those forms describe different formal kinds even when their numeric values fit in one byte. [Prepared call rules](../architecture/calling.md#prepared-calls-from-assembly)

## Follow a carry through the return value

Use Ctrl-F `TRIAL`. `RecView` calls `Inspect.Read` with selector `2`, which takes a copy of the archived Record through `Capture`, passes that copy to the private `Trial` routine, and returns the adjusted word. Expect `$2056`. Press F3 again for `$2055`. The trial routine adjusted its value parameter, and the next call reads the stored total.

Now set a test value where one more must carry across a byte boundary. Select `Session` and use `REMEMBER` again, this time entering `20FF` and `0449`. Select `RecView`. F3 should give `$20FF`, and Ctrl-F `TRIAL` should give `$2100`. Both results still use the same low-byte A and high-byte X convention. The final `$2100` makes it easy to detect a caller that accidentally kept only A.

| State | F3 `Value` | Ctrl-F `TAG` | Ctrl-F `TRIAL` |
| --- | --- | --- | --- |
| After `Remember($2055, $0449)` | `$2055` | `$0449` | `$2056` |
| After `Remember($20FF, $0449)` | `$20FF` | `$0449` | `$2100` |

`Remember` receives both fields here. The tag code is the input you entered, so these tests can vary the total while holding that code fixed. Chapter 11's `SAVE` path computes the code from the real total before sending both fields.

## Release code and inspect the caller dependency

Press F6, then run the same three probes again. `RecView` calls through its typed imports and the runtime can restore the needed execution images from REU. The archive value from `Remember` still belongs to `Session`.

Select `Inspect` and press Ctrl-U. Expect `$11`. `RecView` has registered calls into that unit, so it holds the dependency even when the execution code has been released. Try working back through the graph on paper before removing a library. Select `RecView` and unload it first if you want to free the slot used by this native caller. You can then leave `Inspect` resident and continue testing its Record results directly.

### Direct managed destinations and the released disk

The native instruction `.call Session.Capture => Copy` is the managed-result form. It asks the assembler to reserve result space and deliver a complete Record into a destination of the published type. This workshop uses `Inspect` as the Record receiver and exposes a scalar boundary that runs on the published disk. In a VICE probe of the direct native form with `Copy: Session.Reading`, the released disk gave `$06` in standalone and `$02` on ReadyOS with a 1 MiB REU. Use this distinction when reproducing results from a separate typed Assembly development fixture. [Managed Assembly calls](../reference/assembly.md#owned-state-references-and-typed-values) · [Related disk fixtures](../reference/disk-examples.md#what-runs-on-the-module-session-disk)

[Next chapter · Send the exact reading as a compact preset](15-report-preset.md)

# 16. Replace the preset with a native provider

[Previous chapter](15-report-preset.md) · [Workshop map](README.md) · [Next chapter](17-grid-tune.md)

In chapter 15 you shipped a compact Pascal preset with two entries. `Value` lets the recipient preview the total, and `Restore` writes the captured pair into `Session`. Now a second unit will call those same entries. You will replace the provider with an Assembly version, observe the new preview from the existing caller, and explicitly apply the new pair.

## Register a caller for the original preset

Start with the typed workshop disk that contains the saved `PRESET.RPD` and `INSPECT.RPD` from chapter 15. Copy [USEPRE.PAS](../../examples/usepre.pas) and [PRESETASM.PAS](../../examples/presetasm.pas) to the disk as SEQ files. Follow [the source transfer steps](01-editor.md#transfer-a-source-file-from-your-host) and substitute the two filenames.

1. If you are starting fresh, press **Ctrl-L** and load **`PRESET.RPD`**. If you are still in chapter 15's session, use **F8** to select `Inspect` and **Ctrl-U** to free its slot. You want seven units before adding `UsePre).
2. Press **F2** and open **`USEPRE.PAS`**, then press **F1**. The shell should end with `UNIT USEPRE`. Press **F3** for **`$20FF`**. The Pascal caller invokes `Preset.Value()` through its import.
3. On `UsePre`, press **Ctrl-F**, enter **`APPLY`**, and wait for `PROCEDURE COMPLETE`. Its Pascal procedure calls `Preset.Restore`. Select `Session` with **F8**, then use **Ctrl-F `RECALL`** with argument **`0`** to confirm **`$20FF`**. The archive now has a known starting value.

There are eight registered units again. The next Build replaces `Preset` in its existing slot. Choose `UsePre` with **F8** each time you want to check how the existing caller sees the provider.

## Read a packed child from Assembly

Open `PRESETASM.PAS` with **F2** and see its source with **Ctrl-E**. The implementation keeps the same public function and procedure, with a new private representation for the values.

```pascal
type Reading = record Total, TagCode: word end;
     Packet = record Kind: byte; Inside: Reading end;
     ReadPtr = ^Reading;
var Saved: Packet = (1, ($2155, $0652));
```

The initializer places five bytes in the owned aggregate arena.

| Byte offset | Data | Meaning |
| ---: | --- | --- |
| 0 | `01` | Packet kind |
| 1–2 | `55 21` | Total `$2155` |
| 3–4 | `52 06` | Label code `$0652`, as for the six-letter label SENSOR |

When `Value` calls `ReadTot`, it passes `@Saved.Inside`, the checked address of the child that starts at byte 1. The assembler derives the offsets from `Packet` and `Reading`.

```asm
    .call ReadTot, @Saved.Inside
    .return
```

`ReadTot` takes `ReadPtr`, so `.loadref P^.Total` reads the corresponding word through the checked borrow. The result uses the word convention from chapter 7, with the low byte in A and the high byte in X. `ReadTag` follows the same pattern for `TagCode`.

Inside `Restore`, each call returns a word in A and X. The first `.store` saves the total in `LoWord` before the second call reuses the registers. The second `.store` saves the label code in `TagWord`. The final call uses those two locals as the value arguments to `Session.Remember`.

```asm
    .call ReadTot, @Saved.Inside
    .store LoWord
    .call ReadTag, @Saved.Inside
    .store TagWord
    .call Session.Remember, LoWord, TagWord
```

The whole child pointer stays within the Assembly DLL. The result and the two words sent to `Session` use the same scalar contracts you exercised in chapters 14 and 15. [Checked child addresses](../reference/disk-examples.md#read-a-private-child-record) · [Assembly parameters and results](../reference/assembly.md#owned-state-references-and-typed-values)

## Separate preview from apply

1. Return to the shell with **RUN/STOP** and press **F1**. Confirm `UNIT PRESET`. You have just built the Assembly replacement.
2. Select **`UsePre`** with **F8** and press **F3** for **`$2155`**. You rebuilt only the provider. The caller still uses its established `Preset.Value` import.
3. Select **`Session`** and call **`RECALL`** with **`0`**. The archive still gives **`$20FF`** after the preview. `RECALL` with **`1`** shows the original label code **`$0449`**.
4. Select **`UsePre`** and invoke **`APPLY`** again. On **`Session`**, **`RECALL`** with **`0`** now gives **`$2155`**, and **`1`** gives **`$0652`**.
5. Press **F6**, select `UsePre`, and press **F3** for **`$2155`** again. The runtime restores and links the code in CPU RAM from the registered objects.

## Reopen the saved Pascal version

Press **Ctrl-I** and load **`PRESET.RPD`**. The saved Pascal provider fits in the same library slot. Select `UsePre` and press **F3** for **`$20FF`**. Select `Session` and use **Ctrl-F `RECALL`** with **`0`**. It still gives **`$2155`**, the value last applied to the live archive. Select `UsePre` again and use **Ctrl-F `APPLY`** to restore the original archive pair, **`$20FF`** and **`$0449`**. The same compiled caller has now used the compact Pascal object, the in-memory Assembly replacement, and the saved Pascal object again.

For a practice variation, keep the same interface and change the two initializer words in `PRESETASM.PAS`. Rebuild only `Preset`. Check the preview through `UsePre`, then apply the new values and check both fields in `Session`. Choose distinct words so you can see that both arguments arrive in their declared order.

[Back to the workshop map](README.md) · [Verify the mixed-language workshop](../verification.md#replays-for-the-normal-workflow) · [Next chapter](17-grid-tune.md)

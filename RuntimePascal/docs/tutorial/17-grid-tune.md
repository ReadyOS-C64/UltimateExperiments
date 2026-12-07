# 17. Change one live grid sample

[Previous chapter](16-preset-assembly.md) · [Workshop map](README.md) · [Next chapter](18-report-buffer.md)

The preset applies two words to the saved reading. The report's live total still comes from `Grid` and the native provider. Add a small Pascal unit that lets you read or change one grid sample by its position. You will see the change in the live total, test the end of the grid, and restore the original sample. The saved reading gives you a separate checkpoint throughout.

## Open the same workshop disk

Copy [GRIDTUNE.PAS](../../examples/gridtune.pas) to the typed workshop disk as a SEQ file. Keep the compiled files from chapter 16 available. Use the [host transfer steps](01-editor.md#transfer-a-source-file-from-your-host) with `gridtune.pas`.

1. In a fresh session, press **Ctrl-L** and load **`PRESET.RPD`**. If you are continuing from chapter 16 instead, use **F8** to select **`UsePre`** and **Ctrl-U** to unload it. You have seven units before building `GridTune`.
2. Select **`Preset`** with **F8**. Use **Ctrl-F `RESTORE`** to set the saved pair to **`$20FF`** and **`$0449`**.
3. Select **`Session`**. **F3** reads the live total **`$2055`**. **Ctrl-F `RECALL`**, then **`0`**, reads the saved total **`$20FF`**. If you previously changed the grid, build **`GRID2.PAS`** to restore its initial values, then select `Session` again.
4. Press **F2**, open **`GRIDTUNE.PAS`**, then press **F1**. The shell should end with **`UNIT GRIDTUNE`**.

## Count from the cell the pointer captured

`Grid.Home()` gives the checked address of `Grid.Cells[128]`, the first of three words. The pointer subscript counts from that cell. `Grid.Home()[1]` is the next word, at `Grid.Cells[129]`. The example keeps the offset separate from the declared array index.

| On `GridTune` | Array cell | Initial result |
| --- | --- | --- |
| Ctrl-F `READAT`, then `0` | `Grid.Cells[128]` | `$2000` |
| F3, or Ctrl-F `READAT` then `1` | `Grid.Cells[129]` | `$002A` |
| Ctrl-F `READAT`, then `2` | `Grid.Cells[130]` | `$0001` |

The same designator can read a value or receive an assignment. `ReadAt` returns `Grid.Home()[Offset]`. `SetAt` puts that expression to the left of `:=`.

```pascal
function ReadAt(Offset: word): word;
begin
  Exit(Grid.Home()[Offset])
end;

procedure SetAt(Offset, Reading: word);
begin
  Grid.Home()[Offset] := Reading
end;
```

## Write a sample and test the end of the grid

1. On **`GridTune`**, use **Ctrl-F `SETAT`**. Enter **`1`** for the offset and **`0040`** for the new word. Wait for **`PROCEDURE COMPLETE`**. F3 now reads **`$0040`**.
2. Use **Ctrl-F `SETAT`** again with **`3`** and **`9999`**. Expect **`ERROR $17 0000`**. An offset of 3 would need a fourth cell. **Ctrl-F `READAT`** with **`3`** gives the same error on a read.
3. Press **F6**, then **F3** on `GridTune`. It still reads **`$0040`**. Check `READAT` with **`0`** and **`2`** for **`$2000`** and **`$0001`**. The faulting access left all three valid cells as they were.
4. Select **`Session`**. **F3** now reads **`$206B`**. The grid sample increased by `$0040 - $002A = $0016`, and the live total increased by the same amount. **Ctrl-F `RECALL`**, then **`0`**, still reads the saved total **`$20FF`**.

The error belongs to an access through a checked pointer. In an expression such as `@cells[i]`, the array's own index is validated at capture. An invalid index there gives `$16`. [Pointer coordinates and checks](../reference/data.md#checked-pointers)

## Put the sample back

Select **`GridTune`** and use **Ctrl-F `SETAT`** with **`1`** and **`002A`**. Select **`Session`** again and press **F3** for **`$2055`**. The example changed an existing owner's state and left the compiled preset available. You can now reopen the report's saved DLLs or keep experimenting with the live grid.

[Back to the workshop map](README.md) · [Cross-language pointer offset example](../reference/examples.md#assembly-and-providers) · [Next chapter](18-report-buffer.md)

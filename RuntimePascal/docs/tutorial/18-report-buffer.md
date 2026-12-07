# 18. Hand a saved reading to a second DLL

[Previous chapter](17-grid-tune.md) · [Workshop map](README.md)

The last chapter changed one live sample while leaving the archived reading alone. Now send that archived reading to another DLL in the same session. The Assembly sender puts the two words into its private Buffer and copies them into a Heap block. The Pascal receiver takes the returned handle. You will check all three copies by changing the sender and trying an out-of-range transfer.

## Make room for the sender and receiver

Add [SAMPSEND.PAS](../../examples/sampsend.pas) and [SAMPREAD.PAS](../../examples/sampread.pas) to the typed workshop disk as SEQ files. Follow [the host transfer steps](01-editor.md#transfer-a-source-file-from-your-host) for each file.

1. If you are continuing from chapter 17, press **F8** to select **`GridTune`**, then **Ctrl-U** to unload it. If you are starting fresh, press **Ctrl-L** and load **`PRESET.RPD`** instead. Either route gives you seven registered DLLs.
2. Select **`Preset`** and use **Ctrl-F `RESTORE`**. This establishes the archived pair **`$20FF`** and **`$0449`**. With `Preset` still selected, press **Ctrl-U** to unload it. The archive belongs to `Session`, which remains registered.
3. Press **F2**, open **`SAMPSEND.PAS`**, and press **F1**. Then load and build **`SAMPREAD.PAS`**. You have eight registered DLLs again.

The example uses handle **`0101`** in the shell steps below because a fresh Heap issues it for the first allocation. If you have already used the Heap in this session, use the handle that `PACK` actually returns.

## Pack the two words and pass the handle

1. On **`SampRead`**, press **F3** for **`$0000`**. Its first export calls `SampSend.Value()`. It reads the sender's Buffer at offset 0 even though `SampRead` is selected. On the same unit, use **Ctrl-F `OWN`** with **`0`** to read the receiver's own word. It also starts at **`$0000`**.
2. Select **`SampSend`** with **F8** and use **Ctrl-F `PACK`** for **`$0101`**. `Pack` allocates five bytes, copies `Session.Recall(0)` and `Session.Recall(1)` into its Buffer, then calls `Heap.Stash(Handle, 1, 4)`.
3. Select **`SampRead`** again. **F3** now reads **`$20FF`** from the sender. **Ctrl-F `OWN`** with **`0`** still reads **`$0000`** from the receiver.
4. On **`SampRead`**, use **Ctrl-F `PULL`**. Enter **`0101`** for the handle and **`4`** for the byte count. The result **`$0004`** confirms the transfer. Use **Ctrl-F `OWN`** with **`0`** for **`$20FF`**, then with **`2`** for **`$0449`**.

The same four bytes occupy a different range in the Heap. The offset argument refers to the Heap block. Both operations start at byte zero of the Buffer owned by the DLL that calls the provider.

| Storage just after `PULL` | Byte 0 | Byte 1 | Byte 2 | Byte 3 | Byte 4 |
| --- | --- | --- | --- | --- | --- |
| Sender Buffer | `FF` | `20` | `49` | `04` | `00` |
| Heap block | `00` | `FF` | `20` | `49` | `04` |
| Receiver Buffer | `FF` | `20` | `49` | `04` | `00` |

`Buf.Write` stores each word with its low byte first. `Pack` checks A and X for a zero allocation result before `.store Block` uses the registers to index the frame. It returns the handle after the full four-byte transfer. If the transfer fails after allocation, it frees the block before returning.

In `SAMPSEND.PAS`, `.call Session.Recall, #0` returns the archived total in A and X. `.store Reading` keeps it as a frame-local word, and `.call Buf.Write, #0, Reading` writes it at the start of the sender's Buffer. The second sequence uses `#1` for `Recall` and `#2` for `Buf.Write`, so the label code occupies the next word. [Assembly frame helpers](../reference/assembly.md#abi-frames-and-scalar-calls)

## Check that a rejected transfer leaves the previous bytes

1. Select **`SampSend`**. Use **Ctrl-F `MARK`** with **`9999`**. That changes the first word of the sender's Buffer. Then use **Ctrl-F `SAVE`** with **`0101`** and **`5`**. This asks `Heap.Stash` to write five bytes beginning at offset 1. The last byte would fall outside the five-byte block. Expect **`ERROR $0B 0000`**.
2. Select **`SampRead`**. **F3** now gives **`$9999`** from the sender's Buffer. Use **Ctrl-F `PULL`** with **`0101`** and **`4`** again, then **`OWN`** with **`0`** for **`$20FF`**. The valid fetch still sees the original Heap bytes.
3. On **`SampRead`**, try the following counts with the same handle. The largest permitted Buffer transfer is 512 bytes, and the Heap range must fit its own block.

| Count at the hex prompt | Result |
| --- | --- |
| **`5`** | **`$0B`**. This count fits the Buffer but exceeds the Heap range at offset 1. |
| **`0`** | **`$0B`**. The transfer requires a positive count. |
| **`0201`** | **`$0F`**. This count is 513 bytes and exceeds the Buffer's 512 bytes. |

4. Press **F6** and **F3**. The linked code is restored and the sender still gives **`$9999`**. Use **Ctrl-F `OWN`** with **`0`** and **`2`** to check the receiver's retained pair **`$20FF`** and **`$0449`**.

On ReadyOS, you can also press **Ctrl-B**, reenter Runtime Pascal from the launcher, and repeat those reads. F3 still gives `$9999`, and `OWN` with `0` still gives `$20FF`.

## Check what survives publication and freeing the block

1. Load and build **`SAMPSEND.PAS`** again. Leave **`SampRead`** registered. Select it with **F8** and press **F3** for **`$0000`**. The new sender publication starts with its own zeroed Buffer. Its existing caller still reaches it.
2. On **`SampRead`**, use **Ctrl-F `OWN`** with **`0`** for **`$20FF`**. Use **`PULL`** with **`0101`** and **`4`** for **`$0004`**. Both the receiver's existing copy and the shared Heap block survived the sender replacement.
3. Still on **`SampRead`**, use **Ctrl-F `DROP`** with **`0101`** for **`$0001`**. The sender created the block, and the receiver can free it using the handle. **`PULL`** with the same handle and count now gives **`ERROR $0A 0000`**. **`OWN`** with **`0`** still returns the word it copied earlier.
4. Select **`Session`** and use **Ctrl-F `RECALL`** with **`0`** and **`1`**. The archive still gives **`$20FF`** and **`$0449`**.

The archived reading belongs to `Session`. Each Buffer belongs to its calling DLL, and the Heap block lives until a valid handle is used to free it. Watch those three lifetimes when designing a longer handoff. [Heap and Buffer contracts](../reference/providers.md) · [Exercise Heap exhaustion and handle reuse](../reference/diagnostic-labs.md#tell-heap-exhaustion-invalid-ranges-and-old-handles-apart)

## Practice releasing an allocation on failure

Make a copy of `SAMPSEND.PAS` named `SENDBAD.PAS`. In `Pack`, change `.call Heap.Stash, Block, #1, #4` to `.call Heap.Stash, Block, #1, #5`. Build the copy and use **Ctrl-F `PACK`**. It allocates a block, detects the invalid range with **`$0B`**, and frees the block through the `Failed` path. Build the original `SAMPSEND.PAS` again and call `PACK`. Starting from the fresh-Heap sequence above, this returns **`$0301`**. Generation 2 was used by the rejected transfer, and slot 1 is available again. Free `0301` through `SampRead.Drop`.

[Back to the workshop map](README.md)

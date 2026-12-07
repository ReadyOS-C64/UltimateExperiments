# 15. Send the exact reading as a compact preset

[Previous chapter](14-report-assembly.md) · [Workshop map](README.md) · [Next chapter](16-preset-assembly.md)

You can already send someone the report's compiled DLLs. On a fresh boot those DLLs reconstruct the program and its initial values. Suppose the recipient needs the same captured total and label code that you just verified. Give them a small `Preset` unit that stores the two words and applies them through the existing `Session.Remember` procedure. Its separately named `Restore` entry makes the write an explicit action.

By the end you will have saved the same DLL in two formats and loaded the compact copy in a fresh session without the source file.

## Turn two shell results into a preset

At the end of chapter 14, `RecView.Value` gave `$20FF` and `RecView.Tag` gave `$0449`. The first word gives the archived total. The second records a four-character label ending in the PETSCII code `$49` for I. This is the same two-word representation accepted by `Session.Remember`. If you want the actual label text to travel too, record it separately. The code alone contains its length and last character.

Add [PRESET.PAS](../../examples/preset.pas) as a SEQ file on your typed workshop disk from chapter 13. Keep `SESSION.RPD` at the typed revision that exports `Capture` and keep `INSPECT.RPD` beside it. To resume from a fresh start, load `INSPECT.RPD` with Ctrl-L. You should have seven units. If you are continuing directly from chapter 14, select `RecView` with F8 and press Ctrl-U to free its slot. Leave `Inspect` and `Session` registered.

Open `PRESET.PAS` with F2 and look at its two constants before building.

```pascal
const SavedTot = $20FF;
      SavedTag = $0449;
```

The compiler uses these words in the generated code. At this size a preset can carry one important checkpoint without requiring a new file parser. Keep the two literals together with your notes about what they represent.

## Read the preset, then apply it

Start with a different archive value so you can see when the write happens.

1. Select `Session`, press Ctrl-F, enter `REMEMBER`, and give it `202E` and `0449` at the two hex prompts. Select `Inspect` and press F3 to check that the archive contains `$202E`.
2. Press F2, open **`PRESET.PAS`**, and press F1. The shell should end with `PUBLISHED` and `UNIT PRESET`. Press F3 for `$20FF`. F3 calls `Preset.Value`, which returns the compiled constant.
3. Select `Inspect` again and press F3. It still reports `$202E`. Loading and building the preset left the archive available with its prior value.
4. Select `Preset`, press Ctrl-F, type **`RESTORE`**, and press Return. Wait for `PROCEDURE COMPLETE`. Select `Inspect` and press F3 for `$20FF`. Ctrl-F `READ` with `1` gives `$0449`.
5. Press F6, then use `READ` with `2` for `$2100`. Press F3 again for `$20FF`. REU restoration recovered the linked code. The trial changed its own parameter copy as in chapter 13.

```pascal
procedure Restore;
begin
  Session.Remember(SavedTot, SavedTag)
end;
```

This procedure uses the same published entry and the same argument order as the keyboard exercise. Each call intentionally replaces both archive fields. Select `Session` and invoke `REMEMBER` again if you want to install another pair without editing the preset.

## Save a full object and a compact object

Select `Preset` before each save. In the shell, press Ctrl-O and enter **`PRESET-F.RPD`** to save the full object. Then press Ctrl-P and enter **`PRESET.RPD`** to save the compact form. Wait for `DLL SAVED` after each command. Both files publish the name `Preset`.

A small one-page object can qualify for Ctrl-P when its used payload occupies no more than 128 bytes and the unused tail is zero. This preset qualifies. The compact stream omits the tail and retains the metadata, live payload and checksum. The loader reconstructs the canonical object. The [compact object reference](../architecture/objects.md#compact-disk-and-cache-representations) shows exactly how the loader interprets the marker and padding.

To measure the two files on a host, detach the D81 from the C64 first. From the Runtime Pascal project directory, read the files into a fresh temporary directory. Substitute your actual disk image path if it differs.

```sh
work=$(mktemp -d)
c1541 -attach build/workshop-typed.d81 \
    -read 'preset.rpd,s' "$work/preset.rpd" \
    -read 'preset-f.rpd,s' "$work/preset-f.rpd"
wc -c "$work/preset.rpd" "$work/preset-f.rpd"
```

Use byte counts for this comparison because the drive directory rounds file lengths to disk blocks. The workshop replay reads both streams and compares their metadata and checksum. The later load test uses the compact stream by itself.

The demo's one-page preset uses 30 payload bytes. The full file takes 514 bytes. The compact file takes 289 bytes, made up of 256 metadata bytes, the one-byte marker, the 30-byte prefix, and the two-byte checksum.

## Give the preset to someone with a fresh session

Place `PRESET.RPD` on the same bootable disk as the typed `SESSION.RPD` and its providers `VIEWGRID.RPD`, `ROWREAD.RPD`, `GRID.RPD`, `ASMUSE.RPD`, and `NATIVE.RPD`. Include `INSPECT.RPD` for the controls below. This stage uses seven files for the preset graph and one more for the inspector. The formatter and report console belong to the other root you saved in chapter 12.

1. Boot a fresh Runtime Pascal session from that disk. Press Ctrl-L, enter **`PRESET.RPD`**, and wait for `DLL LOADED`. Check that Ctrl-W shows seven registered units. F3 on `Preset` returns **`$20FF`**.
2. Press Ctrl-I and enter **`INSPECT.RPD`**. `Session` is already registered, so the loader can bind the inspector's imports. F3 on `Inspect` gives **`$0000`**. `READ` with `1` also gives `$0000`. The fresh archive has its own initial state.
3. Select `Preset` and invoke `RESTORE`. Select `Inspect` and press F3 for **`$20FF`**. `READ` with `1` gives **`$0449`**.

The replay removes `PRESET.PAS` and the full `PRESET-F.RPD` before this cold boot. The remaining compact object carries the agreed pair. Writing those values into the active archive stays under the control of the recipient.

For a second preset, keep a copy of the source with your own pair. Change both constants, build it, and save under a different filename so the two checkpoints are easy to distinguish. They still publish `Preset`, so loading the second replaces that unit in the existing slot. Apply `RESTORE` when you are ready to change the report's archive.

## Check that a damaged copy cannot replace the working preset

The full and compact streams carry the same checksum for the reconstructed object. To try a failed load, use the host files and temporary directory from the size check. On a separate copy of the D81, add a second file with one changed checksum byte.

```sh
cp build/workshop-typed.d81 "$work/failed-load.d81"
python3 - "$work/preset.rpd" "$work/badpre.rpd" <<'PY'
from pathlib import Path
import sys

original, damaged = map(Path, sys.argv[1:])
data = bytearray(original.read_bytes())
data[-1] ^= 1
damaged.write_bytes(data)
PY
c1541 -attach "$work/failed-load.d81" -write "$work/badpre.rpd" 'badpre.rpd,s'
```

Boot the test image and repeat the valid preset and inspector load. Apply `RESTORE` so both `Preset` and `Inspect` report `$20FF`. Select `Preset` again. Press Ctrl-I and enter `BADPRE.RPD`. Expect `ERROR $06`. F3 still gives `$20FF` from the registered preset, and F3 on `Inspect` still gives `$20FF` from the live archive. The loader rejected the candidate before publication.

[Back to the workshop map](README.md) · [Reproduce the workshop in VICE](12-report-handoff.md#find-the-first-bad-edge) · [Next chapter](16-preset-assembly.md)

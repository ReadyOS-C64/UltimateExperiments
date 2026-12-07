# Work through the disk's typed reference labs

[Example finder](examples.md) · [Assembly references and typed values](assembly.md#owned-state-references-and-typed-values)

The signed [module session D81](../../downloads/runtimepascal-module-session.d81) carries 36 extra sources that test typed references between Pascal and Assembly. You can use the same files on the boot-time REU demo. To compile one, press **F2**, type its filename, and press **RETURN**. Then press **F1** and wait for the result. If the example calls through a separate unit, press **F8** until that caller is selected before you press **F3**.

## What runs on the module session disk

| Start here | Demo standalone | Demo ReadyOS | Current source build, both launchers |
| --- | --- | --- | --- |
| [Read a word from a private child Record](#read-a-private-child-record) | `$6319` | `$6319` | `$6319` |
| [Lend a field to Assembly and change it](#lend-a-record-field-to-assembly) | Working sequence | See Build diagnostics below | Working sequence and the intentional rejection cases |
| [Lend a whole child to Pascal](#lend-an-owned-child-to-pascal) | Use the alias version for `$6319`. | See Build diagnostics below | Use the alias version for `$6319`. |
| [Forward a scalar address through an Assembly DLL](#forward-a-caller-owned-borrow) | Use the word version for `$D15E`. | See Build diagnostics below | Use the word version for `$D15E`. |
| [Follow a call introduced by a macro](#read-the-macro-used-by-the-typed-call-scanner) | Run `$17` | Run `$17` | Run `$17` with `SCAN.MAC` staged at boot. |

The two demo columns cover the published module session disk and the earlier boot-time REU demo. The published disk was checked in PAL VICE on standalone with 128 KiB REU and ReadyOS with 128 KiB and 1 MiB. The earlier REU demo was checked on both launchers at 256 KiB.

For a source build with the qualified Record alias fix, use the **Standalone** outcome in each fixture table for the separately started lab sequences below. The tested build reproduced those outcomes for the 35 `.PAS` files in PAL VICE on standalone at 256 KiB, ReadyOS at 512 KiB, and ReadyOS at 256 KiB with its optional compiler work bank reserved. The combined verifier sequence for `CHILDPRE.PAS` is described below. For the macro exercise, the default archive stages `SAMPLE.MAC`. Stage `SCAN.MAC` as well to run that exercise. [Build the current disk](../build.md#rebuild-the-signed-disk)

Each table distinguishes a **Build** diagnostic from a **Run** diagnostic. A Build error leaves the previous DLL available if the unit already had a published version. A Run error means the source built and the checked operation failed during execution. The older [field](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/build_support/stock/public-record-abi/implicit-assembly-handoff/borrowed_field_probe.py) and [child-address development probes](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/RuntimePascal/build_support/stock/public-record-abi/implicit-assembly-handoff/child_address_probe.py) explain the intended operations for variants that stop at Build on the two demo disks.

## Read a private child Record

Try this first in either launcher. You need only `LOCALCH.PAS` for the positive check.

1. Load and build **`LOCALCH.PAS`**. The shell publishes `LOCCHILD`.
2. Press **F3** for **`RESULT $6319`**. Press **F6** to release the linked code, then **F3** to get the same word from the registered DLL.
3. Open `LOCALCH.PAS` with **Ctrl-E** and find `.call ReadIt, @item.inside`. The nested initializer `(1, (2, $6319))` packs the bytes `01 02 19 63`. A byte named `lead` comes first, and the child begins at byte 1 with its own `tag` and little-endian `data`. The call borrows the child. The private routine reads its word using `.loadref p^.data`.
4. Press **RUN/STOP** to return to the shell, then build **`CHILDOWN.PAS`** and **`LOCALBAD.PAS`**. The second Build gives **`ERROR $02 0167`**. It tries the same address with `ChildOwn.Read`, whose parameter points to the `Child` declared in another DLL. The private `Leaf` and the public `Child` have the same fields, yet each has its own nominal identity. Select `LocChild` with **F8**. After **F6**, **F3** still returns `$6319` from its last successful Build.

Use [the Record chapter](../tutorial/13-report-record.md#check-a-same-size-type-mismatch) for a second way to observe the same type-identity rule through a Pascal managed value.

## Lend a Record field to Assembly

Start a fresh session using the demo on **standalone** or the **current source build** on either launcher. Build `FIELDOWN.PAS`, `FIELDASM.PAS`, and `FIELDUSE.PAS` in that order. `FieldOwn` publishes the nominal type `Part`. `FieldUse` owns an instance called `item` with a word initially set to `$4321`. The layout places the two bytes of that word on adjacent arena pages. The first provider returns a literal `$1234`, which establishes that the call connects before you change what it does.

On the current ReadyOS build, the same Pascal caller returns `$5678` after `WORDSET.PAS` replaces the provider and F6 restores the linked modules. Both the decoded work-bank path and the stock-only path passed this check.

```text
FieldUse owns item  ── @item ──►  FieldAsm.Peek(p)
                                     │
FieldOwn.Part defines                ├── p^.tag     byte
the shared Record shape.             └── p^.data    little-endian word
```

1. Build **`PROJECT.PAS`**. Select `FieldUse` and run for `$4321`. The replacement now uses `.loadref p^.data` to read the caller's word.
2. Build and run **`FIELDALT.PAS`**. It owns a second `Part` and returns `$7789` through the same provider.
3. Build **`WORDSET.PAS`** and run `FieldUse` for `$5678`. The provider writes A and X to the word with `.storeref p^.data` and reads it back. Build **`BYTESET.PAS`** next. It writes `$A5` to the adjacent byte field and clears X, so `FieldUse` returns `$00A5`.
4. Build **`PROJECT.PAS`** again. `FieldUse` still returns the updated word `$5678`. `FieldAlt` still returns `$7789`. The replacements act on the Record supplied by the selected caller.
5. Build **`FORWARD.PAS`**, **`PREPARED.PAS`**, and **`LOCALVAR.PAS`**, one at a time. After each, select `FieldUse`, press **F6**, then press **F3** for `$5678`. Each version lends the scalar field to a `var` parameter using a different call form.
6. Build **`PROJECT.PAS`** to put the direct reader back, then build and run **`FIELDNIL.PAS`** for **`ERROR $17`**. Build **`PENDING.PAS`** and run `FieldUse` to see the same error. It tries to store `$CAFE` after a nil dereference. Rebuild `PROJECT.PAS` and check that `FieldUse` still returns `$5678`. The pending error suppressed the later write.

The table records results for the previously published demo disk. A bare **Builds** means the source is a prerequisite, or that its Run goes through the caller stated in the same row.

| Source | What the source exercises | Standalone | ReadyOS |
| --- | --- | --- | --- |
| `FIELDOWN.PAS` | Publish `Part` and its scalar `var` reader `Refer`. | Builds | Builds |
| `FIELDASM.PAS` | Establish a pointer parameter and a literal result. | `FieldUse` returns `$1234`. | Build `$02 0058` |
| `FIELDUSE.PAS` | Own a Record and pass its address as `@item`. | Returns the current provider result. | Build `$02 00D1` |
| `FIELDALT.PAS` | Call with a second, independent Record. | `$7789` with `PROJECT.PAS`. | Build `$02 00D1` |
| `PROJECT.PAS` | Read a word field with `.loadref p^.data`. | `$4321` initially and `$5678` after `WORDSET.PAS`. | Build `$02 0058` |
| `WORDSET.PAS` | Write and reread a word field. | `$5678` | Build `$02 0058` |
| `BYTESET.PAS` | Write the adjacent byte field and return it as a word. | `$00A5` | Build `$02 0058` |
| `FORWARD.PAS` | Use `.call FieldOwn.Refer, p^.data`. | `$5678` | Build `$02 0058` |
| `PREPARED.PAS` | Use `.prepref p^.data` and `.callprep FieldOwn.Refer`. | `$5678` | Build `$02 0058` |
| `LOCALVAR.PAS` | Pass the same field to a private Assembly routine with a `var` parameter. | `$5678` | Build `$02 0058` |
| `FIELDNIL.PAS` | Supply nil to the provider that dereferences its input. | Run `$17` | Build `$02 0070` |
| `PENDING.PAS` | Attempt a write after a nil dereference. | Run `$17` | Build `$02 0058` |
| `UNKNOWN.PAS` | Ask for a field named `unknown`. | Build `$02 00AF` | Build `$02 0058` |
| `WHOLE.PAS` | Ask `.loadref` to put a complete Record into scalar result registers. | Build `$02 00A7` | Build `$02 0058` |

Try the last two Build failures after reinstalling `PROJECT.PAS` in standalone. After either rejection, select `FieldUse` and run for `$5678` again. **Ctrl-G** takes you to the Build diagnostic when you want to inspect the rejected operand.

## Lend an owned child to Pascal

Start a fresh session with the demo on standalone or the current build on either launcher. Build **`CHILDOWN.PAS`**, **`CHILDASM.PAS`**, and **`CHILDUSE.PAS`**. `ChildOwn` declares a public `Child` and a `Parent` that contains it. `ChildAsm` owns a `Parent`. `ChildUse` calls the Assembly export and gives `$1234` with the original provider.

Build **`CHILDALS.PAS`**. It still publishes `ChildAsm`. Select `ChildUse`, press **F6**, then **F3** for **`$6319`**. The `external ChildOwn.Read` declaration gives the assembler a local name and typed signature. The call queues the address of the whole child and invokes that alias.

```asm
    .prepref @item.inside
    .callprep Read
    .return
```

Here `@item.inside` supplies a checked handle into the parent. The Pascal callee reads the word from the child using its own declared type. The other forms below are useful for studying Build diagnostics on these disks. In particular, the two out-of-bounds variants stop at Build here. The child-address development probe checks Run `$16` for those forms when they compile.

In a fresh three-unit ReadyOS session on the tested source build, `CHILDPRE.PAS` gave `$06`. The same disk ran it for `$6940` when the three field DLLs were already registered from the packer's verification sequence. That sequence builds `FIELDOWN`, `FIELDASM`, `FIELDUSE`, then replaces `FieldAsm` with `WORDSET.PAS` and checks the `UNKNOWN.PAS` rejection before adding the child DLLs. Use `CHILDALS.PAS` for the fresh-session exercise. [Extended verifier](../build.md#verify-qualified-record-pointer-calls)

| Source | What the source exercises | Standalone | ReadyOS |
| --- | --- | --- | --- |
| `CHILDOWN.PAS` | Publish the nominal child, parent, and their typed readers. | Builds | Builds |
| `CHILDASM.PAS` | Declare owned parent state and return a baseline literal. | `ChildUse` returns `$1234`. | Build `$02 0093` |
| `CHILDUSE.PAS` | Call the Assembly provider without arguments. | Returns the current provider result. | Build `$04 005F` with `ChildAsm` missing. |
| `CHILDAT.PAS` | Call the qualified Pascal reader directly with `@item.inside`. | Build `$06 0000` | Build `$02 0093` |
| `CHILDPRE.PAS` | Queue two child addresses before calling `ChildOwn.Pair`. | Build `$06 0000` | Build `$02 00B7` |
| `CHILDALS.PAS` | Pass one child address through a prepared call to a local external alias. | `$6319` | Build `$02 00C8` |
| `CHILDROW.PAS` | Choose `@rows[#1].inside` with an immediate row index. | Build `$06 0000` | Build `$02 00E0` |
| `CHDYNA.PAS` | Choose `@rows[offset].inside` with a local word index initialized to 1. | Build `$06 0000` | Build `$02 00E0` |
| `CHILDIDX.PAS` | Request an immediate index outside the three rows. | Build `$06 0000` | Build `$02 00E0` |
| `CHDOUT.PAS` | Request a local word index outside the three rows. | Build `$06 0000` | Build `$02 00E0` |
| `ALIENOWN.PAS` | Publish another `Child` with the same field layout and distinct nominal identity. | Builds | Builds |
| `CHILDBAD.PAS` | Send a child from `AlienOwn` to `ChildOwn.Read`. | Build `$02 00C5` | Build `$02 0093` |
| `CHILDREF.PAS` | Attempt a scalar load of a whole child. | Build `$02 00B8` | Build `$02 0093` |
| `LOCALCH.PAS` | Borrow a private child through its own type and private reader. | `$6319` | `$6319` |
| `LOCALBAD.PAS` | Send a private child to a reader with another nominal pointee type. | Build `$02 0167` | Build `$02 0167` |

## Forward a caller-owned borrow

In the field lab the caller lent one Record to the provider. Here the Pascal caller lends a parent, and an Assembly routine forwards a scalar address inside that parent to a third DLL. The caller continues to own every byte.

1. Start fresh with the demo on standalone or the current build on either launcher. Build **`CHILDOWN.PAS`**, **`WORDSINK.PAS`**, and **`HOPWORD.PAS`** in order. `HOPWORD.PAS` publishes `ChildHop` and uses `.call WordSink.Follow, @p^.inside.data`.
2. Build **`PIPEUSE.PAS`**. The caller passes `@item` to `ChildHop.Value`. Press **F6** and **F3** for **`$D15E`**.
3. Build **`HOPBAD.PAS`**. Its `.setptr` tries to keep the borrow in a pointer slot. Expect **`ERROR $02 00E6`**. Select `PipeUse` and run for `$D15E` again.
4. Build **`NILPIPE.PAS`**. It calls the same provider with nil. Press **F3** for **`ERROR $17`**, then select and run `PipeUse` for the positive check again.

| Source | What the source exercises | Standalone | ReadyOS |
| --- | --- | --- | --- |
| `WORDSINK.PAS` | Accept and dereference a scalar pointer in Pascal. | Builds | Builds |
| `HOPWORD.PAS` | Forward the address of a scalar field in the borrowed parent. | `PipeUse` returns `$D15E`. | Build `$02 0062` |
| `PIPEUSE.PAS` | Borrow the caller's parent with `@item`. | `$D15E` after `HOPWORD.PAS`. Build `$02 00B0` before the provider is registered. | Build `$02 00B0` in this sequence. |
| `HOPBAD.PAS` | Try to keep the forwarded pointer using `.setptr`. | Build `$02 00E6` | Build `$02 0062` |
| `NILPIPE.PAS` | Pass nil in place of the original borrow. | Run `$17` after `HOPWORD.PAS`. Build `$02 00B3` before the provider is registered. | Build `$02 00B3` in this sequence. |
| `CHILDHOP.PAS` | Queue `@p^.inside` and forward the whole child to `ChildOwn.Read`. | Build `$06 0000` | Build `$02 0062` |

## Read the macro used by the typed-call scanner

| Source | What the source exercises | Standalone | ReadyOS |
| --- | --- | --- | --- |
| `SCAN.MAC` | Supply a macro that introduces a typed call. | F2 loads the source library. | F2 loads the source library. |

Open the source with **Ctrl-E**. Its macro receives one argument, uses it as the target of `.call`, and supplies nil.

```asm
.macro Relay 1
    .call \1, nil
.endmacro
```

To exercise it, build `WORDSINK.PAS`, then use the following as the body of a zero-argument Assembly function returning `word`, before its `.endroutine`. The typed scanner discovers the dependency after expansion. F3 gives **`ERROR $17`** on either launcher because `WordSink.Follow` dereferences the nil argument.

```asm
    .mlib SCAN.MAC
    .mcall Relay, WordSink.Follow
    .return
```

The original demo reads the SEQ file during Build. The earlier boot-time REU demo used for these checks stages it at startup. On a cache disk with only `SAMPLE.MAC` staged, F2 can still open the `SCAN.MAC` file, and F1 reports `$0C` at `.mlib SCAN.MAC`. Adding `SCAN.MAC` to the boot archive let both current launchers build the call and report the intended Run error `$17`. For a first macro exercise with a successful result, follow [chapter 8](../tutorial/08-assembly-tools.md#share-a-seq-macro-library). [Package both macro libraries](../build.md#stage-two-macro-libraries)

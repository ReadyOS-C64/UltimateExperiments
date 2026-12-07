# 1. Boot, edit, build and run

[Workshop map](README.md) · [Next chapter](02-library.md)

**You will finish with** a native build that runs from the editor, one deliberate syntax error, and a recovered source buffer. Allow about half an hour for a first session. Keep your first disk copy disposable so that experiments with F4 and Ctrl-K are easy to reverse.

## Boot the application

Get the signed disk or the editable demo from the [project README](../index.md). Attach the D81 to drive 8 and give the emulator an REU. For the fastest route into the tutorial use standalone with 128 KiB.

```basic
LOAD"RPSTAND",8
RUN
```

For ReadyOS, use `LOAD"PREBOOT",8` and `RUN`, then enter the Runtime Pascal application through the launcher. The documented profiles are 128 KiB without an extra compiler bank and 1 MiB with compiler backing. In the shell, F2 loads source, F1 builds, F3 runs, F8 selects a registered DLL, and Ctrl-L loads a compiled library with dependencies. If you reach the launcher and see no compiler commands, enter Runtime Pascal before starting the lab.

ReadyOS uses its configured storage drive, with drive 8 as fallback. If a disk command cannot find a tutorial file, check that the D81 is mounted on the drive the launcher is using. Keep the stock files on the image when you make a working copy. The disk contains compiler and runtime support as well as examples.

### Choose the instructions for your disk

| Disk | REU and startup | What to expect when you build |
| --- | --- | --- |
| Downloadable clean or module session D81 | 128 KiB is enough to start. ReadyOS with a larger REU can reserve a separate compiler work bank. | Some compiler helpers read from disk during F1, even on an immediate rebuild. |
| Boot-time REU cache build | Use at least 256 KiB REU. On ReadyOS the app admits its system-code archive before the first shell prompt, so the first launch can take longer. | After F2 loads the source, F1 uses memory for compiler code. F2, Ctrl-L, and the save commands still perform the requested disk operations. |

The two cache archives on the combined disk are called `RPSTKS` for standalone and `RPSTKH` for ReadyOS. If you have both `module-session.d81` and `module-session-reu.d81`, mount `module-session-reu.d81` to use the boot-time cache. Save your work first, then boot a fresh session from the new disk. In ReadyOS, return to BASIC and use `LOAD"PREBOOT",8` followed by `RUN`. Resuming an already-running app returns to the compiler from the previous launch. [Build and startup timings](../architecture/timing.md#boot-time-stock-cache-candidate)

If the drive reads again on the second F1, check the mounted image name first. The original ReadyOS demo caches the main compiler overlays but fetches some companion modules on every Build. In the `D.PAS` editor exercise, a second Build took about 45 seconds on the original disk and about two seconds on the REU-cache disk in PAL VICE. Load the source with F2 before testing the cache. With the cache edition, both the first F1 and its immediate repeat can finish with drive 8 detached. [Measured editor rebuild](../architecture/timing.md#boot-time-stock-cache-candidate)

## Run a saved DLL once

Use the [module session disk](../../downloads/runtimepascal-module-session.d81) for this first check. If you started from the clean signed disk, continue to the one-function build below.

1. At the Runtime Pascal shell, hold CTRL and press the letter **L**. The shell's key list calls this `LOAD LIBRARY`.
2. At the `NAME` prompt, type **`CHECKD.RPD`** and press RETURN. The extension goes in the order R, P, D.
3. Wait for `DLL LOADED` and `UNIT CHECKD`. The loader has registered `CheckD` and the four DLLs it calls, directly or indirectly.
4. Press F3. Expect `RESULT $42`, which is 66 in decimal.
5. Press F6, then F3 again. F6 releases linked execution code. The same `$42` shows that the runner can restore the registered library from REU and call it again.

Ctrl-I also opens a `NAME` prompt. It loads a single compiled unit. In a fresh session `CHECKD.RPD` by itself can produce `ERROR $04`, `IMPORT D.VALUE` and `UNIT NOT LOADED`. That diagnostic means the loader opened the file and could not bind it to `D`. Use Ctrl-L for the complete graph. If the message identifies a missing file or reports `$0C`, check the filename and the storage drive.

The saved graph is useful to prove that the runtime is working before you touch source. For the rest of chapter 1, either use a fresh session or make sure you select the unit you just built. Ctrl-W lists registered DLLs, and Ctrl-D tells you the current source name and selected DLL. The two names answer different questions.

## Build a one-function provider

Load [A.PAS](../examples/a.pas) with F2, enter the name, and press RETURN. Press Ctrl-E to examine the source.

```pascal
unit A;
interface function Value: byte;
implementation function Value: byte;
begin Value := 10 end;
end.
```

Read the source in three passes.

1. The unit name `A` is the library identity. Its eight-character namespace is separate from the filename used to load or save source.
2. The interface declares one named export and its result type. A caller will use `A.Value()`.
3. The implementation assigns the result to the function's name. The routine ends at `end;` and the unit ends at `end.`.

Press F1 while still in Edit. Wait for the footer to say `BUILT`. Runtime Pascal has already parsed, generated, validated, and published the unit on the C64. Press F3. Expect `RESULT $0A`, which is decimal 10. The editor returns to the source after Build and Run.

The editor clears the screen when F1 starts and redraws when Build finishes. Wait for the footer before pressing the next key. To compare two builds, leave the same source in Edit and press F1 again. With the boot-time cache build, you can test that the second F1 needs no drive access by detaching the disk after the source is loaded. Reattach it before saving. [Build measurements](../architecture/timing.md#compiling-a-500-line-module)

If F3 reports `$05`, the library has no selected published unit. Use Ctrl-W to inspect the directory, select with F8 where appropriate, or repeat the Build and read its result first. If F3 reports `$08`, the selected first export takes arguments, so use Ctrl-F in the shell to choose and supply them.

## Work the cursor and Find

Find the line that assigns the result and change `10` to `11`. Use this sequence to learn the physical model.

| Operation | What to watch |
| --- | --- |
| HOME | Caret at source byte zero. |
| Left and Right | One byte per key. |
| Up and Down | One display row per key, with the column clamped to shorter rows. |
| SHIFT-HOME | Caret at the end of source, ready to append. |
| DEL | Erases the byte before the caret. |
| Printable key or RETURN | Inserts at the caret. RETURN inserts a line break. |
| Ctrl-F in Edit | Opens Find. Type `10` and RETURN. |
| Ctrl-N in Edit | Finds the next match and wraps at the end of the buffer. |
| RUN/STOP or Ctrl-E | Leaves the editor. Leaving preserves the source buffer. |

At the start of `10`, step right twice so DEL will erase the `0`, then type `1`. If you overshoot, use the displayed caret and actual contents to check the edit. Find is case-insensitive for letters and remembers a query of up to 16 printable bytes. Find includes the caret position. Find Next starts just after the caret, which makes overlapping matches possible. A miss shows `NOT FOUND` and leaves the caret in place. A canceled prompt keeps the previous query. In the shell, Ctrl-F runs a named export, so pay attention to which screen is active.

The viewport has 23 editable display rows and wraps at 40 columns. A wrapped source line therefore occupies more than one display row. The footer shows the caret's source byte offset in hex. Tabs in disk source are normalized to spaces, and line endings are normalized to carriage return. Count offsets in the C64 buffer, with the first byte at `$0000`.

Press F1 and F3. Expect `RESULT $0B`. At this point the source edit has been compiled into a live DLL, and the original `A.PAS` file is still the initial text. This independence between edited text, published object, and disk file is the daily workflow.

## Recover from a rejected Build

Make a deliberate syntax error by changing the numeric expression to `11 + )`. Press F1. The footer should report `ERROR $02` for this bad Pascal source. Check the caret location, or press Ctrl-G to go to the reported byte from the shell. A failure with a source position places the caret there on return from Build. If there is no source position, Ctrl-G opens Edit at the retained caret.

Press F3 while the source still contains the error. The published `A` from the last successful build can still return `$0B`. The error belongs to the candidate source, and the runnable unit belongs to the published library. Fix the expression by removing ` + )`, then press F1. The `BUILT` footer confirms that the edit, rather than the old DLL, is now valid. If a later chapter reports a binding error, leave Edit and press F1 in the shell for the full import or replacement diagnostic.

```text
Source buffer ── F1 ──► candidate ── validation ──► published DLL
                              │
                           error
                              │
                         edit location

Published DLL ── F3 ──► native run result
Source buffer ── F4 ──► source file
Published DLL ── Ctrl-O ──► compiled object file
```

## Save and reload a source deliberately

Leave Edit and use F4 to save the current source as `A11.PAS` on a writable disk. F4 creates a named SEQ source file. If the destination already exists it reports an error, preserving the file. Saving changes the remembered source filename and clears its edited marker. It neither rebuilds the source nor changes the published DLL's unit name.

Use F2 to load `A.PAS` again. The source buffer now contains 10, and F3 can still return `$0B` from the published unit. Press F1 and F3 to return to `$0A`. Now use F2 to load `A11.PAS` and press F1 and F3 to return to `$0B`.

Two commands are useful once you are confident about source files.

- **Ctrl-K** updates the remembered file through the disk overlay. It writes and checks `+RP.NEW`, temporarily renames the old source to `+RP.BAK`, and installs the checked replacement. Use a copy of the project disk while learning. If an interrupted update leaves either reserved name on disk, inspect the old, temporary, and backup files before removing anything.
- **Ctrl-Y** reloads the remembered source name. If the current buffer is dirty, press Y to discard its edits, or N or RUN/STOP to keep them. A source with no remembered name cannot be reloaded this way.

In ReadyOS, Ctrl-B returns to the launcher. Reenter Runtime Pascal from the menu to resume the application session. The source, remembered filename, and registered library can survive that boundary. An emulator reset or new boot starts a new session. Use named source and DLL files for artifacts you need beyond the current session.

## Start a new source from the shell

Save any named work you want to keep, then press F5 to clear the editor buffer. Open it with Ctrl-E and type the text between the code fences in the lab. Keep the declaration punctuation and the final period. Use RETURN wherever the sample breaks a line. Leave Edit with RUN/STOP, use F4 to give the buffer the suggested source filename, and press F1. A successfully built source becomes a published DLL without a separate Save DLL step. Use Ctrl-O when you also want a compiled file for the next boot.

For a longer listing, transfer a text file from the host and use F2 to open it. You can still edit that file on the C64 and update the file with Ctrl-K.

## Transfer a source file from your host

For a linked project example missing from the image, copy the source as a Commodore SEQ file. With VICE's `c1541` on the host, use a writable copy of the demo image and run this command from the RuntimePascal project directory.

```sh
c1541 -attach /path/to/workshop.d81 -write examples/a.pas "a11.pas,s"
```

The suffix `,s` requests a sequential file, without a PRG load address. Attach the result to the emulator, press F2, and enter **`A11.PAS`** on its own. When you build it, the shell shows `UNIT A` because the source declares `A`. Use an editor that saves plain text and avoid smart punctuation and a byte-order mark. [Filename, unit name, and text format](../reference/editor.md#source-files)

F2 and F4 accept names up to 16 characters drawn from letters, digits, period, hyphen, and underscore. Before importing source, allow for the whole buffer limit after line-ending and tab normalization. The signed package exposes 5,375 source bytes in backed sessions and 2,303 on bankless ReadyOS. These limits govern the source buffer. Generated code, records, and published DLL slots have their own budgets.

## Exercises and checks

| Try this | Check your result |
| --- | --- |
| Save the result-11 source under a second filename, then alternate F2 between the two sources and run without building. | In this stateless example, the F3 result changes after a successful F1 or a DLL load. The source filename in Ctrl-D changes independently. |
| Find `VALUE` twice in `A.PAS`. Use Ctrl-N until it wraps. | The search sees the interface declaration, implementation header, and assignment. The retained query still works after Build and Run. |
| Build the same source with mixed case in `Value`, and then put in the malformed addition again. | Case of identifiers makes no difference. Syntax failure keeps the last successful published result available. |
| In ReadyOS, make an unsaved edit, leave and reenter the app through Ctrl-B, and reopen Edit. | The source and caret are retained across the launcher session. Save it explicitly if you need a named file. |

Before the next lab, start with a clean session and a copy of the stock example files. Chapter 2 introduces two new states to track, registered-but-released DLLs and saved DLLs whose dependencies will be read from disk.

[Next chapter](02-library.md)

# Editor, shell, and status codes

[Reference home](README.md) · [Tutorial](../tutorial/README.md)

Runtime Pascal keeps the source buffer, current DLL selection, and saved files as separate pieces of session state. Ctrl-D shows the current source and the selected unit. Use it when a result or error is surprising after switching between editor and shell.

| What you have | How to create it | Where it lives |
| --- | --- | --- |
| Current source | Type, open Edit, or F2 a SEQ file | Editor buffer |
| Registered DLL | F1 Build, Ctrl-I Load DLL, or Ctrl-L Load Library | Session directory and REU |
| CPU execution image | Run a registered unit | Linked pages at the current placement |
| Saved source | F4 Save Source or Ctrl-K Update Source | Commodore SEQ file |
| Saved DLL | Ctrl-O Save DLL or Ctrl-P Compact Save | Canonical object in a Commodore SEQ file |

## Shell keys

| Key | Action |
| --- | --- |
| F1 | Build the current source and attempt publication. A successful build selects the published unit. |
| F2 | Load a named source SEQ file. |
| F3 | Run the first export of the selected DLL. It must take zero arguments. |
| F4 | Save the current source to a new filename. |
| F5 | Clear the source buffer. Registered DLLs stay available. |
| F6 | Release all linked execution pages. Run restores required code from REU. |
| F7 | Return to BASIC in standalone, or to the launcher with the retained session in ReadyOS. |
| F8 | Select the next registered unit. |
| Ctrl-B | In ReadyOS, return to the launcher with the session retained for resume. |
| Ctrl-D | Show source filename or untitled state, edit status, and the selected DLL. |
| Ctrl-E | Open the cursor editor. |
| Ctrl-F | Prompt for a named export in the selected DLL and read its scalar arguments. |
| Ctrl-G | Open Edit at the latest source diagnostic byte, when one is available. |
| Ctrl-I | Load one compiled DLL. Register its dependencies first. |
| Ctrl-K | Update the named source file using a SEQ replacement. |
| Ctrl-L | Load a compiled root and resolve any missing saved dependencies. |
| Ctrl-O | Save the selected DLL in its full supported disk form. |
| Ctrl-P | Save the selected DLL in compact form when its one-page payload fits in 128 bytes and the required padding is zero. |
| Ctrl-R | Release just the selected DLL's linked execution pages. |
| Ctrl-U | Unload the selected DLL. Its slot becomes reusable when no other registered unit imports it. |
| Ctrl-W | List registered DLLs, their code residency, and the current selection marker `>`. |
| Ctrl-Y | Reload the named source file. Confirm with Y if the current source was edited. N or RUN/STOP keeps the buffer. |

### Running a named export

Press Ctrl-F in the shell, type the export name, and press Return. Enter each scalar argument as one to four hexadecimal digits. For example, enter `ADD` followed by `0100` for an export with one word argument. The signature determines its result width. Hex input uses the digits alone, such as `2A`.

Run accepts the arguments that the prompt can construct. Declared array references, string references, and other managed reference paths call through source-level routines, where the compiler can build and check the descriptor. A blank response or RUN/STOP cancels before execution. Ctrl-F runs one named export, so the next F3 again uses the first export.

## Cursor editor

The editor shows 23 text rows, uses 40-column visual wrapping, and displays the caret's hexadecimal source-byte offset in the footer. Press Ctrl-E from the shell to enter it.

| Input | Action in Edit |
| --- | --- |
| Left, Right | Move one source byte. |
| Up, Down | Move one visual row, clamping to the next row's available columns. |
| HOME | Move to byte zero. |
| SHIFT-HOME | Move to the end of the source. |
| Printable input | Insert at the caret. |
| Return | Insert a line break. |
| DEL | Delete the preceding byte. |
| Ctrl-E or RUN/STOP | Return to the shell with edits retained. |
| F1 | Build and return to Edit. Success keeps the caret, while a source diagnostic moves it to the reported position. |
| F3 | Run the selected DLL and return to Edit with its result or error in the footer. |
| Ctrl-F | Find a case-insensitive query of up to 16 printable bytes. |
| Ctrl-N | Find the next occurrence, or open Find when there is no retained query. |
| Ctrl-G | Move to the current source diagnostic. |
| Ctrl-K | Update the named source file and return to the same source offset. |
| Other shell action keys | Return to the shell and dispatch the selected action. |

Find starts at the caret. Find Next starts after it, so it can find overlapping matches. Both wrap at the end of the buffer. DEL edits the query, Return commits it, and RUN/STOP closes the prompt. An empty submission keeps the previous query. A miss reports `NOT FOUND` and leaves the caret in place. The query survives Build, Run, and ReadyOS resume. ReadyOS reconstructs the editor's viewport and row offsets from the retained caret after a Run because Run borrows that workspace.

### Source files

Use filenames up to 16 characters. Accepted name characters include ASCII letters, digits, period, hyphen, and underscore. Use the C64 left-arrow key to enter an underscore. F2 and F4 prompt for the filename and Return submits it. RUN/STOP cancels the prompt. Standalone uses IEC drive 8. ReadyOS uses its configured storage drive, falling back to 8.

F4 uses a fresh filename. Ctrl-K writes the replacement as `+RP.NEW`, renames the prior file to `+RP.BAK`, installs the new file under the original name, and removes the backup after success. A reserved-name collision preserves the preexisting file. If an interrupted update leaves a temporary or backup SEQ file, inspect it before choosing which contents to restore.

Source offsets are bytes in the normalized buffer, including comments, line breaks, and long visual wraps. The on-screen offset is hexadecimal. Source files loaded through the disk path are SEQ text.

### Saved DLLs and REU

An `.RPD` file contains generated 6510 code plus its declarations, import information, relocations and initial values as needed. Code release retains the registered DLL and its session state. A new load from disk creates a publication using the saved initializers. The code can run at a different CPU address because the linker binds it to the current session. Use compiled files from sources you trust.

Ctrl-L looks for missing dependencies on the same disk under `UNIT.RPD`. The requested file becomes selected after successful publication. Existing dependencies keep their state. A load failure reports the name being processed, which can be a dependency. A source Build is a separate command. Register its providers before compiling.

## Diagnostics

| On screen | First thing to check |
| --- | --- |
| `PUBLISHED` | F1 completed publication. Ctrl-D confirms the selected unit and current source. |
| `RESULT $xx` or `RESULT $xxxx` | A byte or word result in hexadecimal. A Boolean result displays `$00` or `$01`. |
| `PROCEDURE COMPLETE` in shell or `COMPLETED` in Edit | The selected procedure returned successfully. |
| `LINKED RAM RELEASED` | Pressing F3 restores the selected dependency set from REU. |
| `ERROR $xx yyyy` | Read the two-digit code. When the build has a source location, `yyyy` gives its byte offset. |
| `IMPORT UNIT.SYMBOL` | Check the provider's registration, exported symbol, complete signature, and dependency direction. |
| `SIGNATURE MISMATCH` | Compare declared argument and result types, reference or value mode, and aggregate shape or Record identity. |
| `EXPECTED EXPORT` | A replacement must retain the existing export's position and compatible signature. |

Ctrl-G takes you to the latest source diagnostic. Build from the shell for the full binding message. Run and module selection keep that position available until an edit, load, clear, or another Build. Compiler errors from macro expansion can include a definition location while Ctrl-G takes you to the invocation. A disk or REU cache operation can report an object error without a source offset.

The runtime reports the first error from a Run. Its checked providers may reject the faulting write, while effects that already occurred can remain visible. For diagnosis, rerun a small example with fresh state or add an explicit status check where the operation returns one.

| Code | Meaning and recovery |
| --- | --- |
| `$01` | REU or host allocation, mapping, or checked compiler stock unavailable. Check REU mode and the complete disk package. |
| `$02` | Source syntax or static type error, including invalid Assembly syntax. Use Ctrl-G. |
| `$03` | Source, table, object, directory, or cache capacity exceeded. Check the failing stage and reduce the relevant resource. |
| `$04` | Unavailable or incompatible import, incompatible replacement exports, or a dependency cycle. Read the additional shell message. |
| `$05` | No selected published DLL. Build, load, or select one. |
| `$06` | Invalid cached DLL or a direct gate whose provider is inactive. Reload a trusted valid object or use normal Run. |
| `$07` | A detectable recursive local call graph. |
| `$08` | The selected entry needs arguments or a typed call site, or the named-export hexadecimal input is invalid. |
| `$09` | Heap space or handle slots exhausted. |
| `$0A` | Invalid, stale, or freed Heap handle. |
| `$0B` | Allocation size or Heap byte range outside the block. |
| `$0C` | Source disk or DOS I/O error. Check the selected drive, file and SEQ type. |
| `$0D` | Unsupported source text or empty save buffer. |
| `$0E` | The requested source filename already exists. |
| `$0F` | Buffer access outside its 512-byte extent. |
| `$10` | Zero divisor in `div` or `mod`, during a Build for constant expressions or at runtime for live values. |
| `$11` | Another registered unit imports the selected DLL. Unload its callers first. |
| `$12` | Update or Reload requested for an untitled source. |
| `$13` | Ctrl-F could not find the named export in the selected unit. |
| `$14` | Ambiguous unqualified call through `uses`. Qualify it with its unit. |
| `$15` | A listed `uses` unit is unavailable at Build time. Register it. |
| `$16` | Array shape or index, string index or capacity, or checked byte value outside its valid range. |
| `$17` | Invalid pointer access, such as dereferencing `nil`. |
| `$18` | Insufficient 6510 stack space or a runtime temporary allocation guarded by the same status. |
| `$19` | Assembly construct outside the current implementation. |
| `$1A` | Signed ordinal range check failed. A checked out-of-range store keeps the prior value. |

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

The hex prompt supports ordinary word value arguments, including the equivalent `integer` type. A signature with a typed argument kind, such as a byte value, a scalar `var` argument, or a managed array or string argument, can report `$08` as soon as you enter the export name. Call it from a source routine so the compiler can build the correct argument layout. For an interactive test, publish a parameterless probe with a known typed argument, or use a `word` parameter for the console interface as in [the report lab](../tutorial/11-report-snapshot.md#observe-a-saved-value-through-a-live-change). A blank response or RUN/STOP cancels before execution. Ctrl-F runs one named export, so the next F3 again uses the first export.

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

At the F2 or F4 `NAME` prompt, enter the complete disk filename and press RETURN. The prompt accepts up to 16 typed characters, using letters, digits, period, hyphen, and underscore. Use the C64 left-arrow key to enter an underscore. DEL removes the last character and RUN/STOP cancels. Watch the name echoed on screen. Other keys and characters typed after the sixteenth are ignored. Standalone uses IEC drive 8. ReadyOS uses its configured storage drive, falling back to 8.

| Name | What uses it |
| --- | --- |
| `D.PAS` or `MYD.PAS` | A source filename you can enter at F2. Use the exact name in the disk directory, with its extension if present. |
| `D` | The declared name on the `unit D;` line. Build publishes it as `UNIT D` regardless of the source filename. Existing callers import this name. |
| `D.RPD` | The filename Ctrl-L derives while looking for `D` as a missing dependency. Enter the complete filename when loading a compiled root or one compiled DLL yourself. |
| `,s` in `c1541 -write` | A host command suffix that sets the file's Commodore directory type to SEQ. At the C64 prompt, enter the filename alone. |

F2 opens a SEQ file as text. CR, LF, and CRLF line endings become one CR each in the source buffer. Every tab becomes a single space. Other accepted bytes are printable ASCII `$20`–`$7E`. A UTF-8 byte-order mark, curly quote, or nonprinting control byte gives `$0D`. F4 writes the normalized text back as SEQ. Reported source offsets count these normalized bytes. A visual wrap leaves the stored bytes as they are.

When F2 reports `$0C` for a missing file or `$0D` for unsupported text, use Ctrl-D to see the previous source name and selected DLL. The loader commits the new text and filename after it has read and checked the file, so you can return to the previous source and continue editing.

F4 uses a fresh filename. Ctrl-K writes the replacement as `+RP.NEW`, renames the prior file to `+RP.BAK`, installs the new file under the original name, and removes the backup after success. A reserved-name collision preserves the preexisting file. If an interrupted update leaves a temporary or backup SEQ file, inspect it before choosing which contents to restore.

A crowded D81 can run out of file entries while its directory still reports free blocks. If a host transfer reports `DISK FULL` with blocks available, make a fresh working copy for that lab. Keep the boot and compiler support files with the examples it needs.

The `+` in the recovery names is reserved outside the ordinary filename prompt. On a host, detach the image from the emulator and use `c1541 -attach workshop.d81 -list` to see which recovery files exist. Extract an existing file with a command such as `c1541 -attach workshop.d81 -read '+rp.bak,s' backup.pas`. After you inspect it, copy the version you want to a fresh SEQ filename and open that name with F2. [Transfer steps](../tutorial/01-editor.md#transfer-a-source-file-from-your-host)

### Saved DLLs and REU

An `.RPD` file contains generated 6510 code plus its declarations, import information, relocations and initial values as needed. Code release retains the registered DLL and its session state. A new load from disk creates a publication using the saved initializers. The code can run at a different CPU address because the linker binds it to the current session. Use compiled files from sources you trust.

Ctrl-L looks for missing dependencies on the same disk under `UNIT.RPD`. The requested file becomes selected after successful publication. Existing dependencies keep their state. A load failure reports the name being processed, which can be a dependency. A source Build is a separate command. Register its providers before compiling.

Try [the compact preset lab](../tutorial/15-report-preset.md#save-a-full-object-and-a-compact-object) to save one unit with both Ctrl-O and Ctrl-P, compare the actual stream sizes, and reopen the compact file on a fresh boot.

## Diagnostics

The [diagnostic labs](diagnostic-labs.md) give small sources and keyboard sequences for checking whether an error came from input, Build, execution, or disk loading.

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

### Read the reason after a link error

`ERROR $04` can identify an `IMPORT` the candidate needs or an `EXPECTED EXPORT` that an active unit already provides. Read both the name and the next line. For Ctrl-L, `FILE` is the current object being processed. It can name a dependency several steps from the file you entered.

| Reason displayed | What to inspect |
| --- | --- |
| `UNIT NOT LOADED` | Build the named provider before its source caller, or load it before using Ctrl-I on the caller. In a fresh session use Ctrl-L for a saved closure with its dependency files present. |
| `EXPORT NOT FOUND` | Check the name in the loaded provider's interface. If you meant to load a different revision, confirm which `.RPD` actually supplied the registered unit. |
| `SIGNATURE MISMATCH` | Compare argument modes, widths, order, return type and any public array shape, string capacity or nominal Record identity. For `EXPECTED EXPORT`, compare the candidate with the old declaration in the same export position. |
| `IMPORTS ITS OWN UNIT` | Use a local routine call for an internal helper. A candidate's external imports describe other registered units. |
| `DEPENDENCY CYCLE` | Draw arrows from the candidate to its providers and follow them back. Move shared work into a separate lower-level provider to break the cycle. |
| `INVALID DEPENDENCY FILENAME` | Check that the unit name in the saved import can be turned into a valid `UNIT.RPD` name. Rebuild the object from source where the import is declared. |
| `NAME OR ORDER CHANGED` | Put an existing export back at its original position with its original name. Place any new export at the end when there is space. |
| `EXPORT REMOVED` | Restore the old export or reconstruct the library with caller and provider built against the new interface. |

The runtime reports the first error from a Run. Its checked providers may reject the faulting write, while effects that already occurred can remain visible. For diagnosis, rerun a small example with fresh state or add an explicit status check where the operation returns one.

| Code | Meaning and recovery | Exercise |
| --- | --- | --- |
| `$01` | REU or host allocation, mapping, or checked compiler stock unavailable. Check REU mode and the complete disk package. | [Boot with insufficient REU or inspect the stock guard test](diagnostic-labs.md#identify-a-startup-or-checked-compiler-stock-failure) |
| `$02` | Source syntax or static type error, including invalid Assembly syntax. Use Ctrl-G. | [Make and repair an incomplete expression](../tutorial/01-editor.md#recover-from-a-rejected-build) |
| `$03` | Source, table, object, directory, or cache capacity exceeded. Check the failing stage and reduce the relevant resource. | [Build a literal larger than a word](pascal.md#recognize-numeric-and-lexical-diagnostics) |
| `$04` | Unavailable or incompatible import, incompatible replacement exports, or a dependency cycle. Read the additional shell message. | [Try the incompatible Grid replacement](../tutorial/05-contracts.md#publish-shared-data-and-borrow-a-piece-of-it) |
| `$05` | No selected published DLL. Build, load, or select one. | [Press F3 in an empty library](diagnostic-labs.md#check-an-empty-selection-or-an-unnamed-buffer) |
| `$06` | Invalid saved or cached DLL, or a direct gate whose provider is inactive. For a disk load, check the file and use a valid copy. For a direct gate, activate it through normal Run. | [Load the damaged compact preset](../tutorial/15-report-preset.md#check-that-a-damaged-copy-cannot-replace-the-working-preset) |
| `$07` | A detectable recursive local call graph. | [Build the recursive staircase example](diagnostic-labs.md#replace-a-recursive-routine-with-a-loop) |
| `$08` | The selected entry needs arguments or a typed call site, or the named-export hexadecimal input is invalid. | [Enter an invalid hexadecimal argument](diagnostic-labs.md#separate-a-bad-entry-name-bad-hex-and-a-bad-runtime-value) |
| `$09` | Heap space or handle slots exhausted. | [Fill the Heap with live page allocations](diagnostic-labs.md#tell-heap-exhaustion-invalid-ranges-and-old-handles-apart) |
| `$0A` | Invalid, stale, or freed Heap handle. | [Read through a handle after freeing it](diagnostic-labs.md#tell-heap-exhaustion-invalid-ranges-and-old-handles-apart) |
| `$0B` | Allocation size or Heap byte range outside the block. | [Read a word that crosses the end of a Heap block](diagnostic-labs.md#tell-heap-exhaustion-invalid-ranges-and-old-handles-apart) |
| `$0C` | Source disk or DOS I/O error. Check the selected drive, file and SEQ type. | [Use F2 on a missing filename](diagnostic-labs.md#test-a-failure-at-another-boundary) |
| `$0D` | Unsupported source text or empty save buffer. | [Attempt to save an empty buffer](diagnostic-labs.md#check-an-empty-selection-or-an-unnamed-buffer) |
| `$0E` | The requested source filename already exists. | [Use F4 with an existing filename](diagnostic-labs.md#check-an-empty-selection-or-an-unnamed-buffer) |
| `$0F` | Buffer access outside its 512-byte extent or a bulk transfer count greater than 512. | [Fetch with a count of 513](../tutorial/18-report-buffer.md#check-that-a-rejected-transfer-leaves-the-previous-bytes) |
| `$10` | Zero divisor in `div` or `mod`, during a Build for constant expressions or at runtime for live values. | [Compare a zero divisor during Build and Run](pascal.md#recognize-numeric-and-lexical-diagnostics) |
| `$11` | Another registered unit imports the selected DLL. Unload its callers first. | [Try to unload a unit that still has a caller](../tutorial/02-library.md#release-code-and-unload-deliberately) |
| `$12` | Update or Reload requested for an untitled source. | [Use Ctrl-Y with an untitled buffer](diagnostic-labs.md#check-an-empty-selection-or-an-unnamed-buffer) |
| `$13` | Ctrl-F could not find the named export in the selected unit. | [Enter a misspelled export name at Ctrl-F](diagnostic-labs.md#separate-a-bad-entry-name-bad-hex-and-a-bad-runtime-value) |
| `$14` | Ambiguous unqualified call through `uses`. Qualify it with its unit. | [Call an ambiguous unqualified name](diagnostic-labs.md#separate-ambiguous-imports-from-a-missing-unit) |
| `$15` | A listed `uses` unit is unavailable at Build time. Register it. | [List an unavailable unit in uses](diagnostic-labs.md#separate-ambiguous-imports-from-a-missing-unit) |
| `$16` | Array shape or index, string index or capacity, or checked byte value outside its valid range. | [Take an address outside array bounds](../tutorial/04-data.md#exercises-and-checks) |
| `$17` | Invalid pointer access, including `nil` and offsets outside the originating view. Check the captured address, offset, and owner. | [Use an out-of-range offset through a checked pointer](../tutorial/17-grid-tune.md#write-a-sample-and-test-the-end-of-the-grid) |
| `$18` | Insufficient 6510 stack space or a runtime temporary allocation guarded by the same status. | [Nest two individually valid large frames](diagnostic-labs.md#see-two-individually-valid-frames-run-out-of-stack) |
| `$19` | Recognized Assembly construct outside the current implementation. | [Try a scalar Assembly helper on an array](diagnostic-labs.md#distinguish-a-scalar-assembly-helper-from-a-checked-field-or-element-access) |
| `$1A` | Signed ordinal range check failed. A checked out-of-range store keeps the prior value. | [Put a word outside a declared subrange](../tutorial/03-pascal.md#use-a-private-enum-or-subrange-for-a-checked-invariant) |

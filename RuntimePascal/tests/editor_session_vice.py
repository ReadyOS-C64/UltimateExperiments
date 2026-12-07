"""Check editor handoffs on a packaged standalone and ReadyOS D81."""

from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from acceptance_vice import enter
from readyos_vice import disk_action, disk_command, run_monitor, symbols_for


SOURCE = (
    b"unit EditPass;\rinterface function Value: byte;\rimplementation\r"
    b"function Value: byte;\rbegin\r"
    + b"".join(
        b"  { samplex filler %02d }\r" % line if line in (24, 45)
        else b"  { filler line %02d }\r" % line
        for line in range(49)
    )
    + b"  Exit(42)\rend;\rend.\r"
)
QUERY = b"SAMPLEX"
PROFILES = {"standalone": ("standalone", 128), "bankless": ("readyos", 128), "backed": ("readyos", 1024)}


def replay(products, profile, standard, reu_kib=None):
    host, reu = PROFILES[profile]
    reu = reu_kib or reu
    layout = symbols_for(products / host / "probe.prg")
    # Backed sessions include a populated source extension to park across
    # phases. The same caret and search positions fit the bankless buffer.
    original = SOURCE if profile == "bankless" else SOURCE.ljust(2560, b" ")
    first = original.index(QUERY.lower())
    second = original.index(QUERY.lower(), first + len(QUERY))
    edited = original[:first] + b" " + original[first:]
    caret = first + 1
    row = edited.rindex(b"\r", 0, caret) + 1
    column = caret - row
    next_row = edited.index(b"\r", first) + 1

    with TemporaryDirectory(prefix="rp-editor-session-") as directory:
        folder = Path(directory)
        disk = folder / "runtimepascal.d81"
        copyfile(products / disk.name, disk)
        source_file = folder / "editpass.pas"
        source_file.write_bytes(original)
        disk_command(disk, "-write", source_file, "editpass.pas,s")

        def workflow(monitor, symbols):
            def word(name):
                return int.from_bytes(monitor.memory(symbols[name], 2), "little")

            def at_caret(offset):
                monitor.wait_state(symbols["edit_cursor"], offset.to_bytes(2, "little"))
                screen_hex = bytes(char if char <= ord("9") else char - ord("@")
                                   for char in f"{offset:04X}".encode("ascii"))
                monitor.wait_state(0x07C0, screen_hex)

            def source_bytes():
                return monitor.memory(symbols["source"], len(edited) + 1)

            def edit_state():
                return (
                    word("edit_cursor"), word("top_offset"),
                    monitor.memory(symbols["editor_find_length"]),
                    monitor.memory(symbols["editor_find_text"], len(QUERY)),
                    word("edit_length"), monitor.memory(symbols["source_changed"]),
                    monitor.memory(symbols["source_filename"], len(b"EDITPASS.PAS\0")),
                )

            def same_edit_state(action, baseline):
                monitor.wait_state(symbols["active_overlay"], bytes([symbols["phase_edit"]]))
                state = edit_state()
                assert state == baseline, (action, state, baseline)
                assert source_bytes() == edited + b"\0", action

            enter(monitor, symbols)
            if host == "readyos":
                assert (monitor.memory(symbols["parser_helpers_bank"]) == b"\xff") == (profile == "bankless")
            disk_action(monitor, symbols, 0x89, b"EDITPASS.PAS", "SOURCE LOADED")
            monitor.keyboard(b"\x05\x13\x06")  # Edit, HOME, Find
            monitor.wait_for("FIND", last_line=True)
            monitor.keyboard(QUERY + b"\r")
            at_caret(first)
            monitor.keyboard(b" ")
            at_caret(caret)
            baseline = edit_state()
            assert baseline[1] > 0
            assert baseline[2:] == (bytes([len(QUERY)]), QUERY, len(edited), b"\1", b"EDITPASS.PAS\0")
            assert source_bytes() == edited + b"\0"

            monitor.keyboard(b"\x85")
            monitor.wait_for("BUILT", last_line=True)
            same_edit_state("Build", baseline)
            monitor.keyboard(b"\x86")
            monitor.wait_for("RESULT $2A", last_line=True)
            same_edit_state("Run", baseline)
            monitor.keyboard(b"\x11")  # Down must use the restored viewport.
            at_caret(next_row + column)
            monitor.keyboard(b"\x91")
            at_caret(caret)

            if host == "readyos":
                monitor.keyboard(b"\x02")
                monitor.wait_for("READY OS")
                monitor.keyboard(b"\r")
                monitor.wait_for("RUNTIME PASCAL RESUMED")
                monitor.keyboard(b"\x05")
                monitor.wait_for("CURSORS MOVE")
                same_edit_state("ReadyOS resume", baseline)

            monitor.keyboard(b"\x0e")  # Find Next uses the retained query.
            at_caret(second + 1)
            monitor.keyboard(b"\x0e")
            at_caret(caret)
            monitor.keyboard(b"\x03")
            disk_action(monitor, symbols, 0x8A, b"EDITOUT.PAS", "SOURCE SAVED")
            assert source_bytes() == edited + b"\0"
            disk_action(monitor, symbols, 0x89, b"EDITOUT.PAS", "SOURCE LOADED")
            assert source_bytes() == edited + b"\0"
            assert word("edit_length") == len(edited)

        workflow.__name__ = f"editor_session_{profile}_{standard}"
        run_monitor(disk, None, layout, workflow, reu_kib=reu, vice_args=(f"-{standard}",))
        saved = folder / "editout.pas"
        disk_command(disk, "-read", "editout.pas,s", saved)
        assert saved.read_bytes() == edited
        resume = " and ReadyOS resume" if host == "readyos" else ""
        print(f"{profile} {standard.upper()} passed editor Build, Run, navigation, search, source save{resume}.",
              flush=True)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("products", type=Path, help="signed products with a D81 and both probe maps")
    parser.add_argument("--profile", choices=PROFILES, action="append")
    parser.add_argument("--reu-kib", type=int)
    parser.add_argument("--standard", choices=("pal", "ntsc"), action="append")
    args = parser.parse_args()

    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs = [pool.submit(replay, args.products.resolve(), profile, standard, args.reu_kib)
                for standard in args.standard or ("pal", "ntsc")
                for profile in args.profile or PROFILES]
        for job in jobs:
            job.result()


if __name__ == "__main__":
    main()

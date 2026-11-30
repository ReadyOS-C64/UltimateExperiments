"""Exercise concatenated comparisons and their object versions on the C64."""
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from acceptance_vice import build, enter, full_term_source, paged_terms_save, release, run
from combined_vice import COMPARISON_FILE, PRODUCTS
from readyos_vice import ROOT, disk_action, disk_command, run_monitor, symbols_for


def unit(declarations, body, helpers=""):
    return (
        "unit CatTest;\ninterface function Value: word;\nimplementation\n"
        f"{declarations}\n{helpers}\nfunction Value: word;\nbegin\n"
        f"{body}\nend;\nend.\n"
    )


SHORT = "var Title: string[8] = 'AB';"
WIDE = "var Title: string[255] = '" + "A" * 255 + "';"


def space_module(name, right):
    return (
        f"unit {name};\ninterface function Value: byte;\nimplementation\n{WIDE}\n"
        "function Value: byte;\nbegin\n"
        f"if Title + Title + Title + Title < {right} then Exit(1); Exit(0)\nend;\nend.\n"
    )


SOURCES = {
    "catstep": (ROOT / "examples/byteseq.pas").read_text().replace("Exit(65)", "Exit(66)"),
    "catwide": unit(WIDE, "if Title + Title < Title + Title + 90 then Exit(42); Exit(0)"),
    "catdiff": unit(WIDE, "if Title + Title + 66 > Title + Title + 65 then Exit(42); Exit(0)"),
    "catgroup": unit(SHORT, "if (Title + ('C' + ('D'))) = 'ABCD' then Exit(42); Exit(0)"),
    "catquote": unit("", "if ('A' + 'B') = 'AB' then Exit(42); Exit(0)"),
    "catmix": unit(
        "var Text: string[8] = 'AB'; Letter: char = 'B';",
        "if 'A' + 1 <> 66 then Exit(0); if 'A' + Letter = Text then Exit(42); Exit(0)",
    ),
    "catmath": unit(
        "var Text: string[8] = 'B'; Letter: char = 'A';",
        "if (Letter + 1) = Text + '' then Exit(42); Exit(0)",
    ),
    "catborrow": unit(
        SHORT, "Exit(Check(Title))",
        "function Check(var Text: string): word;\n"
        "begin if 'X' + Text <> Text + 'X' then Exit(42); Exit(0) end;",
    ),
    "catnested": unit(
        SHORT + "\nvar Visits: byte; Temp: string[8];",
        "Visits := 0;\nif Title + Pick(1) < Title + Pick(2) then"
        " if Visits = 2 then Exit(42); Exit(0)",
        "function Pick(Expected: byte): byte;\n"
        "begin\nVisits := Visits + 1;\nif Visits <> Expected then Exit(0);\n"
        "Temp := Title + 'X';\n"
        "if Title + 'X' = Temp then Exit(64 + Visits); Exit(0)\nend;",
    ),
    "catbool": unit(
        SHORT, "if (Title + Pick(Title + 'C' = 'ABC')) = 'ABC' then Exit(42); Exit(0)",
        "function Pick(Flag: boolean): byte;\n"
        "begin if Flag then Exit(67); Exit(0) end;",
    ),
    "catcapture": unit(
        SHORT, "if Title + Change(67) = 'ABC' then"
        " if Title = 'ZB' then Exit(42); Exit(0)",
        "function Change(Value: byte): byte;\n"
        "begin Title[1] := 'Z'; Exit(Value) end;",
    ),
    "catshort": unit(
        SHORT + "\nvar Flag: boolean = false;",
        "if Flag and (Title + Title[9] = 'ABC') then Exit(0); Exit(42)",
    ),
    "catbound": unit(SHORT, "if Title + Title[9] = 'ABC' then Exit(0); Exit(1)"),
    "spacec": space_module("SpaceC", "'B'"),
    "spaceb": space_module("SpaceB", "SpaceC.Value()"),
    "spacea": space_module("SpaceA", "SpaceB.Value()"),
    "catbad": unit(SHORT, "if Title + + 'C' = 'ABC' then Exit(1); Exit(0)"),
    "catptr": unit(
        SHORT + "\nvar Letter: byte;",
        "if Title + Letter = 'ABC' then Exit(0); Exit(42)",
        "function Home: ^byte; begin Exit(@Letter) end;",
    ).replace("interface function Value: word;", "interface function Value: word; function Home: ^byte;")
     .replace("unit CatTest;", "unit CatPtr;"),
}


def install_cases(disk, folder):
    for name, source in SOURCES.items():
        path = folder / (name + ".pas")
        path.write_bytes(source.replace("\n", "\r").encode("ascii"))
        disk_command(disk, "-write", path, path.name + ",s")


def install_loan_cases(disk, folder, symbols):
    source = (ROOT / "examples/catcmp.pas").read_bytes().replace(b"\n", b"\r")
    for name, limit in (("catfull", "source_limit"), ("catmini", "source_cpu_limit")):
        path = folder / (name + ".pas")
        path.write_bytes(source.rjust(symbols[limit], b" "))
        disk_command(disk, "-write", path, path.name + ",s")
    for slot in range(5, 8):
        path = folder / f"arena{slot}.pas"
        source = (
            f"unit Arena{slot};\rinterface function Value: word;\rimplementation\r"
            "var Cells: array[0..63] of word;\r"
            "function Value: word;\rbegin\r"
            f"Cells[63] := Cells[63] + {slot * 257}; Exit(Cells[63])\rend;\rend.\r"
        )
        path.write_bytes(source.encode("ascii"))
        disk_command(disk, "-write", path, path.name + ",s")
    full_term_source(disk, folder, symbols["source_limit"])


def verify(monitor, symbols):
    enter(monitor, symbols)
    for name in (b"BYTESEQ", b"CATCMP"):
        build(monitor, symbols, name + b".PAS")
        if name == b"CATCMP":
            assert monitor.memory(symbols["magic"] + 2)[0] == symbols["object_string_expression"]
        disk_action(monitor, symbols, symbols["key_save_dll"], name + b".RPD", "DLL SAVED")
    run(monitor, "002A")
    release(monitor, symbols)
    run(monitor, "002A")
    for provider, result in ((b"CATSTEP.PAS", "0000"), (b"BYTESEQ.PAS", "002A")):
        build(monitor, symbols, provider)
        monitor.keyboard(b"\x8c")
        monitor.wait_for("UNIT CATCMP", last_line=True)
        run(monitor, result)
    print("The resident comparison caller observed both provider replacements.", flush=True)
    for name in (b"CATWIDE", b"CATDIFF", b"CATGROUP", b"CATQUOTE", b"CATMIX", b"CATMATH",
                 b"CATBORROW", b"CATNESTED", b"CATBOOL", b"CATCAPTURE", b"CATSHORT"):
        build(monitor, symbols, name + b".PAS")
        version = monitor.memory(symbols["magic"] + 2)[0]
        assert version in (symbols["object_string_expression"], symbols["object_string_expression"] + 1)
        run(monitor, "002A")
        if name == b"CATWIDE":
            assert version == symbols["object_string_expression"] + 1
            disk_action(monitor, symbols, symbols["key_save_dll"], b"CATWIDE.RPD", "DLL SAVED")
        print(name.decode(), "passed", flush=True)
    build(monitor, symbols, b"CATBOUND.PAS")
    monitor.keyboard(b"\x86")
    monitor.wait_for("ERROR $16 0000", last_line=True)
    for name in (b"SPACEC", b"SPACEB", b"SPACEA"):
        build(monitor, symbols, name + b".PAS")
    monitor.keyboard(b"\x86")
    monitor.wait_for("ERROR $16 0000", last_line=True)
    build(monitor, symbols, b"CATGROUP.PAS")
    run(monitor, "002A")
    disk_action(monitor, symbols, 0x89, b"CATBAD.PAS", "SOURCE LOADED")
    monitor.keyboard(b"\x85")
    monitor.wait_for("ERROR $02")
    run(monitor, "002A")
    print("Bounds, scratch exhaustion, syntax, and the previous live DLL passed.", flush=True)

    build(monitor, symbols, b"CATPTR.PAS")
    version = monitor.memory(symbols["magic"] + 2)[0]
    assert version in (symbols["object_string_expression"], symbols["object_string_expression"] + 1)
    run(monitor, "002A")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"CATPTR.RPD", "DLL SAVED")
    disk_action(monitor, symbols, symbols["key_load_dll"], b"CATPTR.RPD", "DLL LOADED")


def reload(monitor, symbols):
    enter(monitor, symbols)
    disk_action(monitor, symbols, symbols["key_load_library"], b"CATPTR.RPD", "DLL LOADED")
    run(monitor, "002A")
    print("New object version with a public pointer result reloaded from disk.", flush=True)
    disk_action(monitor, symbols, symbols["key_load_library"], b"CATCMP.RPD", "DLL LOADED")
    run(monitor, "002A")
    print("Comparison caller and provider reloaded with their sources removed.", flush=True)


def resume_readyos(monitor, symbols):
    tail = symbols["asm_typed_library_shadow"]
    monitor.write_memory(tail, b"\xa5" * symbols["asm_typed_library_bytes"])
    monitor.keyboard(b"\x02")
    monitor.wait_for("READY OS")
    monitor.keyboard(b"\r")
    monitor.wait_for("RUNTIME PASCAL RESUMED")


def verify_resumed_assembly(monitor, symbols):
    build(monitor, symbols, b"ABIMATH.PAS")
    build(monitor, symbols, b"ASMMAC.PAS")
    run(monitor, "002A")


def verify_readyos_compiler(monitor, symbols):
    verify(monitor, symbols)
    helper_bank = monitor.memory(symbols["parser_helpers_bank"])
    bank = monitor.memory(symbols["host_reu_bank"]) if helper_bank == b"\xff" else helper_bank
    assert monitor.memory(symbols["comparison_bank"]) == bank
    resume_readyos(monitor, symbols)
    assert monitor.memory(symbols["comparison_bank"]) == bank
    build(monitor, symbols, b"CATGROUP.PAS")
    run(monitor, "002A")
    print("ReadyOS built and ran its own grouped comparison after launcher resume.", flush=True)


def verify_parse_loan(monitor, symbols):
    enter(monitor, symbols)
    for name in (b"BYTESEQ", b"CATCMP", b"A", b"B", b"C"):
        build(monitor, symbols, name + b".PAS")
    for slot in range(5, 8):
        build(monitor, symbols, f"ARENA{slot}.PAS".encode("ascii"))
        run(monitor, f"{slot * 257:04X}")
    assert monitor.memory(symbols["module_count"]) == bytes([symbols["max_modules"]])

    bankless = monitor.memory(symbols["parser_helpers_bank"]) == b"\xff"
    build(monitor, symbols, b"CATMINI.PAS" if bankless else b"CATFULL.PAS")
    monitor.wait_state(symbols["source_parked"], bytes([not bankless]))
    limit = symbols["source_cpu_limit" if bankless else "source_limit"]
    monitor.wait_state(symbols["edit_length"], limit.to_bytes(2, "little"))
    run(monitor, "002A")
    disk_action(monitor, symbols, 0x89, b"CATBAD.PAS", "SOURCE LOADED")
    monitor.keyboard(b"\x85")
    monitor.wait_for("ERROR $02 0082", last_line=True)
    run(monitor, "002A")

    for slot in range(2, 8):
        monitor.keyboard(b"\x8c")
        monitor.wait_state(symbols["current_slot"], bytes([slot]))
        if slot >= 5:
            run(monitor, f"{2 * slot * 257:04X}")
    print("The maximum-length source and a Parse error preserved all three loaned array pages.",
          flush=True)


def verify_missing_comparison_tool(monitor, symbols):
    enter(monitor, symbols)
    assert monitor.memory(symbols["parser_helpers_bank"]) == b"\xff"
    for name in (b"LENLIT.PAS", b"BYTESEQ.PAS", b"CATCMP.PAS"):
        build(monitor, symbols, name)
    run(monitor, "002A")
    length = int.from_bytes(monitor.memory(symbols["edit_length"], 2), "little")
    source = monitor.memory(symbols["source"], length + 1)
    directory = [monitor.memory(symbols[key], 8) for key in ("module_sum", "module_sum_hi")]
    resume_readyos(monitor, symbols)
    assert monitor.memory(symbols["comparison_bank"]) == b"\0"
    if "record_tool_bank" in symbols:
        assert monitor.memory(symbols["record_tool_bank"]) == b"\0"
    assert monitor.memory(symbols["module_count"]) == b"\x03"
    assert monitor.memory(symbols["source"], length + 1) == source
    assert [monitor.memory(symbols[key], 8) for key in ("module_sum", "module_sum_hi")] == directory
    run(monitor, "002A")
    monitor.keyboard(b"\x8c")
    monitor.wait_state(symbols["current_slot"], b"\0")
    run(monitor, "0501")
    verify_resumed_assembly(monitor, symbols)


def verify_comparison_packet_errors(folder, symbols):
    payload = (PRODUCTS / "runtimepascal-readyos.compare").read_bytes()
    for name, contents in (("missing", None), ("truncated", payload[:-1]),
                           ("oversized", payload + b"\0"),
                           ("damaged", bytes([payload[0] ^ 1]) + payload[1:])):
        disk = folder / (name + ".d81")
        copyfile(PRODUCTS / "runtimepascal.d81", disk)
        disk_command(disk, "-delete", COMPARISON_FILE)
        if contents is not None:
            path = folder / "companion"
            path.write_bytes(contents)
            disk_command(disk, "-write", path, COMPARISON_FILE)
        else:
            run_monitor(disk, None, symbols, verify_owned_cold_comparison, reu_kib=1024)
        run_monitor(disk, None, symbols, verify_missing_comparison_tool, reu_kib=128)
        print(f"The {name} companion file preserved the source and live library.", flush=True)


def verify_owned_cold_comparison(monitor, symbols):
    enter(monitor, symbols)
    bank = monitor.memory(symbols["parser_helpers_bank"])
    assert bank not in (b"\xff", monitor.memory(symbols["host_reu_bank"]))
    assert monitor.memory(symbols["comparison_bank"]) == bank
    assert monitor.memory(symbols["record_tool_bank"]) == b"\0"
    build(monitor, symbols, b"BYTESEQ.PAS")
    for resumed in (False, True):
        if resumed:
            resume_readyos(monitor, symbols)
            assert monitor.memory(symbols["comparison_bank"]) == bank
        build(monitor, symbols, b"CATCMP.PAS")
        run(monitor, "002A")
    print("Owned comparison stock worked after cold boot and resume without the compiler companion.",
          flush=True)


def verify_readyos_runtime(monitor, symbols):
    enter(monitor, symbols)
    disk_action(monitor, symbols, symbols["key_load_library"], b"CATWIDE.RPD", "DLL LOADED")
    run(monitor, "002A")
    monitor.keyboard(bytes([symbols["key_unload_dll"]]))
    monitor.wait_state(symbols["module_count"], b"\0")
    disk_action(monitor, symbols, symbols["key_load_library"], b"CATPTR.RPD", "DLL LOADED")
    run(monitor, "002A")
    disk_action(monitor, symbols, symbols["key_load_library"], b"CATCMP.RPD", "DLL LOADED")
    comparison_slot = monitor.memory(symbols["current_slot"])[0]
    run(monitor, "002A")
    release(monitor, symbols)
    run(monitor, "002A")
    for after_resume in (False, True):
        build(monitor, symbols, b"BYTELEN.PAS")
        run(monitor, "0602")
        slot = monitor.memory(symbols["current_slot"])[0]
        count = monitor.memory(symbols["module_count"])[0]
        while slot != comparison_slot:
            slot = (slot + 1) % count
            monitor.keyboard(b"\x8c")
            monitor.wait_state(symbols["current_slot"], bytes([slot]))
        monitor.wait_for("UNIT CATCMP", last_line=True)
        run(monitor, "002A")
        if not after_resume:
            resume_readyos(monitor, symbols)
            run(monitor, "002A")
    verify_resumed_assembly(monitor, symbols)
    print("ReadyOS ran versions 89 and 90, rebuilt Pascal, and compiled assembly after resume.",
          flush=True)
    for name in (b"ARRMATH.PAS", b"ARRCALL.PAS"):
        build(monitor, symbols, name)
    run(monitor, "000C")
    count = symbols["max_modules"]
    assert monitor.memory(symbols["module_count"]) == bytes([count])
    slot = monitor.memory(symbols["current_slot"])[0]
    while slot != comparison_slot:
        slot = (slot + 1) % count
        monitor.keyboard(b"\x8c")
        monitor.wait_state(symbols["current_slot"], bytes([slot]))
    run(monitor, "002A")
    print("ReadyOS retained the comparison caller with all eight DLL slots occupied.", flush=True)


if __name__ == "__main__":
    with TemporaryDirectory(prefix="rp-comparison-") as temporary:
        folder = Path(temporary)
        disk = folder / "runtimepascal.d81"
        copyfile(PRODUCTS / "runtimepascal.d81", disk)
        install_cases(disk, folder)
        symbols = symbols_for(PRODUCTS / "runtimepascal.prg")
        hosted = symbols_for(PRODUCTS / "runtimepascal-readyos.prg")
        for kib in (1024, 128):
            print(f"ReadyOS compilation with {kib} KiB REU", flush=True)
            compiler_disk = folder / f"readyos-build-{kib}.d81"
            copyfile(disk, compiler_disk)
            install_loan_cases(compiler_disk, folder, hosted)
            run_monitor(compiler_disk, None, hosted, verify_readyos_compiler, reu_kib=kib)
            run_monitor(compiler_disk, None, hosted, verify_parse_loan, reu_kib=kib)
            if kib == 1024:
                run_monitor(compiler_disk, None, hosted, paged_terms_save, reu_kib=kib)
                print("The maximum-length source kept its paged term retry across launcher resume.", flush=True)
        run_monitor(disk, None, symbols, verify, reu_kib=128)
        for name in ("catptr", "catcmp", "catwide", "byteseq", "catstep"):
            disk_command(disk, "-delete", name + ".pas,s")
        run_monitor(disk, None, symbols, reload, reu_kib=128)
        for kib in (1024, 128):
            print(f"ReadyOS cross-host DLLs with {kib} KiB REU", flush=True)
            run_monitor(disk, None, hosted, verify_readyos_runtime, reu_kib=kib)
        verify_comparison_packet_errors(folder, hosted)

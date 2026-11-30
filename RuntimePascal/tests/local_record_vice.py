"""Compile frame records and reload their DLLs across both hosts."""
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from acceptance_vice import build, enter, release, run
from combined_vice import PRODUCTS
from readyos_vice import disk_action, disk_command, run_monitor, symbols_for
from record_pointer_vice import SOURCES as POINTER_SOURCES


SOURCES = {
    "recsink": POINTER_SOURCES["recsink"],
    "recasm": POINTER_SOURCES["recasm"],
    "locrcvar": """unit LocRcVar;
interface function Value: word;
implementation
type Item = record tag: byte; count: word end;
function Value: word;
var one, two, three: Item;
    tally: word;
    last: record count: word end = (41);
begin
    if one.tag <> 0 then Exit(0);
    RecSink.Bump(last.count);
    Exit(last.count)
end;
end.
""",
    "locrcbig": """unit LocRcBig;
interface function Value: word;
implementation
type Item = record tag: byte; count: word end;
function Value: word;
var one, two, three, four, five: Item;
begin Exit(0) end;
end.
""",
    "locrcbad": """unit RecAsgn;
interface function Value: word;
implementation
type Item = record tag: byte; count: word end;
     Other = record tag: byte; count: word end;
function Value: word;
var one: Item; two: Other;
begin one := two; Exit(0) end;
end.
""",
    "locrcptr": """unit LocRcPtr;
interface function Value: word;
implementation
type Item = record count: word end;
function Value: word;
var item: Item; p: ^word;
begin p := @item.count; Exit(0) end;
end.
""",
}


def install(disk, directory):
    for name, source in SOURCES.items():
        path = directory / (name + ".pas")
        path.write_bytes(source.replace("\n", "\r").encode("ascii"))
        disk_command(disk, "-write", path, path.name + ",s")


def verify_frame_records(monitor, symbols):
    enter(monitor, symbols)

    build(monitor, symbols, b"RECASGN.PAS")
    run(monitor, "022A")
    release(monitor, symbols)
    run(monitor, "022A")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"RECASGN.RPD", "DLL SAVED")
    live_checksums = [
        monitor.memory(symbols[name], 8) for name in ("module_sum", "module_sum_hi")
    ]
    disk_action(monitor, symbols, 0x89, b"LOCRCBAD.PAS", "SOURCE LOADED")
    monitor.keyboard(b"\x85")
    monitor.wait_state(symbols["last_error"], b"\x02")
    assert [
        monitor.memory(symbols[name], 8) for name in ("module_sum", "module_sum_hi")
    ] == live_checksums
    run(monitor, "022A")
    disk_action(monitor, symbols, symbols["key_load_dll"], b"RECASGN.RPD", "DLL LOADED")
    print("Aliased frame records copied byte and word fields in a branch and through self-assignment.", flush=True)

    build(monitor, symbols, b"LOCREC.PAS")
    run(monitor, "002A")
    release(monitor, symbols)
    run(monitor, "002A")

    build(monitor, symbols, b"RECSINK.PAS")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"RECSINK.RPD", "DLL SAVED")
    build(monitor, symbols, b"LOCRCVAR.PAS")
    run(monitor, "002A")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"LOCRCVAR.RPD",
                "DLL SAVED")
    build(monitor, symbols, b"RECASM.PAS")
    monitor.keyboard(b"\x8c")
    monitor.wait_for("UNIT LOCRCVAR", last_line=True)
    run(monitor, "002A")
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
        run(monitor, "002A")
        build(monitor, symbols, b"LOCRCVAR.PAS")
        run(monitor, "002A")
    print("Grouped and inline frame records initialized per call, including slot eight and a native var call.",
          flush=True)

    tool = symbols.get("record_pointer_tool_ram", symbols["local_record_tool_ram"])
    size = symbols.get("record_stock_bytes", symbols["local_record_tool_bytes"])
    live_buffer = monitor.memory(tool, size)
    directory = [monitor.memory(symbols[name], 8) for name in ("module_sum", "module_sum_hi")]
    for filename, error in ((b"LOCRCBIG.PAS", 3), (b"LOCRCBAD.PAS", 2), (b"LOCRCPTR.PAS", 2)):
        disk_action(monitor, symbols, 0x89, filename, "SOURCE LOADED")
        monitor.keyboard(b"\x85")
        monitor.wait_state(symbols["last_error"], bytes([error]))
        assert monitor.memory(tool, size) == live_buffer
        assert [monitor.memory(symbols[name], 8) for name in ("module_sum", "module_sum_hi")] == directory
    build(monitor, symbols, b"LOCREC.PAS")
    run(monitor, "002A")
    print("Frame overflow, nominal type mismatch, and address escape preserved the buffer and DLLs.",
          flush=True)
    bankless = ("readyos_token" in symbols and
                monitor.memory(symbols["parser_helpers_bank"]) == b"\xff")
    if bankless:
        abi_buffer = symbols["asm_abi_ram"]
        abi_size = symbols["asm_abi_end"] - abi_buffer
        saved_buffer = monitor.memory(abi_buffer, abi_size)
    build(monitor, symbols, b"DATATAB.PAS")
    if bankless:
        assert monitor.memory(abi_buffer, abi_size) == saved_buffer
    run(monitor, "2A")
    build(monitor, symbols, b"LOCREC.PAS")
    run(monitor, "002A")
    print("Native data assembly returned its ABI buffers and the next local-record build passed.",
          flush=True)


def reload_frame_records(monitor, symbols):
    enter(monitor, symbols)
    disk_action(monitor, symbols, symbols["key_load_library"], b"LOCRCVAR.RPD", "DLL LOADED")
    release(monitor, symbols)
    run(monitor, "002A")
    print("Frame-record DLL and its scalar var dependency restored without source.", flush=True)
    disk_action(monitor, symbols, symbols["key_load_library"], b"RECASGN.RPD", "DLL LOADED")
    release(monitor, symbols)
    run(monitor, "022A")
    print("Whole-record assignment survived source-free DLL reload.", flush=True)


if __name__ == "__main__":
    with TemporaryDirectory(prefix="rp-local-record-") as temporary:
        folder = Path(temporary)
        disk = folder / "combined.d81"
        copyfile(PRODUCTS / "runtimepascal.d81", disk)
        install(disk, folder)
        standalone = symbols_for(PRODUCTS / "runtimepascal.prg")
        run_monitor(disk, None, standalone, verify_frame_records, reu_kib=128)
        for name in ("recasgn", "locrec", "locrcvar", "recsink"):
            disk_command(disk, "-delete", name + ".pas,s")
        run_monitor(disk, None, standalone, reload_frame_records, reu_kib=128)
        hosted = symbols_for(PRODUCTS / "runtimepascal-readyos.prg")
        for kib in (1024, 128):
            hosted_disk = folder / f"readyos-{kib}.d81"
            copyfile(PRODUCTS / "runtimepascal.d81", hosted_disk)
            install(hosted_disk, folder)
            run_monitor(hosted_disk, None, hosted, verify_frame_records, reu_kib=kib)
            run_monitor(disk, None, hosted, reload_frame_records, reu_kib=kib)

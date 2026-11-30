"""Exercise packed copies of unit records through the packaged editor and DLL loader."""
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from acceptance_vice import build, enter, release, run
from combined_vice import PRODUCTS
from readyos_vice import disk_action, disk_command, run_monitor, symbols_for


BAD = """unit UnitCopy;
interface function Value: word;
implementation
type Entry = record tag: byte; count: word end;
     Other = record tag: byte; count: word end;
var one: Entry; two: Other;
function Value: word;
begin one := two; Exit(0) end;
end.
"""


def size_fixture(count):
    fields = ", ".join(f"f{index}" for index in range(count))
    return f"""unit SizeRec;
interface function Value: word;
implementation
type Entry = record {fields}: word end;
var target, origin: Entry;
function Value: word;
begin target := origin; Exit(0) end;
end.
"""


def install(disk, folder):
    for filename, source in (("unitbad.pas", BAD),
                             ("smallcpy.pas", size_fixture(1)),
                             ("widecopy.pas", size_fixture(16))):
        path = folder / filename
        path.write_bytes(source.replace("\n", "\r").encode("ascii"))
        disk_command(disk, "-write", path, filename + ",s")


def verify(monitor, symbols):
    enter(monitor, symbols)
    workspace = symbols["local_record_tool_ram"]
    size = symbols["local_record_tool_bytes"]
    pattern = bytes((index * 73 + 19) & 255 for index in range(size))
    copy_version = symbols["object_record_copy"]
    monitor.write_memory(workspace, pattern)

    build(monitor, symbols, b"UNITCOPY.PAS")
    assert monitor.memory(workspace, size) == pattern
    assert monitor.memory(symbols["magic"] + 2) == bytes([copy_version + 1])
    run(monitor, "122A")
    release(monitor, symbols)
    run(monitor, "0002")

    checksums = [monitor.memory(symbols[key], 8) for key in ("module_sum", "module_sum_hi")]
    disk_action(monitor, symbols, 0x89, b"UNITBAD.PAS", "SOURCE LOADED")
    monitor.keyboard(b"\x85")
    monitor.wait_for("ERROR $02")
    assert monitor.memory(symbols["last_error"]) == b"\x02"
    assert monitor.memory(workspace, size) == pattern
    assert [monitor.memory(symbols[key], 8) for key in ("module_sum", "module_sum_hi")] == checksums
    run(monitor, "0002")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"UNITCOPY.RPD", "DLL SAVED")
    disk_action(monitor, symbols, symbols["key_load_dll"], b"UNITCOPY.RPD", "DLL LOADED")
    print("Packed records copied across the arena page in both directions. "
          "A failed replacement preserved the live DLL.", flush=True)

    footprints = []
    for filename in (b"SMALLCPY.PAS", b"WIDECOPY.PAS"):
        build(monitor, symbols, filename)
        assert monitor.memory(symbols["magic"] + 2) == bytes([copy_version])
        footprints.append(monitor.memory(symbols["m_size"])[0])
        run(monitor, "0000")
    assert footprints[0] == footprints[1], footprints
    print(f"One-word and sixteen-word copies both emitted {footprints[0]} object bytes.", flush=True)

    build(monitor, symbols, b"DATATAB.PAS")
    run(monitor, "2A")
    if "readyos_token" in symbols:
        monitor.keyboard(b"\x02")
        monitor.wait_for("READY OS")
        monitor.keyboard(b"\r")
        monitor.wait_for("RUNTIME PASCAL RESUMED")
    monitor.write_memory(workspace, pattern)
    build(monitor, symbols, b"UNITCOPY.PAS")
    assert monitor.memory(workspace, size) == pattern
    run(monitor, "122A")
    print("Pascal restored the workspace, including on the first Build after native assembly.", flush=True)


def reload(monitor, symbols):
    enter(monitor, symbols)
    disk_action(monitor, symbols, symbols["key_load_library"], b"UNITCOPY.RPD", "DLL LOADED")
    release(monitor, symbols)
    run(monitor, "122A")
    print("The original standalone DLL reloaded and ran without its source.", flush=True)


if __name__ == "__main__":
    with TemporaryDirectory(prefix="rp-unit-copy-") as temporary:
        folder = Path(temporary)
        disk = folder / "standalone.d81"
        copyfile(PRODUCTS / "runtimepascal.d81", disk)
        install(disk, folder)
        standalone = symbols_for(PRODUCTS / "runtimepascal.prg")
        run_monitor(disk, None, standalone, verify, reu_kib=128)
        disk_command(disk, "-delete", "unitcopy.pas,s")
        disk_command(disk, "-delete", "unitbad.pas,s")
        run_monitor(disk, None, standalone, reload, reu_kib=128)
        hosted = symbols_for(PRODUCTS / "runtimepascal-readyos.prg")
        for kib in (1024, 128):
            hosted_disk = folder / f"readyos-{kib}.d81"
            copyfile(PRODUCTS / "runtimepascal.d81", hosted_disk)
            install(hosted_disk, folder)
            run_monitor(hosted_disk, None, hosted, verify, reu_kib=kib)
            run_monitor(disk, None, hosted, reload, reu_kib=kib)

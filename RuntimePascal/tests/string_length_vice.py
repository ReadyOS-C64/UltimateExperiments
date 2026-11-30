"""Exercise native literal length and the shared quote scanner on both boot paths."""
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from acceptance_vice import build, enter, run
from combined_vice import PRODUCTS
from readyos_vice import disk_action, disk_command, run_monitor, symbols_for


def install_cases(disk, folder):
    template = (
        "unit LenLit;\rinterface function Value: word;\rimplementation\r"
        "function Value: word;\rbegin Exit(Length({})) end;\rend.\r"
    )
    cases = {
        "maxlit": "'" + "A" * 255 + "'",
        "toolong": "'" + "A" * 256 + "'",
        "multilin": "'LINE\rBREAK'",
        "missing": "'END",
        "nonstr": "256",
    }
    for name, operand in cases.items():
        path = folder / (name + ".pas")
        path.write_text(template.format(operand), encoding="ascii")
        disk_command(disk, "-write", path, f"{name}.pas,s")
    constant = folder / "constant.pas"
    constant.write_text(template.replace("Length({})", "255"), encoding="ascii")
    disk_command(disk, "-write", constant, "constant.pas,s")


def verify(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"LENLIT.PAS")
    assert monitor.memory(symbols["m_imports"]) == b"\0"
    assert monitor.memory(symbols["array_next"], 2) == b"\0\0"
    run(monitor, "0501")
    build(monitor, symbols, b"MAXLIT.PAS")
    assert monitor.memory(symbols["m_imports"]) == b"\0"
    assert monitor.memory(symbols["array_next"], 2) == b"\0\0"
    run(monitor, "00FF")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"LITERAL.RPD", "DLL SAVED")
    build(monitor, symbols, b"CONSTANT.PAS")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"CONSTANT.RPD", "DLL SAVED")
    disk_action(monitor, symbols, symbols["key_load_dll"], b"CONSTANT.RPD", "DLL LOADED")
    for name, code in ((b"TOOLONG", 3), (b"MULTILIN", 2), (b"MISSING", 2), (b"NONSTR", 3)):
        disk_action(monitor, symbols, 0x89, name + b".PAS", "SOURCE LOADED")
        monitor.keyboard(b"\x85")
        monitor.wait_state(symbols["last_error"], bytes([code]))
        run(monitor, "00FF")
    print("Literal counts, bounds, diagnostics, and the prior live DLL passed.", flush=True)

    build(monitor, symbols, b"STRCMP.PAS")
    run(monitor, "0103")
    run(monitor, "0004")
    build(monitor, symbols, b"WRAPSTR.PAS")
    build(monitor, symbols, b"TRYWRAP.PAS")
    run(monitor, "0106")
    run(monitor, "010E")
    build(monitor, symbols, b"ABIMATH.PAS")
    build(monitor, symbols, b"ASMMAC.PAS")
    run(monitor, "002A")
    print("Existing comparisons, borrowed concatenation and typed assembly macros passed.", flush=True)


if __name__ == "__main__":
    with TemporaryDirectory(prefix="rp-string-length-") as temporary:
        folder = Path(temporary)
        for program, kib in (("runtimepascal", 128), ("runtimepascal-readyos", 1024),
                             ("runtimepascal-readyos", 128)):
            print(program, kib, "KiB REU", flush=True)
            disk = folder / (program + ".d81")
            copyfile(PRODUCTS / "runtimepascal.d81", disk)
            install_cases(disk, folder)
            run_monitor(disk, None, symbols_for(PRODUCTS / (program + ".prg")),
                        verify, reu_kib=kib)
            literal, constant = folder / "literal.rpd", folder / "constant.rpd"
            disk_command(disk, "-read", "literal.rpd,s", literal)
            disk_command(disk, "-read", "constant.rpd,s", constant)
            assert literal.read_bytes() == constant.read_bytes()
            print("The 255-byte literal length emitted the same DLL as the word constant.",
                  flush=True)

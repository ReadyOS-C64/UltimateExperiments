"""Replay ordinal provider publication and saved-object loading in VICE."""

from argparse import ArgumentParser
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from acceptance_vice import enter, release, run
from readyos_vice import disk_action, disk_command, run_monitor, symbols_for


PROVIDER = """unit BandLib;
interface
type Band = 256..260;
     Shade = (Dim, Lit, Bright);
function Value: word;
function Clamp(input: Band): Band;
function StepTone(input: Shade): Shade;
implementation
function Clamp(input: Band): Band;
begin Exit(input + 1) end;
function StepTone(input: Shade): Shade;
begin
  if input = Dim then Exit(Lit);
  Exit(Bright)
end;
function Value: word;
begin Exit(Clamp(257)) end;
end.
"""


def install_inputs(folder, disk):
    sources = {
        "BANDLIB.PAS": PROVIDER,
        "BANDFIX.PAS": PROVIDER.replace("input + 1", "input + 2"),
        "BANDBAD.PAS": PROVIDER.replace("256..260", "256..261"),
        "BANDSIG.PAS": PROVIDER.replace("implementation\nfunction Clamp(input: Band)",
                                        "implementation\nfunction Clamp(input: word)"),
    }
    for name, text in sources.items():
        path = folder / name.lower()
        path.write_bytes(text.replace("\n", "\r").encode("ascii"))
        disk_command(disk, "-write", path, name.lower() + ",s")
    return tuple(sources)


def fingerprint(monitor, symbols):
    assert monitor.memory(symbols["module_count"]) == b"\x01"
    slot = monitor.memory(symbols["current_slot"])[0]
    assert slot == 0
    return tuple(monitor.memory(symbols[key] + slot) for key in ("module_sum", "module_sum_hi"))


def publish_source(monitor, symbols, name):
    disk_action(monitor, symbols, 0x89, name, "SOURCE LOADED")
    monitor.keyboard(b"\x85")
    monitor.wait_for("PUBLISHED")
    assert monitor.memory(symbols["last_error"]) == b"\x00"


def rejected_replacement(monitor, symbols, name, error, before):
    disk_action(monitor, symbols, 0x89, name, "SOURCE LOADED")
    monitor.keyboard(b"\x85")
    monitor.wait_for(f"ERROR ${error:02X}")
    assert monitor.memory(symbols["last_error"]) == bytes((error,))
    assert fingerprint(monitor, symbols) == before


def verify(products, host, standard, reu_kib):
    layout = symbols_for(products / host / "probe.prg")
    if "ordinal_append_scoped" not in layout:
        raise ValueError("The input needs a signed public ordinal producer")
    logs = products / "ordinal-session-logs" / f"{host}-{standard}-{reu_kib}"
    logs.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="rp-ordinal-provider-") as temporary:
        folder = Path(temporary)
        disk = folder / "test.d81"
        copyfile(products / "runtimepascal.d81", disk)
        filenames = install_inputs(folder, disk)

        def publish_provider(monitor, symbols):
            enter(monitor, symbols)
            publish_source(monitor, symbols, b"BANDLIB.PAS")
            version = monitor.memory(symbols["magic"] + 2)[0]
            assert version in (symbols["object_ordinal_types"], symbols["object_ordinal_types"] + 1)
            run(monitor, "0102")
            original = fingerprint(monitor, symbols)
            publish_source(monitor, symbols, b"BANDFIX.PAS")
            compatible = fingerprint(monitor, symbols)
            assert compatible != original
            run(monitor, "0103")
            rejected_replacement(monitor, symbols, b"BANDBAD.PAS", symbols["err_link"], compatible)
            assert monitor.memory(symbols["link_error_reason"]) == bytes((symbols["export_signature_changed"],))
            rejected_replacement(monitor, symbols, b"BANDSIG.PAS", symbols["err_syntax"], compatible)
            release(monitor, symbols)
            run(monitor, "0103")
            disk_action(monitor, symbols, symbols["key_save_dll"], b"BANDLIB.RPD", "DLL SAVED")

        def reload_saved_provider(monitor, symbols):
            enter(monitor, symbols)
            disk_action(monitor, symbols, symbols["key_load_library"], b"BANDLIB.RPD", "DLL LOADED")
            run(monitor, "0103")
            release(monitor, symbols)
            run(monitor, "0103")

        for workflow in (publish_provider, reload_saved_provider):
            run_monitor(disk, None, layout, workflow, reu_kib=reu_kib,
                        vice_args=(f"-{standard}",), log_directory=logs)
            if workflow is publish_provider:
                for filename in filenames:
                    disk_command(disk, "-delete", filename.lower() + ",s")
    print(f"{host} {standard.upper()} at {reu_kib} KiB published, replaced, rejected, and reloaded the ordinal DLL.")


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("products", type=Path)
    cli.add_argument("--host", choices=("standalone", "readyos"), default="standalone")
    cli.add_argument("--standard", choices=("pal", "ntsc"), default="pal")
    cli.add_argument("--reu-kib", type=int, default=256)
    args = cli.parse_args()
    verify(args.products.resolve(), args.host, args.standard, args.reu_kib)


if __name__ == "__main__":
    main()

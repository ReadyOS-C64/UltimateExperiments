"""Replay mixed ordinal, Record, and bounded-string DLLs in VICE."""

from argparse import ArgumentParser
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from acceptance_vice import enter, release, run
from ordinal_public_session_vice import PROVIDER, fingerprint
from readyos_vice import disk_action, disk_command, run_monitor, symbols_for, with_object_checksum


MIXED_PROVIDER = """unit MixLib;
interface
type Cell = record Flag: byte end;
     Band = 256..260;
function Value: word;
function Clamp(Input: Band): Band;
function Pick(Item: string[7]; Data: Cell): string[7];
implementation
function Clamp(Input: Band): Band;
begin Exit(Input + 1) end;
function Pick(Item: string[7]; Data: Cell): string[7];
begin
  if Data.Flag = 2 then Exit(Item + '!') else Exit(Item)
end;
function Value: word;
begin Exit(Clamp(257)) end;
end.
"""
MIXED_CONSUMER = """unit MixUse;
interface
function Score: word;
implementation
var Sample: MixLib.Cell = (2);
    Target: string[8];
function Score: word;
begin
  Target := MixLib.Pick('OK', Sample);
  Exit(Length(Target))
end;
end.
"""


def publish(monitor, symbols, filename, module_count):
    disk_action(monitor, symbols, 0x89, filename, "SOURCE LOADED")
    monitor.keyboard(b"\x85")
    monitor.wait_state(symbols["module_count"], bytes((module_count,)))
    monitor.wait_for("PUBLISHED")
    assert monitor.memory(symbols["last_error"]) == b"\0"


def install_corrupt_objects(disk, fixture, layout):
    disk_command(disk, "-read", "bandlib.rpd,s", fixture)
    valid = fixture.read_bytes()
    assert len(valid) == 514 and valid[256:259] == b"RP" + bytes((layout["object_ordinal_types"],))
    assert with_object_checksum(valid[:-2]) == valid
    # BandLib has no initialized state and its code is in the first page.
    def meta(name):
        return valid[256 + layout[name] - layout["meta"]]

    footer = meta("m_size") - 3
    assert 0 < footer < 256 and valid[footer] in (0, 1)
    extent = int.from_bytes(valid[footer + 1:footer + 3], "little")
    groups = meta("m_exports") + meta("m_imports")
    assert 0 < groups < extent < footer
    mask = footer - groups
    cases = (
        ("badflag.rpd", footer, 2),
        ("badmask.rpd", mask, valid[mask] | 0x80),
    )
    for name, offset, value in cases:
        invalid = bytearray(valid[:-2])
        invalid[offset] = value
        fixture.write_bytes(with_object_checksum(invalid))
        disk_command(disk, "-write", fixture, name + ",s")


def verify(products, host, standard, reu_kib, *, drive_traps=False):
    layout = symbols_for(products / host / "probe.prg")
    logs = products / "ordinal-compatibility-logs" / f"{host}-{standard}-{reu_kib}"
    logs.mkdir(parents=True, exist_ok=True)
    vice_args = (f"-{standard}",)
    if drive_traps:
        vice_args += ("+drive8truedrive", "-trapdevice8")
    with TemporaryDirectory(prefix="rp-ordinal-compatibility-") as directory:
        folder = Path(directory)
        disk = folder / "test.d81"
        fixture = folder / "payload"
        copyfile(products / "runtimepascal.d81", disk)
        for name, source in (
            ("bandlib.pas", PROVIDER), ("mixlib.pas", MIXED_PROVIDER), ("mixuse.pas", MIXED_CONSUMER),
        ):
            fixture.write_bytes(source.replace("\n", "\r").encode("ascii"))
            disk_command(disk, "-write", fixture, name + ",s")

        def publish_mixed(monitor, symbols):
            enter(monitor, symbols)
            save = symbols["key_save_dll"]
            publish(monitor, symbols, b"BANDLIB.PAS", 1)
            disk_action(monitor, symbols, save, b"BANDLIB.RPD", "DLL SAVED")
            publish(monitor, symbols, b"MIXLIB.PAS", 2)
            version = monitor.memory(symbols["magic"] + 2)[0]
            assert version in (symbols["object_ordinal_types"], symbols["object_ordinal_types"] + 1)
            run(monitor, "0102")
            disk_action(monitor, symbols, save, b"MIXLIB.RPD", "DLL SAVED")
            publish(monitor, symbols, b"MIXUSE.PAS", 3)
            run(monitor, "0003")
            release(monitor, symbols)
            run(monitor, "0003")
            disk_action(monitor, symbols, save, b"MIXUSE.RPD", "DLL SAVED")

        def load_mixed_and_reject_malformed(monitor, symbols):
            enter(monitor, symbols)
            load = symbols["key_load_library"]
            disk_action(monitor, symbols, load, b"BANDLIB.RPD", "DLL LOADED")
            run(monitor, "0102")
            before = fingerprint(monitor, symbols)
            for name in (b"BADFLAG.RPD", b"BADMASK.RPD"):
                error = symbols["err_cache"]
                disk_action(monitor, symbols, load, name, f"ERROR ${error:02X}")
                assert monitor.memory(symbols["last_error"]) == bytes((error,))
                assert fingerprint(monitor, symbols) == before
                run(monitor, "0102")
            disk_action(monitor, symbols, load, b"MIXUSE.RPD", "DLL LOADED")
            run(monitor, "0003")

        run_monitor(disk, None, layout, publish_mixed, reu_kib=reu_kib,
                    vice_args=vice_args, log_directory=logs)
        install_corrupt_objects(disk, fixture, layout)
        for name in ("bandlib.pas", "mixlib.pas", "mixuse.pas"):
            disk_command(disk, "-delete", name + ",s")
        run_monitor(disk, None, layout, load_mixed_and_reject_malformed, reu_kib=reu_kib,
                    vice_args=vice_args, log_directory=logs)
    print(f"{host} {standard.upper()} at {reu_kib} KiB ran mixed DLLs and rejected resealed invalid ordinal trailers.")


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("products", type=Path)
    cli.add_argument("--host", choices=("standalone", "readyos"), default="standalone")
    cli.add_argument("--standard", choices=("pal", "ntsc"), default="pal")
    cli.add_argument("--reu-kib", type=int, default=256)
    cli.add_argument("--drive-traps", action="store_true")
    args = cli.parse_args()
    verify(args.products.resolve(), args.host, args.standard, args.reu_kib, drive_traps=args.drive_traps)


if __name__ == "__main__":
    main()

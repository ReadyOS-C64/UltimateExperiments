"""Exercise an independent application on stock BASIC and the Precog launcher."""

import argparse
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from readyos_vice import disk_command, run_monitor, symbols_for
from vice import ROOT


DEFAULT_DISK = ROOT / "local" / "readyos-v0.5-d81.d81"
SOURCE = ROOT / "examples/apps/reu-demo.asm"
FAST_DRIVE = ("+drive8truedrive", "-trapdevice8")


def assemble(folder, name, hosted):
    image = folder / f"{name}.prg"
    subprocess.run([os.environ.get("ACME", "acme"), f"-Drp_app_hosted={int(hosted)}",
                    "-f", "cbm", "-l", image.with_suffix(".sym"), "-o", image,
                    SOURCE], cwd=ROOT, check=True)
    return image


def package(base, work, launch, standalone):
    image = work / "applib.d81"
    subprocess.run([os.environ.get("C1541", "c1541"), "-format",
                    "applib,01", "d81", image], check=True, capture_output=True)
    config = work / "apps.cfg"
    disk_command(base, "-read", "apps.cfg,s", config)
    header, section, _ = config.read_bytes().partition(b"[APPS]\r")
    assert section and b"RUNAPPFIRST=\r" in header
    header = header.replace(b"RUNAPPFIRST=\r", b"RUNAPPFIRST=APPDEMO\r")
    config.write_bytes(header + section
                       + b"8:APPDEMO:INDEPENDENT APP\r"
                       b"APP LIBRARY DEMONSTRATION\r")
    for name in ("preboot", "showcfg", "boot", "launcher"):
        target = work / name
        disk_command(base, "-read", f"{name},p", target)
        disk_command(image, "-write", target, name)
    disk_command(image, "-write", config, "apps.cfg,s")
    disk_command(image, "-write", launch, "appdemo")
    disk_command(image, "-write", standalone, "appstand")
    return image


def basic_run(monitor, filename):
    monitor.wait_for("READY.", last_line=True)
    monitor.keyboard(b'LOAD"' + filename + b'",8\r')
    monitor.wait_for("LOADING")
    monitor.wait_for("READY.", last_line=True)
    monitor.keyboard(b"RUN\r")


def standalone(monitor, symbols):
    basic_run(monitor, b"APPSTAND")
    monitor.wait_for("APP REU OK")
    assert monitor.memory(symbols["demo_failed"]) == b"\0"
    assert monitor.memory(symbols["rp_reu_limit"]) == b"\2"
    assert monitor.memory(symbols["demo_bank"]) == b"\0"
    assert monitor.memory(symbols["demo_second_bank"]) == b"\1"
    assert monitor.memory(symbols["rp_reu_slot_banks"], 2) == b"\xff\xff"


def standalone_no_reu(monitor, symbols):
    basic_run(monitor, b"APPSTAND")
    monitor.wait_for("APP NO REU")
    monitor.wait_for("READY.", last_line=True)
    assert monitor.memory(symbols["rp_reu_initialized"]) == b"\0"


def readyos(monitor, symbols):
    basic_run(monitor, b"PREBOOT")
    monitor.wait_for("APP COLD - CTRL-B SUSPENDS")
    token = monitor.memory(symbols["rp_os_token"])
    assert token != b"\0"
    own_bank = monitor.memory(symbols["demo_bank"])[0]
    snapshot = monitor.memory(symbols["rp_reu_snapshot_bank"])[0]
    control = monitor.memory(symbols["rp_os_control"])[0]
    assert own_bank > control and own_bank != snapshot
    monitor.keyboard(b"\x02")
    monitor.wait_for("READY OS")
    monitor.wait_state(symbols["rp_os_token"], b"\0")
    monitor.keyboard(b"\r")
    monitor.wait_for("APP RESUMED AND RELEASED")
    assert monitor.memory(symbols["rp_os_token"]) == token
    assert monitor.memory(symbols["demo_cold_count"], 4) == b"\1\1\1\0"
    assert monitor.memory(symbols["rp_reu_slot_banks"]) == b"\xff"


def readyos_full(monitor, symbols):
    basic_run(monitor, b"PREBOOT")
    monitor.wait_for("APP NEEDS A FREE REU BANK")
    monitor.keyboard(b"\x02")
    monitor.wait_for("READY OS")
    monitor.wait_state(symbols["rp_os_token"], b"\0")
    monitor.keyboard(b"\r")
    monitor.wait_for("APP RESUMED WITH REU TAIL")
    assert monitor.memory(symbols["demo_cold_count"], 4) == b"\1\1\1\0"


def test(base):
    (ROOT / "build").mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="rp-applib-") as temporary:
        work = Path(temporary)
        basic_image = assemble(work, "standalone", False)
        hosted_image = assemble(work, "readyos", True)
        disk = package(base, work, hosted_image, basic_image)
        basic_symbols = symbols_for(basic_image)
        hosted_symbols = symbols_for(hosted_image)
        hosted_symbols["readyos_token"] = hosted_symbols["rp_os_token"]
        run_monitor(disk, None, basic_symbols, standalone, reu_kib=128,
                    vice_args=FAST_DRIVE)
        run_monitor(disk, None, basic_symbols, standalone_no_reu, reu_kib=128,
                    vice_args=(*FAST_DRIVE, "+reu"))
        run_monitor(disk, None, hosted_symbols, readyos, reu_kib=256,
                    vice_args=FAST_DRIVE)
        run_monitor(disk, None, hosted_symbols, readyos_full, reu_kib=128,
                    vice_args=FAST_DRIVE)
    print("Independent app passed BASIC REU detection and ownership, and ReadyOS cold launch, "
          "suspend, resume, release and exhaustion.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--readyos-base", type=Path, default=DEFAULT_DISK)
    test(cli.parse_args().readyos_base.resolve())

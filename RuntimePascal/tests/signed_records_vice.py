"""Run the existing packaged Pascal and Assembly workflows on the signed-record D81."""

from argparse import ArgumentParser
from os import environ
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

import acceptance_vice
from combined_vice import reload, verify
from readyos_vice import ROOT, run_monitor, symbols_for


TARGETS = {"standalone": ("standalone", 128), "bankless": ("readyos", 128), "backed": ("readyos", 1024)}


def run_target(products, target):
    host, reu = TARGETS[target]
    symbols = symbols_for(products / host / "probe.prg")
    image = products / "runtimepascal.d81"
    standard = environ.get("RP_TEST_STANDARD", "pal")

    def logged_monitor(disk, app, layout, workflow, **options):
        def exercise(monitor, addresses):
            return workflow(monitor, addresses)

        exercise.__name__ = f"signed_{target}_{standard}_{workflow.__name__}"
        options["vice_args"] = (*options.get("vice_args", ()), f"-{standard}")
        return run_monitor(disk, app, layout, exercise, **options)

    def pascal_demo(monitor, addresses):
        verify(monitor, addresses, bankless=target == "bankless")

    with TemporaryDirectory(prefix="rp-signed-record-regression-") as temporary:
        disk = Path(temporary) / image.name
        copyfile(image, disk)
        logged_monitor(disk, None, symbols, pascal_demo, reu_kib=reu)
        logged_monitor(disk, None, symbols, reload, reu_kib=reu)
        print(f"{target} {standard} {reu} KiB passed Pascal arrays, pointers, replacement, and dependency reload",
              flush=True)
        copyfile(image, disk)
        original_monitor = acceptance_vice.run_monitor
        try:
            acceptance_vice.run_monitor = logged_monitor
            acceptance_vice.assembly_package(disk, symbols, reu)
        finally:
            acceptance_vice.run_monitor = original_monitor
        print(f"{target} {standard} {reu} KiB passed the complete packaged Assembly workflow", flush=True)


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--products", type=Path, default=ROOT / "build/signed-records")
    cli.add_argument("--target", choices=TARGETS, help="run one target instead of all three")
    args = cli.parse_args()
    for target in (args.target,) if args.target else TARGETS:
        run_target(args.products, target)


if __name__ == "__main__":
    main()

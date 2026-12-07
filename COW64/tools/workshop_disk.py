"""Drive the native C64 compiler from VICE to prepare the workshop disk."""

from pathlib import Path
import sys


BUILD = Path(__file__).resolve().parents[1] / "build"
sys.path.insert(0, str(BUILD.parents[1] / "RuntimePascal" / "tests"))
from readyos_vice import run_monitor, symbols_for


PROMPT = "SOURCE .MOO (RETURN EXITS):"
RUN_PROMPT = "LOAD AND RUN IT (Y/N)?"
DRIVE_ARGS = ("-pal", "-drive8type", "1541", "+reu")


def compile_file(monitor, source, target, result=RUN_PROMPT):
    monitor.wait_for(PROMPT, last_line=True)
    monitor.keyboard(f"{source}\r{target}\r".encode("ascii"))
    monitor.wait_for(result, timeout=50 if source == "PASTURE.MOO" else 12,
                     last_line=result == RUN_PROMPT)


def build_game(monitor, _):
    compile_file(monitor, "PASTURE.MOO", "PASTURE")
    # Reload through drive 8 so the emulated drive finishes the save before
    # the harness terminates VICE and the disk is handed to c1541.
    monitor.keyboard(b"Y")
    monitor.wait_for("SPACE / FIRE TO HOP THE FENCE!", timeout=20)


def main():
    disk = Path(sys.argv[1]).resolve()
    run_monitor(disk, disk, {}, build_game, vice_args=DRIVE_ARGS, log_directory=BUILD)


if __name__ == "__main__":
    main()

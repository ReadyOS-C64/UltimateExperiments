"""Assemble the enhanced Edit overlay against a linked Runtime Pascal host."""

import argparse
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]
EDITOR_IMPORTS = (
    "hosted", "window", "load_stage", "source", "source_cpu_limit", "ptr", "aux",
    "phase_scratch", "edit_length", "edit_cursor", "source_changed",
    "source_filename", "max_filename",
    "source_diagnostic", "source_error_offset", "source_limit_page", "park_source_pairs",
    "key_edit", "key_update_source", "key_edit_error", "key_run_export",
    "key_editor_find_next", "find_shell_command", "editor_find_capacity",
    "editor_find_text", "editor_find_length", "last_error", "run_high", "run_type",
    "type_procedure", "type_word", "export_source_lo", "desktop_editor_top",
    "desktop_editor_result",
)


def build_editor_overlay(runtime_symbols, output, source_root=ROOT):
    symbols = {
        name: int(address, 16)
        for name, address in re.findall(
            r"^\s*(\w+)\s*=\s*\$([\da-fA-F]+)", runtime_symbols.read_text(), re.MULTILINE
        )
    }
    missing = sorted(set(EDITOR_IMPORTS) - symbols.keys())
    if missing:
        raise ValueError(f"Runtime Pascal editor imports are missing: {', '.join(missing)}")
    output = output.resolve()
    editor_symbols = output.with_suffix(".sym")
    with TemporaryDirectory(prefix="rp-edit-stock-") as temporary:
        wrapper = Path(temporary) / "editor.asm"
        wrapper.write_text(
            "!cpu 6510\n"
            + "".join(f"{name} = ${symbols[name]:x}\n" for name in EDITOR_IMPORTS)
            + '* = window\n!source "src/editor.asm"\n'
            + '!if * > load_stage { !error "Editor overlaps its row workspace" }\n'
            + '!if editor_scratch_end > export_source_lo { !error "Editor locals overlap export locations" }\n'
        )
        subprocess.run(
            [os.environ.get("ACME", "acme"), "-Deditor_ide=1", "-f", "plain", "--strict-segments",
             "-l", editor_symbols, "-o", output, wrapper],
            cwd=source_root, check=True,
        )
    return editor_symbols


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("symbols", type=Path, help="symbols for the target Runtime Pascal host")
    parser.add_argument("output", type=Path, help="raw Edit overlay output")
    args = parser.parse_args()
    build_editor_overlay(args.symbols, args.output)


if __name__ == "__main__":
    main()

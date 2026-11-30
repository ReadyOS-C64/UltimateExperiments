"""Stage the guard-only V123/V124 preflight on exact signed host sources."""

from pathlib import Path
from runpy import run_path
from shutil import copyfile

HERE = Path(__file__).resolve().parent


def configure(stage, readyos, *, probe=False):
    guard_link = run_path(str(HERE / "ordinal_guard_link.py"))
    guard_link["configure_guard_link"](stage, readyos, probe=probe, split=True)
    replace = guard_link["replace"]
    source = stage / "src"
    for name in ("ordinal-guard-footer.asm", "ordinal-guard-validate.asm", "ordinal-guard-link-gate.asm"):
        copyfile(HERE / name, source / name)
    codec = source / "schemaimage.asm"
    if readyos:
        replace(codec, "    record_schema_work = $7e60\n", "    record_schema_work = $7ef0\n")
    replace(codec, ".locate:\n", """.locate:
    lda magic+2
    cmp #object_ordinal_types
    bcc .record
    jsr open_ordinal_guard_footer
    bcc +
    rts
+   bne .record
    ldx #0
    stx signature_layout_root_count
    stx signature_layout_next_anonymous
    jmp validate_signature_groups
.record:
""")
    with codec.open("a") as output:
        output.write('\n!source "src/ordinal-guard-footer.asm"\n')

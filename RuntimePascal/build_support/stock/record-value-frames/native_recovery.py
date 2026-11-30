"""Reserve an app-bank extent for Pascal overflow keys on ReadyOS."""


def replace(path, original, updated):
    source = path.read_text()
    if source.count(original) != 1:
        raise ValueError(f"{path.name} has an unexpected native recovery layout")
    path.write_text(source.replace(original, updated))


def configure_readyos_key_backing(stage):
    main = stage / "src" / "main.asm"
    replace(main, "qualified_native_reu = $3200", """call_key_spill_reu = $3200
call_key_spill_dirty = $80
call_key_spill_bytes = overflow_call_end-module_ram
qualified_native_reu = $3500""")
    replace(main, "qualified_native_end = qualified_native_stage+qualified_native_bytes+$100",
            """native_recovery_reu = call_key_spill_reu
native_recovery_bytes = qualified_native_reu+qualified_native_bytes-native_recovery_reu
qualified_native_end = qualified_native_stage+native_recovery_bytes+$100
!if call_key_spill_reu+call_key_spill_bytes > qualified_native_reu {
    !error "Pascal call keys cross the qualifier exchange"
}
!if native_recovery_reu < asm_abi_snapshot_ram-$1000+$200 {
    !error "Pascal call keys cross the named string index or the ABI prefix"
}""")
    packer = stage / "tools" / "pack_boot.py"
    replace(packer,
            '    begin = symbols["qualified_native_reu"] - (symbols["asm_abi_snapshot_ram"] - 0x1000)\n'
            '    size = symbols["qualified_native_bytes"]',
            '    recovery = symbols.get("native_recovery_reu", symbols["qualified_native_reu"])\n'
            '    begin = recovery - (symbols["asm_abi_snapshot_ram"] - 0x1000)\n'
            '    size = symbols.get("native_recovery_bytes", symbols["qualified_native_bytes"])')

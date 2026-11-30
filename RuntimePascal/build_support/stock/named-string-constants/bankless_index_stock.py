"""Build the one-page bankless candidate and its displaced ABI companion."""

from pack_boot import checked_header


PAGE_BYTES = 256
ABI_BOOT_SEED = 4
ABI_PAGE_OFFSET = PAGE_BYTES
INDEX_WORKER_BYTES = 174
ABI_COMPANION = "RPNABI"


def abi_recovery_page(image, layout):
    prg = image.read_bytes()
    origin = int.from_bytes(prg[:2], "little") - 2

    def seed_word(name):
        low = prg[layout[f"boot_seed_{name}_lo"] - origin + ABI_BOOT_SEED]
        high = prg[layout[f"boot_seed_{name}_hi"] - origin + ABI_BOOT_SEED]
        return low | (high << 8)

    seed = seed_word("source") - origin
    end = ABI_PAGE_OFFSET + PAGE_BYTES
    if not 0 <= seed <= len(prg) - end:
        raise ValueError("ABI bootstrap seed lies outside the packed ReadyOS program")
    if (seed_word("length") != layout["asm_abi_token_bytes"]
            or layout["asm_abi_token_bytes"] < end
            or int.from_bytes(prg[seed:seed+2], "little") != layout["asm_abi_ram"]):
        raise ValueError("ABI bootstrap descriptor and packed stream disagree")
    reu = layout["asm_abi_snapshot_ram"] - 0x1000 + ABI_PAGE_OFFSET
    if reu % PAGE_BYTES or reu + PAGE_BYTES > layout["qualified_native_reu"]:
        raise ValueError("Displaced ABI page overlaps the bankless qualifier loan")
    return reu, prg[seed+ABI_PAGE_OFFSET:seed+end]


def seal_named_index_page(worker, reader):
    if len(worker) > INDEX_WORKER_BYTES:
        raise ValueError("Named index code crosses its recovery reader")
    return checked_header(worker.ljust(INDEX_WORKER_BYTES, b"\0") + reader, PAGE_BYTES, 0)

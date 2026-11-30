    named_string_code = (Path(__file__).resolve().parent.parent /
                         "named-string-worker.bin").read_bytes()
    target = symbols["named_string_worker_ram"]
    end = target + len(named_string_code)
    if len(named_string_code) != symbols["named_string_worker_bytes"] or not 0x033C <= target < end <= 0x03FC:
        raise ValueError("Named string worker exceeds its fixed tape-buffer loan")
    encode_cold_block = pack_boot_block if hosted else pack_block
    cpu_blocks.append((target, end, struct.pack("<H", target) + encode_cold_block(named_string_code)))

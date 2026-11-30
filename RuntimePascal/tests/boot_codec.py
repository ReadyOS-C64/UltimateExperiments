"""Exercise bootstrap token boundaries with data outside the app images."""

from random import Random
from struct import pack

from bootstrap_codec import pack_boot_block, unpack_boot_stream_block
from phase_codec import BitWriter, MAX_DISTANCE, pack_block, unpack_stream_block


def unpack_block(packed):
    output, end = unpack_stream_block(packed)
    assert end == len(packed)
    return output


def check_output_order():
    from pack_boot import pack_boot

    load = 0x1000
    stream = 0x1010
    stage = 0x2000
    seed = bytes(range(6))
    images = seed * 3
    manifest = stream + len(images)
    symbols = {
        "boot_stream": stream, "boot_manifest": manifest, "end_boot_manifest": manifest + 18,
        "boot_stage": stage, "library_disk_limit": 0xC600,
    }

    def abi_fixture(target, unpacking_ram=stage, **extra_symbols):
        prefix = pack("<H", load) + bytes(stream - load)
        records = (pack("<HHH", destination, stream + index * len(seed), len(seed))
                   for index, destination in enumerate((stream, unpacking_ram, target)))
        return pack_boot(prefix + images + b"".join(records),
                         {**symbols, "boot_stage": unpacking_ram, **extra_symbols})

    # The third block's output can touch the last consumed byte.
    block_header = 2
    third_input = stream + len(seed) + block_header + len(pack_boot_block(seed))
    low_destination = third_input - len(seed)
    packed = abi_fixture(low_destination)
    end = load - 2 + len(packed)
    assert abi_fixture(low_destination, end)
    assert abi_fixture(stage)      # The Run seed transfers before CPU install.
    try:
        abi_fixture(low_destination + 1)
    except ValueError as error:
        assert "overlaps unread input" in str(error)
    else:
        raise AssertionError("Bootstrap accepted an output over unread bytes")
    try:
        abi_fixture(low_destination, end - 1)
    except ValueError as error:
        assert "overlaps unpacking RAM" in str(error)
    else:
        raise AssertionError("Bootstrap accepted a launch image over unpacking RAM")

    # A safe higher-RAM block can consume enough tokens to make a
    # formerly blocked low destination available.
    destinations = (stream, stage, low_destination + 1, stage + 0x10)
    prefix = pack("<H", load) + bytes(stream - load)
    records = b"".join(pack("<HHH", target, stream + i * len(seed), len(seed))
                       for i, target in enumerate(destinations))
    packed = pack_boot(prefix + seed * 4 + records,
                       {**symbols, "boot_manifest": manifest + len(seed),
                        "end_boot_manifest": manifest + len(seed) + len(records)})
    position = third_input - load + 2
    assert packed[position:position + 2] == pack("<H", destinations[3])
    _, position = unpack_boot_stream_block(packed, position + 2)
    assert packed[position:position + 2] == pack("<H", destinations[2])

    high = {"app_high_ram": 0xCA00, "app_high_end": 0xD000}
    assert abi_fixture(high["app_high_ram"], **high)
    for destination in (0xC9FF, high["app_high_end"] - len(seed) + 1):
        try:
            abi_fixture(destination, **high)
        except ValueError as error:
            assert "leaves the app" in str(error)
        else:
            raise AssertionError("Bootstrap accepted a block crossing app-managed high RAM")


def check_in_place_order():
    from pack_boot import check_in_place

    source = b"x" * 256
    block = pack("<H", 0x4000) + pack_block(source)
    assert check_in_place(block, 0x4100, 0x4000) == source
    try:
        check_in_place(block, 0x4000, 0x4000)
    except ValueError as error:
        assert "overlaps unread input" in str(error)
    else:
        raise AssertionError("In-place expansion overwrote the next token")


def known_copy(distance, length):
    """Exercise exact offsets and lengths independently of the match search."""
    initial = bytes((index & 255) for index in range(256))
    writer = BitWriter()
    writer.length(256)
    writer.data.extend(initial)

    def copy(offset, count):
        writer.bit(1)
        writer.length((offset - 1) // 128 + 1)
        writer.data.append(((offset - 1) % 128) * 2)
        writer.length(count - 1 or 256, len(writer.data) - 1)

    expected = bytearray(initial)
    while len(expected) < distance:
        count = min(256, distance - len(expected))
        copy(256, count)
        expected.extend(initial[:count])
    copy(distance, length)
    for _ in range(length):
        expected.append(expected[-distance])
    writer.bit(0)               # literal after copy
    writer.length(1)
    writer.data.append(0xcd)
    expected.append(0xcd)
    writer.bit(0)               # repeat after literal
    writer.length(length)
    for _ in range(length):
        expected.append(expected[-distance])
    writer.bit(1)
    writer.length(256)
    assert unpack_block(writer.data) == expected


def main():
    random = Random(6502)
    repeat = b"compiler overlay" * 20
    cases = [bytes(range(256)), bytes(range(256)) * 3, b"A" * 6000,
             random.randbytes(8192), repeat + random.randbytes(400) + repeat]
    cases.extend(random.randbytes(length) for length in (1, 126, 127, 128, 253, 254, 255, 256, 257))
    for data in cases:
        assert unpack_block(pack_block(data)) == data
        fast = pack_boot_block(data)
        decoded, end = unpack_boot_stream_block(fast)
        assert decoded == data and end == len(fast)
    # Initial distance one needs only a single literal before the repeat.
    assert len(pack_block(b"A" * 257)) == 6
    for distance in (1, 128, 129, 256, 257, 2048, 2049, MAX_DISTANCE):
        for length in (1, 2, 3, 255, 256):
            known_copy(distance, length)
    try:
        unpack_block(pack_block(b"A" * 256)[:-1])
    except ValueError as error:
        assert "Truncated compressed block" in str(error)
    else:
        raise AssertionError("Accepted a truncated compressed block")
    check_output_order()
    check_in_place_order()
    print(f"Bootstrap and phase codecs: {len(cases)} round trips, copy boundaries, and output order passed")


if __name__ == "__main__":
    main()

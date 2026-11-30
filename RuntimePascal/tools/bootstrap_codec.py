"""Fast byte-token encoding for cold CPU helper images."""

from collections import defaultdict
import struct

TRIPLE_END = 0x40
LITERAL_LIMIT = 31
SHORT_DISTANCE = 2048
SHORT_LENGTH = 10


def pack_boot_block(data):
    """Choose the smallest sequence of literal runs and backward copies."""
    positions = defaultdict(list)
    previous_pair = {}
    pair_distances = []
    triple_distances = []
    matches = []
    for start in range(len(data)):
        pair_distance = 0
        if start + 2 <= len(data):
            pair = data[start:start + 2]
            previous = previous_pair.get(pair)
            if previous is not None and start - previous <= 64:
                pair_distance = start - previous
            previous_pair[pair] = start
        pair_distances.append(pair_distance)
        prefix = data[start:start + 3]
        short = (0, 0)
        long = (0, 0)
        triple_distance = 0
        if len(prefix) == 3:
            if positions[prefix]:
                nearest = start - positions[prefix][-1]
                if nearest <= 32:
                    triple_distance = nearest
            limit = min(66, len(data) - start)
            for previous in reversed(positions[prefix]):
                distance = start - previous
                length = 3
                while length < limit and data[previous + length] == data[start + length]:
                    length += 1
                if distance <= SHORT_DISTANCE and min(length, SHORT_LENGTH) > short[0]:
                    short = (min(length, SHORT_LENGTH), distance)
                if (distance > SHORT_DISTANCE or length > SHORT_LENGTH) and length > long[0]:
                    long = (length, distance)
                if length == limit and (short[0] == min(limit, SHORT_LENGTH)
                                        or distance > SHORT_DISTANCE):
                    break
            positions[prefix].append(start)
        matches.append((short, long))
        triple_distances.append(triple_distance)

    costs = [0] * (len(data) + 1)
    choices = [(0, 0)] * len(data)
    for start in range(len(data) - 1, -1, -1):
        limit = min(LITERAL_LIMIT, len(data) - start)
        best_cost = float("inf")
        choice = (0, 0)
        for length in range(limit, 0, -1):
            cost = 1 + length + costs[start + length]
            if cost < best_cost:
                best_cost, choice = cost, (length, 0)
        for cost_of_match, (limit, distance) in enumerate(matches[start], 2):
            for length in range(limit, 2, -1):
                cost = cost_of_match + costs[start + length]
                if cost < best_cost:
                    best_cost, choice = cost, (length, distance)
        if pair_distances[start] and 1 + costs[start + 2] < best_cost:
            best_cost, choice = 1 + costs[start + 2], (2, pair_distances[start])
        if triple_distances[start] and 1 + costs[start + 3] < best_cost:
            best_cost, choice = 1 + costs[start + 3], (3, triple_distances[start])
        costs[start] = best_cost
        choices[start] = choice

    packed = bytearray()
    start = 0
    while start < len(data):
        length, distance = choices[start]
        if distance == 0:
            packed.append(length)
            packed.extend(data[start:start + length])
        elif length == 2:
            packed.append(128 - distance)
        elif length == 3 and distance <= 32:
            packed.append(TRIPLE_END - distance)
        elif distance <= SHORT_DISTANCE and length <= SHORT_LENGTH:
            tag = 0x80 | (((-distance >> 8) & 7) << 3) | (length - 3)
            packed.extend((tag, -distance & 0xff))
        else:
            packed.append(0xc0 | (length - 3))
            packed.extend(struct.pack(">h", -distance))
        start += length
    packed.append(0)
    return packed


def unpack_boot_stream_block(data, cursor=0, *, input_address=None, output_address=0):
    output = bytearray()

    def read_byte():
        nonlocal cursor
        if cursor == len(data):
            raise ValueError("Truncated bootstrap block")
        byte = data[cursor]
        cursor += 1
        return byte

    def write_byte(byte):
        if input_address is not None and output_address + len(output) >= input_address + cursor:
            raise ValueError("In-place output overlaps unread input")
        output.append(byte)

    while tag := read_byte():
        if tag <= LITERAL_LIMIT:
            for _ in range(tag):
                write_byte(read_byte())
            continue
        if tag < 128:
            length, end = (3, TRIPLE_END) if tag < TRIPLE_END else (2, 128)
            distance = end - tag
        else:
            high = read_byte() if tag & 64 else 0xf8 | (tag >> 3 & 7)
            distance = 65536 - (high * 256 + read_byte())
            length = (tag & (63 if tag & 64 else 7)) + 3
        if distance > len(output):
            raise ValueError("Bootstrap copy starts before the block")
        for _ in range(length):
            write_byte(output[-distance])
    return output, cursor



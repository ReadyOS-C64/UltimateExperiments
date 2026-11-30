"""Pack overlays in forward ZX02 format (https://github.com/dmsc/zx02)."""

from typing import NamedTuple, Optional

MAX_RUN = 256
MAX_DISTANCE = 255 * 128
LENGTH_BITS = tuple(2 * value.bit_length() - 1 for value in range(257))
LITERAL_BITS = tuple(1 + LENGTH_BITS[length] + 8 * length for length in range(257))
COPY_STATES = 24
MATCHES_PER_LENGTH = 20


def find_matches(data):
    pairs = {}
    last_byte = {}
    for start, value in enumerate(data):
        matches = []
        if value in last_byte and start - last_byte[value] <= MAX_DISTANCE:
            matches.append((1, 1, start - last_byte[value]))
        last_byte[value] = start
        stop = min(len(data) - start, MAX_RUN)
        if stop >= 2:
            candidates = pairs.setdefault(data[start:start + 2], [])
            # The nearest match is cheap, but another distance can be
            # cheaper to repeat later. Keep a few choices for each length.
            use_count = [0] * (stop + 1)
            for prior in reversed(candidates):
                distance = start - prior
                if distance > MAX_DISTANCE:
                    break
                length = 2
                while length < stop and data[prior + length] == data[start + length]:
                    length += 1
                first = None
                for width in range(2, length + 1):
                    if use_count[width] < MATCHES_PER_LENGTH:
                        if first is None:
                            first = width
                        use_count[width] += 1
                    elif first is not None:
                        matches.append((first, width - 1, distance))
                        first = None
                if first is not None:
                    matches.append((first, length, distance))
                if use_count[stop] >= MATCHES_PER_LENGTH:
                    break
            candidates.append(start)
        yield matches


class Run(NamedTuple):
    cost: int
    length: int
    distance: int
    kind: str
    previous: Optional["Run"]


def save_run(states, distance, cost, length, kind, previous):
    incumbent = states.get(distance)
    if incumbent is None or cost < incumbent.cost:
        states[distance] = Run(cost, length, distance, kind, previous)


def choose_runs(data):
    """Search by position, keeping several last distances for repeat copies."""
    size = len(data)
    copies = [{} for _ in range(size + 1)]
    repeats = [{} for _ in range(size)]
    literals = [None] * (size + 1)
    copies[0][1] = Run(0, 0, 1, "start", None)
    for start, matches in enumerate(find_matches(data)):
        best_copies = sorted(copies[start].values(), key=lambda run: run.cost)[:COPY_STATES]
        copies[start].clear()
        literal = literals[start]
        best = best_copies[0] if best_copies else None
        if literal and (best is None or literal.cost <= best.cost):
            best = literal
        if start and best:
            for shortest, longest, distance in matches:
                header = 8 + LENGTH_BITS[(distance - 1) // 128 + 1]
                for length in range(shortest, longest + 1):
                    cost = best.cost + header + LENGTH_BITS[length - 1 or MAX_RUN]
                    save_run(copies[start + length], distance, cost, length, "copy", best)

        stop = min(MAX_RUN, size - start)
        for distance, previous in repeats[start].items():
            length = 1
            while length < stop and data[start + length] == data[start + length - distance]:
                length += 1
            for count in range(1, length + 1):
                cost = previous.cost + 1 + LENGTH_BITS[count]
                save_run(copies[start + count], distance, cost, count, "repeat", previous)
        repeats[start].clear()

        # A literal can lead to a new distance from the cheapest path or
        # retain a distance that already matches at its next position.
        for index, previous in enumerate(best_copies):
            distance = previous.distance
            for length in range(1, stop + 1):
                end = start + length
                can_repeat = end < size and data[end] == data[end - distance]
                if can_repeat or index == 0:
                    cost = previous.cost + LITERAL_BITS[length]
                    if can_repeat:
                        save_run(repeats[end], distance, cost, length, "literal", previous)
                    if index == 0 and (literals[end] is None or cost < literals[end].cost):
                        literals[end] = Run(cost, length, distance, "literal", previous)

    options = list(copies[size].values())
    if literals[size]:
        options.append(literals[size])
    if not options:
        raise ValueError("Cannot encode this block with the available copy distances")
    run = min(options, key=lambda candidate: candidate.cost)
    ordered = []
    while run.previous is not None:
        ordered.append(run)
        run = run.previous
    return reversed(ordered)


class BitWriter:
    def __init__(self):
        self.data = bytearray()
        self.mask = 0
        self.index = 0

    def bit(self, value):
        if not self.mask:
            self.index = len(self.data)
            self.data.append(0)
            self.mask = 128
        if value:
            self.data[self.index] |= self.mask
        self.mask >>= 1

    def length(self, value, embedded=None):
        if embedded is not None:
            if value == 1:
                return
            self.data[embedded] |= 1
        for position in range(value.bit_length() - 2, -1, -1):
            if embedded is None:
                self.bit(1)
            embedded = None
            self.bit(value & (1 << position))
        self.bit(0)

    def run(self, data, start, run):
        if start:
            self.bit(run.kind == "copy")
        if run.kind == "copy":
            offset = run.distance - 1
            self.length(offset // 128 + 1)
            self.data.append((offset % 128) * 2)
            self.length(run.length - 1 or MAX_RUN, len(self.data) - 1)
        else:
            self.length(run.length)
            if run.kind == "literal":
                self.data.extend(data[start:start + run.length])


def pack_block(data):
    if not data:
        raise ValueError("Cannot pack an empty image")
    writer = BitWriter()
    start = 0
    for run in choose_runs(data):
        writer.run(data, start, run)
        start += run.length
    writer.bit(1)
    writer.length(MAX_RUN)
    return bytes(writer.data)


def unpack_stream_block(data, cursor=0, *, input_address=None, output_address=0):
    """Decode a block and optionally enforce safety for forward in-place expansion."""
    reservoir = 0
    mask = 0
    output = bytearray()

    def read_byte():
        nonlocal cursor
        if cursor == len(data):
            raise ValueError("Truncated compressed block")
        byte = data[cursor]
        cursor += 1
        return byte

    def read_bit():
        nonlocal reservoir, mask
        if not mask:
            reservoir = read_byte()
            mask = 128
        bit = bool(reservoir & mask)
        mask >>= 1
        return bit

    def read_length(continuation):
        value = 1
        while continuation:
            value = value * 2 + read_bit()
            if value > MAX_RUN:
                raise ValueError("Compressed length exceeds 256")
            continuation = read_bit()
        return value

    def write_byte(byte):
        if input_address is not None and output_address + len(output) >= input_address + cursor:
            raise ValueError("In-place output overlaps unread input")
        output.append(byte)

    distance = 1
    read_literals = True
    new_offset = False
    while True:
        if read_literals:
            length = read_length(read_bit())
            for _ in range(length):
                write_byte(read_byte())
        else:
            if new_offset:
                high = read_length(read_bit())
                if high == MAX_RUN:
                    return output, cursor
                low = read_byte()
                distance = (high - 1) * 128 + low // 2 + 1
                length = read_length(low & 1) % MAX_RUN + 1
            else:
                length = read_length(read_bit())
            if distance > len(output):
                raise ValueError("Compressed copy starts before the block")
            for _ in range(length):
                write_byte(output[-distance])
        new_offset = read_bit()
        read_literals = not new_offset and not read_literals

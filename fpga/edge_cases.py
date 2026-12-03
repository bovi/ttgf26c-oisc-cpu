"""Directed FlipJump RAM images. Addresses in instruction tuples are bit addresses."""


def image(instructions):
    """Pack (PC, flip address, jump address) tuples at arbitrary bit offsets."""
    data = bytearray((max(pc for pc, _, _ in instructions) + 32 + 7) // 8)
    for pc, flip, jump in instructions:
        instruction = flip | jump << 16
        for i in range(32):
            if instruction >> i & 1:
                bit = pc + i
                data[bit // 8] |= 1 << (bit % 8)
    return data


def patched_jumps():
    # Visit every instruction alignment twice. Across the two passes, the
    # 16 self-patches hit every bit position in a jump word and SRAM byte.
    gates = [256 + 64 * i + (i + i // 8) % 8 for i in range(16)]
    signature = [1, 0, 0, 1, 0, 1, 1, 0]
    program = [(0, 120, gates[0])]
    for i, pc in enumerate(gates):
        if i % 2 == 0:
            destination = gates[i + 1]
        else:
            destination = 1536 + 32 * (i // 2)
            following = gates[i + 1] if i + 1 < len(gates) else 31
            program.append((destination, 32 + signature[i // 2], following))
        program.append((pc, pc + 16 + i, destination ^ (1 << i)))
    return image(program), signature


def edge_cases():
    program, signature = patched_jumps()
    yield "16 jump-bit patches at all eight fetch alignments", program, [], signature

    # Byte 63 ends in 0b11. Its low two address-line partners lie *before*
    # the marker instruction, so even the one-byte separation is observable.
    for line in range(13):
        marker = 63 * 8
        partner = (63 ^ (1 << line)) * 8
        program = [(0, partner, marker)]
        if line < 2:
            program.append((marker, 32, 0))
            expected = [0]
        else:
            # Only the partner's output operand should change from 32 to 33.
            program.extend([(marker, 32, partner), (partner, 32, partner)])
            expected = [0, 1]
        yield f"SRAM address line A{line}", image(program), [], expected

    # At PC 32, bit 53 is bit 5 of the jump word. The input update must
    # precede the flip of that same bit and both must precede the jump fetch.
    for bit in (0, 1):
        program = [(0, 120, 32), (32, 53, 256), (256, 32, 0), (288, 33, 0)]
        yield f"PC 32 sample then complement input {bit}", image(program), [bit], [1 - bit]

    # At PC 53 the input bit is the low bit of the flip operand itself. The
    # instruction must emit according to the value fetched before sampling.
    for bit in (0, 1):
        before = 1 - bit
        program = [(0, 120, 53), (53, 32 + before, 31)]
        yield f"PC 53 fetch before sampling {bit}", image(program), [bit], [before]
    yield "PC 54 excludes input", image([(0, 120, 54), (54, 33, 31)]), [], [1]

    # If execution continues at the forbidden address 31, the trap there
    # will sample an unexpected input and emit a second output bit.
    program = [(0, 96, 128), (128, 33, 31), (31, 32, 0)]
    yield "jump to 31 halts before input trap", image(program), [], [1]

    # A self-jump may execute again when its flip falls inside its body.
    # First flip at +31 changes the jump to PC 128, second restores bit 15.
    high = 128 + (1 << 15)
    program = [(0, 96, 128), (128, 159, high), (high, 33, 0)]
    yield "live self-jump at offset +31", image(program), [], [1]
    program = [(0, 33, 128), (128, 160, 128)]
    yield "inert self-jump at offset +32", image(program), [], [1]

    # Flip both ends of RAM. The operand fetched at 65531 straddles the
    # boundary: toggling bit 65535 clears bit 4, toggling bit 0 sets bit 5.
    # Both writes are needed to turn its operand from 17 into 33 (emit one).
    # Its jump word shares the bootstrap's bits 11..26, encoding 64 << 5.
    program = image([(0, 0, 64), (64, 65535, 65531), (2048, 32, 31)])
    program.extend(bytes(8192 - len(program)))
    program[-1] = 17 << 3
    yield "flips at both ends of RAM feed wrapped operand", program, [], [1, 0]

    # The loader resets the CPU before each case, even with zero bytes to
    # write. A retained program toggles its marker back on the second boot.
    program = image([(0, 128, 128), (128, 32, 31)])
    yield "first boot toggles stored operand", program, [], [1]
    yield "reset restarts with retained operand", b"", [], [0]

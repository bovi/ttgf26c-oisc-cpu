#!/usr/bin/env python3
"""Qualify the FlipJump CPU and its SPI RAM peer over board A's 115200-baud UART."""

import argparse
from contextlib import contextmanager
from itertools import product
from math import gcd
import os
from pathlib import Path
import select
import sys
import termios
import time
import tty

from edge_cases import edge_cases
from stability import stability_checkpoints


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
PROGRAMS = Path(__file__).resolve().parent
ACK = b"\xa5"


@contextmanager
def uart(path):
    with open(path, "r+b", buffering=0) as port:
        fd = port.fileno()
        saved = termios.tcgetattr(fd)
        try:
            tty.setraw(fd)
            attrs = termios.tcgetattr(fd)
            attrs[2] &= ~(termios.CRTSCTS | termios.CSTOPB)
            attrs[2] |= termios.CLOCAL | termios.CREAD
            attrs[4:6] = [termios.B115200, termios.B115200]
            termios.tcsetattr(fd, termios.TCSANOW, attrs)
            time.sleep(0.05)
            termios.tcflush(fd, termios.TCIFLUSH)
            yield fd
        finally:
            termios.tcsetattr(fd, termios.TCSANOW, saved)


def exchange(fd, request, count):
    if os.write(fd, request) != len(request):
        raise OSError("short UART write")
    reply = bytearray()
    deadline = time.monotonic() + 2
    while len(reply) < count:
        ready, _, _ = select.select([fd], [], [], max(0, deadline - time.monotonic()))
        if not ready:
            raise TimeoutError(f"command 0x{request[0]:02x} received {len(reply)}/{count} UART bytes")
        chunk = os.read(fd, count - len(reply))
        if not chunk:
            raise OSError("board A UART disconnected")
        reply.extend(chunk)
    return bytes(reply)


def acknowledge(fd, request, count=1):
    reply = exchange(fd, request, count)
    if reply != ACK * count:
        raise RuntimeError(f"command 0x{request[0]:02x} returned unexpected ACKs {reply.hex()}")


def load_program(fd, image):
    acknowledge(fd, b"\x10")
    for offset in range(0, len(image), 256):
        chunk = image[offset:offset + 256]
        request = bytearray(b"\x11\x00" * len(chunk))
        request[1::2] = chunk
        acknowledge(fd, request, len(chunk))


def check_program(fd, name, image, input_bits, expected, timeout=5, checkpoints=False):
    load_program(fd, image)
    packed = sum(bit << index for index, bit in enumerate(input_bits))
    acknowledge(fd, bytes([0x12, packed]))
    start = time.monotonic()
    last_output = start
    bits = []
    while True:
        status, taken, count, output = exchange(fd, b"\x13", 4)
        elapsed = time.monotonic() - start
        if checkpoints:
            # UO0 holds the most recently emitted bit. The program spaces
            # strobes apart so polling can check each one, including after
            # the FPGA wrapper's eight-bit capture register fills up.
            if count != len(bits):
                if count != len(bits) + 1 or count > len(expected):
                    raise RuntimeError(f"{name}: output counter jumped from {len(bits)} to {count}")
                bits.append(status & 1)
                if bits[-1] != expected[count - 1]:
                    raise RuntimeError(f"{name}: wrong bit at output {count}, observed {bits[-1]}")
                last_output = time.monotonic()
                if count % 8 == 0:
                    byte = sum(bit << i for i, bit in enumerate(bits[-8:]))
                    print(f"  checkpoint {count // 8}: 0x{byte:02x} at {elapsed:.2f} s", flush=True)
            if time.monotonic() - last_output > 55:
                raise TimeoutError(f"{name}: no output for 55 s after {len(bits)} bits")
        if status & 4:
            break
        if elapsed >= timeout:
            raise TimeoutError(f"{name} failed to halt, status=0x{status:02x}, inputs={taken}, outputs={count}")
        # At 12 MHz successive soak bits can be only 65 ms apart.
        time.sleep(0.005 if checkpoints else 0.01)
    if not checkpoints:
        bits = [(output >> index) & 1 for index in range(min(count, 8))]
    if taken != len(input_bits) or count != len(expected) or bits != expected:
        raise RuntimeError(f"{name} took {taken}/{len(input_bits)} inputs, emitted {count} bits {bits}, expected {expected}")
    result = f"{count} verified bits" if checkpoints else str(bits)
    print(f"PASS {name}  halted, inputs={taken}, outputs={result}, elapsed={elapsed:.3f} s", flush=True)


def branch_image():
    image = bytearray(8192)

    def word(address, value):
        for i in range(16):
            bit = (address + i) % 65536
            mask = 1 << (bit % 8)
            if (value >> i) & 1:
                image[bit // 8] |= mask
            else:
                image[bit // 8] &= ~mask

    # The jump word at 65532 wraps. Its upper 12 bits are shared with the
    # first instruction's flip operand (0x1018), yielding destination 384.
    word(0, 0x1018)
    word(16, 101)
    word(101, 126)  # Flip bit 9 of this instruction's own jump: 769 -> 257.
    word(117, 769)
    word(257, 33)   # Emit 1, then execute at the top of physical RAM.
    word(273, 65516)
    word(65516, 32)  # Emit 0. The last four bits of SRAM are zero.
    word(384, 33)   # Emit 1 and halt on a self-jump.
    word(400, 384)
    word(769, 32)   # A premature jump fetch would take this path instead.
    word(785, 769)
    return image


def smoke(fd):
    adder = (EXAMPLES / "half_adder.bin").read_bytes()
    for a, b in product(range(2), repeat=2):
        check_program(fd, f"half_adder({a},{b})", adder, [a, b], [a ^ b, a & b])
    check_program(fd, "self-modifying unaligned branch and wraparound", branch_image(), [], [1, 0, 1])

    program = (EXAMPLES / "gcd4.bin").read_bytes()
    for a, b in [(12, 9), (0, 15), (13, 8)]:
        check_gcd(fd, program, a, b)


def lsb_bits(value, width):
    return [(value >> index) & 1 for index in range(width)]


def check_gcd(fd, program, a, b):
    check_program(fd, f"gcd({a},{b})", program, lsb_bits(a, 4) + lsb_bits(b, 4), lsb_bits(gcd(a, b), 4))


def qualify(fd, suite):
    if suite in ("all", "smoke"):
        smoke(fd)
    if suite in ("all", "directed"):
        for case in edge_cases():
            check_program(fd, *case)
    if suite in ("all", "soak"):
        expected = [bit for byte in stability_checkpoints() for bit in lsb_bits(byte, 8)]
        check_program(fd, "2048-step LFSR soak", (PROGRAMS / "stability.bin").read_bytes(),
                      [], expected, timeout=420, checkpoints=True)
    if suite in ("all", "arithmetic"):
        fib = (PROGRAMS / "fibonacci.bin").read_bytes()
        for n in (0, 1, 13, 64, 255):
            a, b = 0, 1
            for _ in range(n):
                a, b = b, (a + b) & 255
            check_program(fd, f"fibonacci({n}) mod 256", fib, lsb_bits(n, 8), lsb_bits(a, 8), timeout=125)
        program = (EXAMPLES / "gcd4.bin").read_bytes()
        for a, b in product(range(16), repeat=2):
            if suite == "all" and (a, b) in ((12, 9), (0, 15), (13, 8)):
                continue  # Already exercised by the smoke suite.
            check_gcd(fd, program, a, b)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("uart_a", help="board A FTDI interface B UART path")
    parser.add_argument("--suite", choices=("all", "smoke", "directed", "soak", "arithmetic"),
                        default="all", help="select the programs to run (default: all)")
    args = parser.parse_args()
    with uart(args.uart_a) as fd:
        try:
            qualify(fd, args.suite)
        finally:
            failed = sys.exc_info()[0] is not None
            try:
                acknowledge(fd, b"\x14")  # Hold CPU reset and release the SPI pins.
            except (OSError, RuntimeError) as exc:
                if not failed:
                    raise
                print(f"Could not park board A: {exc}", file=sys.stderr)

# SPDX-License-Identifier: Apache-2.0
import os
from pathlib import Path

import cocotb
from cocotb.triggers import FallingEdge, Timer
from fpga.edge_cases import edge_cases


class Board:
    """Drive the tile pins and model byte-mode SPI SRAM."""

    def __init__(self, dut):
        self.dut = dut
        self.mem = bytearray(8192)
        self.frames = []
        self.frame = None
        self.clocks = 0
        self.idle = 0
        self.sck = 0
        self.miso = 0
        self.controls = 0
        self.inputs = []
        self.outputs = []
        self.half_period_ps = round(500_000_000_000 / int(os.environ["CPU_HZ"]))
        self.miso_return_ns = int(os.environ["MISO_RETURN_NS"])
        self.dut._log.info("CPU half-period %d ps, SCK falling to MISO valid %d ns",
                           self.half_period_ps, self.miso_return_ns)

    async def return_sram_bit(self, value):
        # Launch from the observed SCK edge. A late return must miss the
        # CPU's sampling edge even if MISO arrives during the following tick.
        await FallingEdge(self.dut.ram_sck)
        if self.miso_return_ns:
            await Timer(self.miso_return_ns, unit="ns")
        self.miso = value
        self.dut.uio_in.value = self.controls | self.miso

    async def tick(self):
        d = self.dut
        d.uio_in.value = self.controls | self.miso
        await Timer(self.half_period_ps, unit="ps")
        d.clk.value = 1
        await Timer(self.half_period_ps, unit="ps")
        pins = int(d.uio_out.value)
        sck = (pins >> 2) & 1
        if pins & 8:
            assert not sck
            self.idle += 1
            if self.frame is not None and not d.rst_n.value and self.clocks < 32:
                # Synchronous reset can release CS before a full command arrives.
                self.frame = None
            if self.frame is not None:
                assert self.clocks == 32
                command, address, data = self.frame >> 24, (self.frame >> 8) & 65535, self.frame & 255
                assert command in (2, 3) and address < len(self.mem)
                if command == 2:
                    self.mem[address] = data
                self.frames.append((command, address, data))
                self.frame = None
        else:
            if self.frame is None:
                assert not sck and self.idle >= 1
                if self.frames:
                    assert self.idle >= 8
                self.frame = self.clocks = self.idle = 0
            if sck and not self.sck:
                self.frame = (self.frame << 1) | ((pins >> 1) & 1)
                self.clocks += 1
                if self.clocks == 24:
                    self.address = self.frame & 65535
                    self.reading = self.frame >> 16 == 3
                    assert self.address < len(self.mem)
                if 24 <= self.clocks < 32 and self.reading:
                    bit = (self.mem[self.address] >> (31 - self.clocks)) & 1
                    cocotb.start_soon(self.return_sram_bit(bit))
        self.sck = sck
        status = int(d.uo_out.value)
        if status & 2:
            self.outputs.append(status & 1)
        if status & 8:
            assert self.inputs, "unexpected input request"
            self.inputs.pop(0)
            d.ui_in.value = self.inputs[0] if self.inputs else 0
        d.clk.value = 0
        return status

    async def reset(self, load=False):
        d = self.dut
        self.controls = 0x10 if load else 0
        d.ena.value = 1
        d.rst_n.value = 0
        d.ui_in.value = 0
        d.clk.value = 0
        await Timer(self.half_period_ps, unit="ps")
        for _ in range(5):
            await self.tick()
        assert int(d.uio_oe.value) == 0x0e
        d.rst_n.value = 1

    async def wait_pin(self, mask, high=True, limit=12000):
        for _ in range(limit):
            if bool(await self.tick() & mask) == high:
                return
        raise AssertionError(f"timed out waiting for pin mask {mask:#x} = {high}")

    async def load(self, image):
        await self.wait_pin(16)
        for b in image:
            self.dut.ui_in.value = b
            self.controls = 0x30
            await self.wait_pin(16, False)
            self.controls = 0x10
            await self.wait_pin(16)
        self.controls = 0
        assert self.mem[:len(image)] == image


@cocotb.test()
async def half_adder(dut):
    image = (Path(__file__).resolve().parents[1] / "examples/half_adder.bin").read_bytes()
    for first, second in ((0, 0), (0, 1), (1, 0), (1, 1)):
        board = Board(dut)
        if first == second == 1:
            await board.reset(load=True)
            await board.load(image)
            assert board.frames == [(2, i, data) for i, data in enumerate(image)]
        else:
            board.mem[:len(image)] = image
            await board.reset()
        board.inputs = [first, second]
        dut.ui_in.value = first
        await board.wait_pin(4)
        assert not board.inputs
        assert board.outputs == [first ^ second, first & second]
        frames = len(board.frames)
        for _ in range(100):
            assert await board.tick() & 4
        assert len(board.frames) == frames


def put_word(mem, address, word):
    for i in range(16):
        bit = (address + i) & 65535
        mask = 1 << (bit & 7)
        mem[bit >> 3] = (mem[bit >> 3] & ~mask) | (((word >> i) & 1) * mask)


@cocotb.test()
async def self_modified_branch_and_unaligned_fetch(dut):
    board = Board(dut)
    # The instruction at bit 101 flips bit 9 in its own jump word,
    # changing the target from 769 to 257 before jumping.
    put_word(board.mem, 0, 65535)
    put_word(board.mem, 16, 101)
    put_word(board.mem, 101, 101 + 16 + 9)
    put_word(board.mem, 117, 769)
    put_word(board.mem, 257, 65534)
    put_word(board.mem, 273, 257)
    await board.reset()
    await board.wait_pin(4)
    assert board.mem[8191] == 0xc0
    writes = [addr for op, addr, _ in board.frames if op == 2]
    assert writes == [8191, 126 // 8, 8191]


@cocotb.test()
async def euclidean_gcd(dut):
    board = Board(dut)
    image = (Path(__file__).resolve().parents[1] / "examples/gcd4.bin").read_bytes()
    board.mem[:len(image)] = image
    await board.reset()
    board.inputs = [(number >> bit) & 1 for number in (12, 9) for bit in range(4)]
    dut.ui_in.value = board.inputs[0]
    await board.wait_pin(4, limit=2000000)
    assert not board.inputs
    assert board.outputs == [1, 1, 0, 0]  # gcd(12, 9) = 3, LSB first


@cocotb.test()
async def architectural_edge_cases(dut):
    board = Board(dut)
    for name, image, inputs, expected in edge_cases():
        # The empty image case boots the preceding program's modified SRAM.
        board.mem[:len(image)] = image
        board.inputs = list(inputs)
        board.outputs.clear()
        await board.reset()
        dut.ui_in.value = inputs[0] if inputs else 0
        await board.wait_pin(4, limit=20000)
        assert not board.inputs, name
        assert board.outputs == expected, name

# SPDX-License-Identifier: Apache-2.0
import random

import cocotb
from cocotb.triggers import Timer

from test import Board, put_word

MEMORY_BITS = 1 << 16


def read_word(memory, address):
    value = 0
    for offset in range(16):
        bit = (address + offset) % MEMORY_BITS
        value |= ((memory[bit // 8] >> (bit % 8)) & 1) << offset
    return value


def make_program(seed):
    rng = random.Random(seed)
    memory = bytearray(rng.randbytes(MEMORY_BITS // 8))
    # Visit one instruction in the input window, then disjoint sites with random alignments.
    blocks = rng.sample(range(2, 505), rng.randint(8, 18))
    sites = [0, rng.randrange(38, 54)] + [64 * block + rng.randrange(8) for block in blocks]
    for index, pc in enumerate(sites):
        jump = sites[index + 1] if index + 1 < len(sites) else rng.randrange(32)
        kind = rng.randrange(5)
        if kind == 0:
            bit = rng.randrange(16)
            flip = pc + 16 + bit
            jump ^= 1 << bit  # Execution repairs this jump before fetching it.
        elif kind == 1:
            flip = pc + rng.randrange(16)
        elif kind == 2 and index > 1:
            flip = 32 + rng.randrange(2)
        else:
            flip = rng.randrange(32768, MEMORY_BITS)
        put_word(memory, pc, flip)
        put_word(memory, pc + 16, jump)
    return memory, rng.randrange(2)


def interpret(image, input_bit):
    memory = bytearray(image)
    writes, outputs, inputs = [], [], []
    pc = 0
    for steps in range(1, 100):
        flip = read_word(memory, pc)
        if pc <= 53 < pc + 32:
            memory[6] = (memory[6] & ~(1 << 5)) | (input_bit << 5)
            writes.append((6, memory[6]))
            inputs.append(input_bit)
        byte = flip // 8
        memory[byte] ^= 1 << (flip % 8)
        writes.append((byte, memory[byte]))
        if flip in (32, 33):
            outputs.append(flip & 1)
        jump = read_word(memory, pc + 16)
        if jump < 32 or (jump == pc and (flip - pc) % MEMORY_BITS >= 32):
            return memory, writes, outputs, inputs, steps
        pc = jump
    raise AssertionError("generated program did not halt")


@cocotb.test()
async def randomized_programs(dut):
    instruction_count = write_count = 0
    for seed in range(0xF126C000, 0xF126C040):
        image, input_bit = make_program(seed)
        memory, writes, outputs, inputs, steps = interpret(image, input_bit)
        assert inputs == [input_bit], seed
        board = Board(dut)
        board.mem[:] = image
        await board.reset()
        board.inputs = inputs.copy()
        dut.ui_in.value = input_bit
        await board.wait_pin(4, limit=90000)
        actual_writes = [(addr, data) for op, addr, data in board.frames if op == 2]
        assert actual_writes == writes, seed
        assert board.mem == memory, seed
        assert board.outputs == outputs and not board.inputs, seed
        instruction_count += steps
        write_count += len(writes)
    dut._log.info("64 programs completed with %d instructions and %d verified SRAM writes",
                  instruction_count, write_count)


@cocotb.test()
async def reset_during_transfer(dut):
    for write in (False, True):
        for phase in range(64):
            board = Board(dut)
            await board.reset(load=write)
            if write:
                await board.wait_pin(16)
                dut.ui_in.value = 0xc3
                board.controls = 0x30

            for _ in range(16):
                await board.tick()
                if board.frame is not None:
                    break
            assert board.frame is not None and board.clocks == 0
            for _ in range(phase):
                await board.tick()
            assert board.clocks == (phase + 1) // 2, (write, phase)

            # Only the final offset has already clocked a complete byte onto the bus.
            await board.reset(load=True)
            assert int(dut.uio_out.value) & 0x0c == 0x08
            expected = [(2, 0, 0xc3)] if write and phase == 63 else []
            assert [frame for frame in board.frames if frame[0] == 2] == expected

            # Restart the loader at zero and hold VALID high past write completion.
            await board.wait_pin(16)
            start = len(board.frames)
            data = 0x80 ^ phase
            dut.ui_in.value = data
            board.controls = 0x30
            await board.wait_pin(16, False)
            dut.ui_in.value = 0xff
            for _ in range(180):
                assert not (await board.tick() & 16)
            assert board.frames[start:] == [(2, 0, data)]
            board.controls = 0x10
            await board.wait_pin(16)

            dut.ena.value = 0
            await Timer(8, unit="ns")
            assert int(dut.uio_oe.value) == 0
            dut.rst_n.value = 0
            for _ in range(4):
                await board.tick()
            dut.ena.value = 1
            await Timer(8, unit="ns")
            assert int(dut.uio_oe.value) == 0x0e
            assert int(dut.uio_out.value) & 0x0c == 0x08

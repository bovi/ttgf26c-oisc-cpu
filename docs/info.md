## How it works

FlipJump has one instruction, consisting of a 16-bit flip address followed by a 16-bit jump address. Reset starts the program counter at bit zero. The CPU fetches the flip address, complements that bit in external SRAM, **then fetches the jump address**. A program can therefore change its own destination just before taking the jump.

Memory is shared by code and data. Bit addresses 0 through 65535 map to 8192 bytes, with bit 0 the least significant bit of byte 0. Instruction words are little-endian and may begin at any bit. Byte accesses wrap at the end of physical memory. A jump below bit 32 or a jump back to the current instruction with the flip outside its body halts the CPU after writeback. Reset restarts execution and preserves external RAM. Reload the initial program image to undo self-modifications.

For output, flipping bit 32 emits zero and flipping bit 33 emits one. Sample the output bit while output valid is high. For input, an instruction spanning bit 53 samples UI0 after fetching its flip operand and stores the input at bit 53 before executing the flip. The input-taken pulse acknowledges that sample. Each strobe lasts one CPU clock. The FlipJump standard library sends bytes least-significant bit first.

## How to test

Select the project on the demo board. Copy the repository's `examples/demoboard.py` and `examples/half_adder.bin` to the RP2040 MicroPython filesystem. Use ASIC control mode. In the following REPL example, `tt` is the demo-board object with the project selected.

```python
import demoboard
demoboard.run(tt, inputs=(1, 1))  # [0, 1] = sum 0, carry 1
demoboard.run(tt, inputs=(1, 0))  # [1, 0] = sum 1, carry 0
```

To calculate a greatest common divisor, also copy `examples/gcd4.bin` to the board. Supply the four bits of each number least-significant first. The software-stepped driver takes longer than a free-running ASIC clock.

```python
bits = [(n >> i) & 1 for n in (12, 9) for i in range(4)]
result = demoboard.run(tt, "gcd4.bin", bits, limit=3000000)
sum(bit << i for i, bit in enumerate(result))  # 3
```

The default driver manually clocks the ASIC and responds as SPI RAM from an 8 KiB RP2040 byte array. With external SRAM connected, pass `emulate=False` to upload the same image using the ASIC loader. The driver releases the bidirectional pins and holds the project in reset when it returns.

| Pins | Function |
| --- | --- |
| UI0–7 | Loader byte. UI0 supplies the next input bit while running. |
| UO0, UO1 | Output bit and output-valid strobe. |
| UO2, UO3, UO4 | Halted, input taken, loader ready. |
| UIO0, UIO1, UIO2, UIO3 | MISO into ASIC, MOSI out, SCK out, active-low CS out. |
| UIO4, UIO5 | Load mode and byte valid, driven by host. |

For an independent host, hold reset low for at least four rising clock edges with load mode already set and valid low. Release reset. While ready is high, present a byte and raise valid. When ready falls the byte has been captured. Lower valid and wait for ready to rise again after the SPI write. The first byte goes to address zero and each following byte advances the address by one. Supply up to 8192 bytes. Lower load mode with valid low to execute. For preloaded memory, hold load mode and valid low throughout reset. Drive both control inputs to defined levels.

## External hardware

Use a 3.3 V 23LC512-compatible SPI SRAM with 16-bit byte addresses. Connect common ground, chip select, clock, MOSI and MISO. Hold the SRAM's HOLD input high and pull CS high when the design is deselected. The ASIC uses SPI mode 0, MSB first, with a separate 0x03 read or 0x02 write transaction for each byte. Each transaction has 32 clock edges of each polarity. The documented 1 MHz project clock produces 500 kHz SCK and at least 8 µs with CS high between frames.

Michael Bell's PIO/DMA RP2040 emulator can also serve this bus at a free-running clock. Its PIO program expects MOSI, SCK and CS on consecutive GPIOs. On a separate Pico with the emulator's default pin configuration, connect UIO1 to GP2, UIO2 to GP3, UIO3 to GP4 and UIO0 to GP5. Use common ground and keep the demo-board RP2040's MISO driver disabled. Either load RAM through the ASIC or preload the emulator before releasing ASIC reset. The upstream emulator documents limitations on aborted SPI transactions, so reset at idle or restart the emulator after a mid-frame abort. [SPI RAM emulator](https://github.com/MichaelBell/spi-ram-emu)

On the standard TT RP2040 mapping, the corresponding onboard GPIOs are 22 (MOSI), 23 (SCK), 24 (CS) and 21 (MISO). The supplied MicroPython driver uses logical TT pins and works independently of a Pico SDK firmware build. [TT board pin mapping](https://tinytapeout.com/specs/pinouts/)

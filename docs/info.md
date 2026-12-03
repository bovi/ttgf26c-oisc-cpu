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

### GF26c QFN64 package pins

The GF26c package fixes the connection from each numbered lead to a shared Tiny Tapeout signal. Selecting a design determines how that signal is used. For example, pin 9 connects to UO0 for every design and carries a program output bit when FlipJump is selected. Directions below are from the chip's perspective with FlipJump selected. On a demo board, use the logical signal labels on the headers. [GF26c shuttle package map](https://github.com/TinyTapeout/tt-multiplexer/blob/4dcf93d/docs/INFO.md#gf180mcud-custom-pad-frame)

| QFN64 pin | Signal | Direction | FlipJump use |
|---|---|---|---|
| 1 | ctrl_ena | In | Enable the selected Tiny Tapeout project. |
| 2 | ctrl_sel_inc | In | Pulse to advance the shuttle's project address. |
| 3 | ctrl_sel_rst_n | In | Drive low to reset the project-selection counter to zero. Pin 49 resets the CPU itself. |
| 4–8 | Reserved | — | Reserved by the shuttle. |
| 9 | UO0 | Out | Program output bit. Sample on output valid. |
| 10 | UO1 | Out | Output valid, high for one CPU clock per bit. |
| 11 | UO2 | Out | Halted, high until the next CPU reset. |
| 12 | UO3 | Out | Input taken, high for one CPU clock. The sender can now advance UI0. |
| 13 | UO4 | Out | Loader ready. Present the next byte when high. |
| 14–16 | UO5–UO7 | Out | Driven low. |
| 17, 32, 51, 64 | VDD IO | Power | I/O supply. |
| 18–23, 25–30, 52–55, 57–62 | Analog I/O | — | Shared analog pads. FlipJump uses digital I/O only. |
| 24, 56 | Analog supply | Power | Supply for the shuttle's analog circuitry. |
| 31, 63 | VDD Core | Power | Core supply. |
| 33 | UIO0 | In | SPI MISO from SRAM data out. |
| 34 | UIO1 | Out | SPI MOSI to SRAM data in. |
| 35 | UIO2 | Out | SPI clock to SRAM, 500 kHz during transfers at a 1 MHz CPU clock. |
| 36 | UIO3 | Out | Active-low SRAM chip select. Pull high when the project releases it. |
| 37 | UIO4 | In | Load mode. Set before releasing reset. Lower to run the loaded program. |
| 38 | UIO5 | In | Loader byte valid. Assert with the byte on UI0–UI7, then release when ready falls. |
| 39–40 | UIO6–UIO7 | High impedance | Unused. |
| 41 | UI0 | In | Loader D0. During execution, supplies the next input bit. |
| 42–48 | UI1–UI7 | In | Loader bits D1–D7 in increasing pin order. |
| 49 | u_rst_n | In | Synchronous active-low CPU reset. External RAM retains its contents. |
| 50 | u_clk | In | CPU clock, nominally 1 MHz. |
| Exposed pad | GND | Ground | Ground connection for core, I/O and analog grounds. |

For an independent host, hold reset low for at least four rising clock edges with load mode already set and valid low. Release reset. While ready is high, present a byte and raise valid. When ready falls the byte has been captured. Lower valid and wait for ready to rise again after the SPI write. The first byte goes to address zero and each following byte advances the address by one. Supply up to 8192 bytes. Lower load mode with valid low to execute. For preloaded memory, hold load mode and valid low throughout reset. Drive both control inputs to defined levels.

## External hardware

Use a 3.3 V 23LC512-compatible SPI SRAM with 16-bit byte addresses. Connect common ground, chip select, clock, MOSI and MISO. Hold the SRAM's HOLD input high and pull CS high when the design is deselected. The ASIC uses SPI mode 0, MSB first, with a separate 0x03 read or 0x02 write transaction for each byte. Each transaction has 32 clock edges of each polarity. The documented 1 MHz project clock produces 500 kHz SCK and at least 8 µs with CS high between frames.

Michael Bell's PIO/DMA RP2040 emulator can also serve this bus at a free-running clock. Its PIO program expects MOSI, SCK and CS on consecutive GPIOs. On a separate Pico with the emulator's default pin configuration, connect UIO1 to GP2, UIO2 to GP3, UIO3 to GP4 and UIO0 to GP5. Use common ground and keep the demo-board RP2040's MISO driver disabled. Either load RAM through the ASIC or preload the emulator before releasing ASIC reset. The upstream emulator documents limitations on aborted SPI transactions, so reset at idle or restart the emulator after a mid-frame abort. [SPI RAM emulator](https://github.com/MichaelBell/spi-ram-emu)

On the standard TT RP2040 mapping, the corresponding onboard GPIOs are 22 (MOSI), 23 (SCK), 24 (CS) and 21 (MISO). The supplied MicroPython driver uses logical TT pins and works independently of a Pico SDK firmware build. [TT board pin mapping](https://tinytapeout.com/specs/pinouts/)

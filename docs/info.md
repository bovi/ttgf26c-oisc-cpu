## How it works

FlipJump has one instruction, consisting of a 16-bit flip address followed by a 16-bit jump address. Reset starts the program counter at bit zero. The CPU fetches the flip address, complements that bit in external SRAM, **then fetches the jump address**. A program can therefore change its own destination just before taking the jump.

Memory is shared by code and data. Bit addresses 0 through 65535 map to 8192 bytes, with bit 0 the least significant bit of byte 0. Instruction words are little-endian and may begin at any bit. Byte accesses wrap at the end of physical memory. A jump below bit 32 or a jump back to the current instruction with the flip outside its body halts the CPU after writeback. Reset restarts execution and preserves external RAM. Reload the initial program image to undo self-modifications.

For output, flipping bit 32 emits zero and flipping bit 33 emits one. Sample the output bit while output valid is high. For input, an instruction spanning bit 53 samples UI0 after fetching its flip operand and stores the input at bit 53 before executing the flip. The input-taken pulse acknowledges that sample. Each strobe lasts one CPU clock. The FlipJump standard library sends bytes least-significant bit first.

## How to test

Select FlipJump and put the demo board in ASIC control mode. Copy `examples/demoboard.py`, `examples/half_adder.bin` and `examples/gcd4.bin` to the root of the RP2040 MicroPython filesystem. The driver manually clocks the CPU and uses an 8 KiB byte array to emulate SPI RAM. At the REPL, `tt` is the demo-board object.

```python
import demoboard
demoboard.run(tt, inputs=(1, 1))  # [0, 1] = sum 0, carry 1
demoboard.run(tt, inputs=(1, 0))  # [1, 0] = sum 1, carry 0

bits = [(n >> i) & 1 for n in (12, 9) for i in range(4)]
result = demoboard.run(tt, "gcd4.bin", bits, limit=3000000)
sum(bit << i for i, bit in enumerate(result))  # 3
```

With a physical SRAM connected, pass `emulate=False` to load and run the same image. In both modes the driver releases the bidirectional pins and holds the CPU in reset when it returns.

### Load a program with an independent host

1. Set LOAD (UIO4) high and VALID (UIO5) low. Hold reset low for at least four rising clock edges, then release reset while the clock is low.
2. When READY (UO4) is high, drive the next byte on UI0–UI7 and raise VALID. Keep the byte stable until READY falls. Lower VALID, then wait for READY to rise after the SPI write.
3. Repeat for up to 8,192 bytes, starting at byte address zero. With VALID low, lower LOAD to execute from bit address zero. To run an image already in RAM, keep LOAD and VALID low throughout reset.

### Run with a continuous clock

The pre-silicon target is 12 MHz. Start board bring-up at 1 MHz. With a preloaded physical SRAM, hold LOAD and VALID low, release the RP2040 MISO driver and arm hardware capture for the single-clock I/O strobes. At 12 MHz each strobe lasts about 83 ns.

Stop the automatic clock, assert reset and drive the clock low. Issue at least four manual pulses with `tt.clock_project_once()`. Hold the clock low while releasing reset. Once the reset pin has settled high, use `tt.clock_project_PWM(12_000_000)` for the target speed and verify the reported frequency. Use `tt.clock_project_stop()` after halt. Repeat the reset sequence when reselecting FlipJump. [Demo-board clock controls](https://github.com/TinyTapeout/tt-micropython-firmware/blob/main/src/ttboard/demoboard.py)

## External hardware

Use a 3.3 V 23LC512-compatible SPI SRAM with 16-bit byte addresses and a common ground. Connect SRAM SO to UIO0, SI to UIO1, SCK to UIO2 and active-low CS to UIO3. Hold the SRAM’s HOLD pin high and pull CS high so that the SRAM is deselected when the project releases the pins.

The CPU uses SPI mode 0, MSB first. Each byte access has its own 32-clock frame with command 0x03 (read) or 0x02 (write). SCK runs at half the CPU clock during transfers. At 12 MHz this gives 6 MHz SCK and at least eight CPU clocks (about 667 ns) with CS high between frames. [Frequency qualification](https://github.com/bovi/ttgf26c-oisc-cpu/tree/main/docs/qualification/12mhz)

An external Pico running the PIO/DMA SPI RAM emulator can also serve memory while the CPU runs continuously. With its default configuration, connect UIO1, UIO2 and UIO3 to GP2, GP3 and GP4 respectively, and UIO0 to GP5. Share ground and release the demo-board RP2040’s MISO driver. Preload the emulator or use the ASIC loader. Reset at idle, or restart the emulator after a mid-frame abort. [SPI RAM emulator](https://github.com/MichaelBell/spi-ram-emu)

### GF26c QFN64 package pins

These package numbers are shared across GF26c projects. The functions and directions in the table apply when FlipJump is selected. Use the logical signal labels on the demo-board headers. [GF26c shuttle package map](https://github.com/TinyTapeout/tt-multiplexer/blob/4dcf93d/docs/INFO.md#gf180mcud-custom-pad-frame)

| Pin and signal | Function when FlipJump is selected |
|---|---|
| 9 · UO0 | Program output bit |
| 10 · UO1 | Output valid for one CPU clock |
| 11 · UO2 | Halted until CPU reset |
| 12 · UO3 | Input taken for one CPU clock |
| 13 · UO4 | Loader ready for a byte |
| 14–16 · UO5–UO7 | Outputs held low |
| 33 · UIO0 | MISO input from SRAM |
| 34 · UIO1 | MOSI output to SRAM |
| 35 · UIO2 | SCK output to SRAM |
| 36 · UIO3 | Active-low CS output to SRAM |
| 37 · UIO4 | LOAD input |
| 38 · UIO5 | VALID input |
| 39–40 · UIO6–UIO7 | Unused, high impedance |
| 41 · UI0 | Loader D0 or program input bit |
| 42–48 · UI1–UI7 | Loader inputs D1 through D7 |
| 49 · u_rst_n | Synchronous active-low CPU reset |
| 50 · u_clk | External CPU clock input |

Pins 1, 2 and 3 control project selection (enable, increment and active-low selection reset, respectively). Pins 4–8 are reserved. Pins 18–23, 25–30, 52–55 and 57–62 are shared analog I/O and unused by FlipJump. The package supplies are I/O on pins 17, 32, 51 and 64, analog on 24 and 56, and core on 31 and 63. The exposed pad is the common ground.

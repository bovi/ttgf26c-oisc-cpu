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
| 35 | UIO2 | Out | SPI clock to SRAM, 6 MHz during transfers at the 12 MHz design target. |
| 36 | UIO3 | Out | Active-low SRAM chip select. Pull high when the project releases it. |
| 37 | UIO4 | In | Load mode. Set before releasing reset. Lower to run the loaded program. |
| 38 | UIO5 | In | Loader byte valid. Assert with the byte on UI0–UI7, then release when ready falls. |
| 39–40 | UIO6–UIO7 | High impedance | Unused. |
| 41 | UI0 | In | Loader D0. During execution, supplies the next input bit. |
| 42–48 | UI1–UI7 | In | Loader bits D1–D7 in increasing pin order. |
| 49 | u_rst_n | In | Synchronous active-low CPU reset. External RAM retains its contents. |
| 50 | u_clk | In | CPU clock. The pre-silicon design target is 12 MHz. Use 1 MHz for initial board bring-up. |
| Exposed pad | GND | Ground | Ground connection for core, I/O and analog grounds. |

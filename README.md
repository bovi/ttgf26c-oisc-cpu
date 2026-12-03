# GF26c FlipJump CPU

A one-instruction processor for a 1×1 Tiny Tapeout GF180 tile. Each instruction flips one bit anywhere in 8 KiB of external writable memory, then jumps through the following 16-bit word. The CPU executes on the ASIC with either a physical 23LC512 SRAM or an RP2040 serving memory over SPI.

Two programs ship as assembly source and loadable RAM images. The 76-byte half-adder reads two input bits and emits sum and carry. The 4,640-byte GCD program uses the upstream standard library to compute the greatest common divisor of two numbers from 0 through 15. For inputs 12 and 9 it outputs 3 in about 0.55 seconds at 1 MHz in simulation. Both run through the same [demo-board driver](examples/demoboard.py). See the [datasheet](docs/info.md) for pins, loading, and board commands.

## Build a program

Using Python with the upstream FlipJump assembler installed, run the following from the repository root. The converter expands the assembler's segments and relative jump words into the little-endian byte layout used by the SRAM.

```sh
python -m pip install flipjump==1.5.0
fj --asm --no_stl -w 16 examples/half_adder.fj -o /tmp/half_adder.fjm
python tools/fjm_to_bin.py /tmp/half_adder.fjm /tmp/half_adder.bin
cmp /tmp/half_adder.bin examples/half_adder.bin
fj --asm -w 16 examples/gcd4.fj -o /tmp/gcd4.fjm
python tools/fjm_to_bin.py /tmp/gcd4.fjm /tmp/gcd4.bin
cmp /tmp/gcd4.bin examples/gcd4.bin
```

## Verify the design

With Icarus Verilog installed, run the pin-level tests inside a Python virtual environment.

```sh
python -m pip install -r test/requirements.txt
cd test
make
python -m cocotb_tools.check_results results.xml
```

The GF26c GDS workflow uses the 1×1 outline from Tiny Tapeout support tools, followed by shuttle precheck and gate-level simulation. [Workflow](.github/workflows/gds.yaml)

The local GF180 layout occupies 346.64 × 160.72 µm with 59.8% standard-cell utilization. Post-route timing met the 1 MHz constraint in all nine configured corners. RTL and powered gate-level simulations passed the same three pin-level tests.

The December 2026 ASIC build passed all 13 Tiny Tapeout prechecks. [Post-route metrics](docs/qualification/gf180-metrics.json) · [Precheck report](docs/qualification/gf180-precheck.md)

## Run on two iCEsticks

Board A runs the CPU at 1 MHz. Board B provides its 8 KiB of SPI RAM. Build both HX1K images with `make -C fpga`, or use the archived bitstreams from the 292-case hardware run. The bench guide covers wiring, flash backup and restoration, and running the tests through board A's UART. [Bench guide](docs/icestick-harness.md) · [Tested bitstreams and results](fpga/qualified/)

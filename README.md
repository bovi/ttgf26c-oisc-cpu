# GF26c FlipJump CPU

A 16-bit, one-instruction CPU for a single Tiny Tapeout GF180 tile. Each instruction flips one bit in 8 KiB of external SPI RAM, then reads its jump destination. Programs can modify their own instructions. To change programs after fabrication, upload a new RAM image through the chip’s byte loader. [Datasheet, pins and loader protocol](docs/info.md)

The **12 MHz CPU target** gives a **6 MHz SPI clock**. The routed ASIC passed setup and hold timing at all nine configured corners and all 13 Tiny Tapeout prechecks. Two iCEsticks running the CPU and an SPI memory peer passed all 292 hardware cases at 12 MHz. Characterization with a packaged chip and physical SRAM remains open. [ASIC timing and formal proof](docs/qualification/12mhz/README.md) · [FPGA qualification](docs/icestick-harness.md)

## Run a program

The half-adder reads two bits and emits sum and carry. The GCD example reads two four-bit integers and emits their greatest common divisor, least-significant bit first. Both include assembly source and a flat binary ready to load. The demo-board driver can emulate the SRAM on the RP2040 or upload to a physical 23LC512. [Examples](examples/) · [Demo-board instructions](docs/info.md#how-to-test)

To rebuild both images, run these commands from the repository root in a Python virtual environment.

```sh
python -m pip install flipjump==1.5.0
out=$(mktemp -d)
fj --asm --no_stl -w 16 examples/half_adder.fj -o "$out/half_adder.fjm"
fj --asm -w 16 examples/gcd4.fj -o "$out/gcd4.fjm"
for name in half_adder gcd4; do
    python tools/fjm_to_bin.py "$out/$name.fjm" "$out/$name.bin"
    cmp "$out/$name.bin" "examples/$name.bin"
done
```

## Build and verify

| Task | Source or instructions |
|---|---|
| Inspect the ASIC design | [FlipJump execution and byte loader](src/project.v) · [SPI SRAM controller](src/spi_ram_byte.v) |
| Simulate programs and SRAM timing | [RTL and gate-level tests](test/README.md) |
| Run on two iCEsticks | [FPGA wiring, build, flashing and test guide](docs/icestick-harness.md) |
| Build the Tiny Tapeout submission | [Project manifest](info.yaml) · [GDS, precheck and gate-test workflow](.github/workflows/gds.yaml) · [Datasheet workflow](.github/workflows/docs.yaml) |

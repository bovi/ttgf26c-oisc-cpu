# Pin-level simulation

From the repository root, install Icarus Verilog and use a Python virtual environment for the simulation dependencies.

```sh
python -m pip install -r test/requirements.txt
make -C test
python -m cocotb_tools.check_results test/results.xml
```

The standard suite exercises every half-adder input, the ASIC loader, self-modifying code, unaligned fetch, the GCD example and the 25 directed cases shared with the FPGA bench. Its byte-mode SRAM model checks SPI commands, addresses, frame length and chip-select recovery. Open `test/tb.fst` in a waveform viewer to inspect a run.

## Pre-tapeout regressions

Run the additional suite with `make -C test preflight MISO_RETURN_NS=70`. It runs 64 seeded programs against an independent interpreter, comparing every write, the final 8 KiB memory contents and the input/output bits. It also asserts reset at each of the 64 SPI half-cycle offsets during the first instruction read and the first loader write. These 128 cases check partial-frame handling, restart at byte zero, a stalled loader handshake and release of the output drivers on deselection.

## Gate simulation

The GF26c GDS workflow supplies the powered netlist and the GF180 standard-cell models. For a local gate simulation, set `PDK_ROOT` to the directory containing `gf180mcuD` and pass the absolute path of the powered netlist. The example uses the `run_dir` from the [ASIC build instructions](../docs/qualification/12mhz/README.md#reproduce-the-tile-timing).

```sh
netlist="$run_dir/base/final/pnl/tt_um_bovi_flipjump.pnl.v"
make -C test GATES=yes GATE_NETLIST="$netlist"
make -C test preflight GATES=yes GATE_NETLIST="$netlist" MISO_RETURN_NS=70
```

## Timing model

The default CPU clock comes from `clock_hz` in `info.yaml` (12 MHz). Set `CPU_HZ` in the make command to try another frequency. `MISO_RETURN_NS` is the delay from the tile's falling SCK edge to valid MISO. The default of 32 ns is the extended-temperature 23LC512 maximum. A 70 ns run adds a 38 ns allowance for the outbound and return paths combined.

The testbench checks CS setup and disable time (32 ns), CS hold after the last rising SCK (50 ns), SCK high and low widths (32 ns) and MOSI setup and hold (10 ns). These are digital checks at the simulated tile pins. The routed build, shuttle and pad models provide separate timing evidence. [23LC512 AC timing, tables 1-2 and 1-3](https://ww1.microchip.com/downloads/aemDocuments/documents/MPD/ProductDocuments/DataSheets/23A512-23LC512-512-Kbit-SPI-Serial-SRAM-with-SDI-and-SQI-Interface-20005155C.pdf#page=3)

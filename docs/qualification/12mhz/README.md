# FlipJump 12 MHz ASIC qualification

The GF180mcuD user tile meets its **12 MHz CPU clock** target, giving **6 MHz SCK** during external SRAM transfers. The routed design passed setup and hold at all nine configured process, voltage, temperature and interconnect corners. Worst setup slack was **+25.570 ns** and worst hold slack was **+0.197 ns**. The critical setup path runs from synchronous reset to program-counter bit 9 at 125 °C, 3.0 V and maximum wire parasitics. DRC, LVS, antenna and all 13 Tiny Tapeout prechecks passed. [Build metrics](metrics.json) · [Precheck results](precheck.md)

| Check | What was verified |
| --- | --- |
| Clock sweep | The same routing passed at 19 MHz with +1.008 ns of setup slack. At 20 MHz, 15 paths missed setup, with worst slack of −1.096 ns. Separate 20 and 24 MHz hardening runs also missed setup. [6–40 MHz sweep](frequency-sweep.csv) |
| Functional equivalence | After two rising reset edges, the RTL and final routed logical netlist match on all 24 output and direction bits for every subsequent clock and binary input sequence. [Formal proof and input hashes](equivalence/README.md) |
| SPI simulation | RTL and powered gate simulations passed with SRAM read-return delays of 32, 52 and 70 ns at 12 MHz. A 70 ns return failed at 16 MHz. [Pin-level tests](../../../test/README.md) |
| FPGA execution | The two-iCEstick bench passed 292 cases at 12 MHz using a second FPGA as SPI RAM. [Bench and hardware results](../../icestick-harness.md) |

## External SRAM timing

A read bit has one CPU period (83.333 ns) to return. Taking the worst tile SCK launch delay (7.431 ns), extended-temperature 23LC512 read delay (32 ns), and tile MISO setup requirement (2.058 ns) leaves **41.844 ns** for the remaining I/O path. The SRAM also needs 50 ns from the final rising SCK to rising CS. The cross-corner tile bound of 77.653 ns allows **27.653 ns** of adverse external skew. [Per-corner tile delays in ns](spi-budget.json) · [Microchip AC timing, pp. 3–4](https://ww1.microchip.com/downloads/aemDocuments/documents/MPD/ProductDocuments/DataSheets/23A512-23LC512-512-Kbit-SPI-Serial-SRAM-with-SDI-and-SQI-Interface-20005155C.pdf#page=3)

Routing from 47 sites in a GF26c shuttle snapshot and simulations of its bidirectional pad leave approximately **11 ns of read margin** at the modeled loading and 2 ns MISO transition. This estimate uses representative sites. Actual placement, package, board load and MISO slew determine the remaining margin. For first silicon, repeat the loader and program tests at 1, 6 and 12 MHz with a physical SRAM. At its pins, measure SCK rise/fall, high/low widths, final SCK-to-CS hold, MOSI setup/hold and SCK-to-MISO return. Capture the CPU's single-cycle I/O strobes in hardware. [Shuttle route estimates](shuttle-routes.md) · [Pad simulation](pad-spice.md)

## Reproduce the tile timing

The project build used LibreLane 3.0.14, OpenSTA 2.7.0 and GF180mcuD Ciel revision `54435919abffb937387ec956209f9cf5fd2dfbee`. The GDS workflow runs the shuttle build, precheck and gate tests on GitHub. To repeat the clock sweep locally, start at the repository root in the same hardening environment with Tiny Tapeout support tools available as `tt/` and `PDK_ROOT` set. [Project workflow](../../../.github/workflows/gds.yaml)

```bash
python3 tt/tt_tool.py --pdk gf180mcuD --create-user-config
mkdir -p runs
run_dir=$(mktemp -d "$PWD/runs/clock.XXXXXX")
mkdir -p "$run_dir/base" "$run_dir/20mhz"
librelane --manual-pdk -p gf180mcuD --force-run-dir "$run_dir/base" src/config_merged.json
state=("$run_dir"/base/*-openroad-stapostpnr/state_in.json)
librelane --manual-pdk -p gf180mcuD --only OpenROAD.STAPostPNR -i "${state[0]}" \
    -c CLOCK_PERIOD=50 --force-run-dir "$run_dir/20mhz" src/config_merged.json
```

Each sweep point uses input and output delays equal to 20% of the selected period. Inspect `timing__setup__ws`, `timing__hold__ws` and the violation counts in `final/metrics.json` for that run. The STA command can finish successfully with negative slack. To generate the SPI pin reports, repeat the STA command with a fresh output directory, `CLOCK_PERIOD=83.333` and `-c STA_EXTRA_CORNER_TCL_FILE="$PWD/docs/qualification/12mhz/spi-reports.tcl"`. [SPI report queries](spi-reports.tcl)

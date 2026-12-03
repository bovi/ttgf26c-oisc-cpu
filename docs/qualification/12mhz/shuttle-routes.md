# GF26c shuttle I/O timing at 12 MHz

The December 3, 2026 GF26c shuttle build contains 47 populated sites and uses buffer models for their timing boundaries. FlipJump is absent from this floorplan. The routed wiring provides an estimate for chip-level integration. The final tile position, driver slew, receiver load, package and board can change the result. [Shuttle revision](https://github.com/TinyTapeout/tinytapeout-gf-26c/tree/70fce62473539232970008668a4c37d7b26ffb79) · [GDS and timing reports](https://github.com/TinyTapeout/tinytapeout-gf-26c/actions/runs/47068474355/artifacts/15703537347)

The table gives the extrema across the 47 sites, rising and falling edges, three process corners and three sets of extracted wire parasitics. MISO includes the input pad receiver. For the three outputs, the archived netlist ties the pad's input enable (IE) high. The pad timing library provides the data-to-pad arc only with IE low. The **actual** output paths therefore end at the driver input A. The **proxy** column models IE low on those three pads and includes the resulting delay to the die pad. Both use the shuttle's 30 pF external load and 2 ns incoming transition. [Corner results in ns](shuttle-routes.tsv) · [Shuttle timing constraints](https://github.com/TinyTapeout/tt-multiplexer/blob/4dcf93d6446ba8779de2692de7325a7a2da04247/ol2/tt_top/signoff.sdc) · [Pad timing library](https://github.com/RTimothyEdwards/gf180mcu_ocd_io/blob/6e0e354a78793339a4a004a6d9c08990d0eee3e4/cells/bi_24t/gf180mcu_ocd_io__bi_24t__ss_125C_2v97.lib)

| Signal | Shuttle port | Actual path, min–max (ns) | Proxy path, max (ns) |
| --- | --- | ---: | ---: |
| MISO | pad_raw[37] → tile | 3.102–11.152 | 11.152 |
| MOSI | tile → GPIO 38 | 2.885–12.003 | 19.889 |
| SCK | tile → GPIO 39 | 2.913–11.960 | 19.787 |
| CS | tile → GPIO 40 | 2.815–11.972 | 19.744 |

## Read timing and signal edges

At 12 MHz the tile-level budget leaves **41.844 ns** for the outbound SCK path, the inbound MISO path and the external interconnect after allowing 32 ns for the extended-temperature 23LC512. Deducting 11.960 ns to the SCK driver input and 11.152 ns for the MISO return leaves **18.732 ns** for the actual SCK pad driver, interconnect and differences from the modeled conditions. Using the IE-low output proxy leaves **10.905 ns**. These estimates use the slower of both edge polarities. [Tile-level timing](spi-budget.json) · [23LC512 AC specifications, Tables 1-2 and 1-3](https://ww1.microchip.com/downloads/aemDocuments/documents/MPD/ProductDocuments/DataSheets/23A512-23LC512-512-Kbit-SPI-Serial-SRAM-with-SDI-and-SQI-Interface-20005155C.pdf#page=3)

The 23LC512 also needs CS low for at least 50 ns after the final rising SCK edge. The tile-level cross-corner budget leaves 27.653 ns for adverse SCK-to-CS skew. Subtracting the proxy's latest SCK arrival (19.787 ns) and crediting only its earliest CS arrival (5.437 ns) leaves **13.302 ns** for board skew and differences from the model. At 20 MHz the nominal CPU period alone equals the SRAM's entire hold requirement. [Tile-level timings](spi-budget.json) · [23LC512 timing diagram, Figure 1-2](https://ww1.microchip.com/downloads/aemDocuments/documents/MPD/ProductDocuments/DataSheets/23A512-23LC512-512-Kbit-SPI-Serial-SRAM-with-SDI-and-SQI-Interface-20005155C.pdf#page=4)

The slow-process, maximum-parasitic corner reproduced the shuttle report's 11.151889 ns MISO delay. Setting the MISO input transition to 5, 10 and 20 ns gave 11.781, 12.829 and 14.930 ns respectively. At 20 ns the proxy budget leaves 7.127 ns. The pad timing tables characterize transitions up to 1 ns, so OpenSTA extrapolates for all four cases, including the shuttle's 2 ns default. The SRAM data sheet measures timing at 50% of supply with 5 ns input edges and a 30 pF output load. It specifies a 20 ns maximum SCK rise or fall time and gives no separate maximum SO rise or fall time. The SCK output proxy predicts 4.12 ns rising and 3.33 ns falling at the die pad in this corner. Verify the edge rates, SCK-to-MISO read timing and final SCK-to-CS hold interval at the SRAM on the assembled board. [23LC512 AC specifications and waveforms](https://ww1.microchip.com/downloads/aemDocuments/documents/MPD/ProductDocuments/DataSheets/23A512-23LC512-512-Kbit-SPI-Serial-SRAM-with-SDI-and-SQI-Interface-20005155C.pdf#page=3)

## Reproducing the reports

Use OpenSTA 2.7.0. Download and unpack the GDS and macros artifacts from the pinned run into a scratch directory. Set `RUN_DIR` to the extracted `RUN_2026-12-03_08-46-23` directory and `MACRO_DIR` to `ol2/tt_top` from the macros artifact. Set `SHUTTLE_SDC` to the pinned shuttle SDC and `PDK_ROOT` to the directory containing `gf180mcuD`. Export all four variables. Use GF180MCU open_pdks revision `1689ac3f2dc763876eaf967227c7dfe831b031ae` including the standard-cell and OCD I/O libraries. The stored results use the standard-cell and pad Liberty tables from that revision. [Macros artifact](https://github.com/TinyTapeout/tinytapeout-gf-26c/actions/runs/47068474355/artifacts/15703128848) · [Shuttle build environment](https://github.com/TinyTapeout/tinytapeout-gf-26c/blob/70fce62473539232970008668a4c37d7b26ffb79/.github/workflows/gds.yaml) · [PDK source versions](https://github.com/fossi-foundation/open-pdks/blob/1689ac3f2dc763876eaf967227c7dfe831b031ae/gf180mcu/gf180mcu.json)

Run the following from the directory containing this report. Each log in the temporary directory gives the `data arrival time` under each `MEASURE` heading. The query uses the top, control and mux SPEF files for each RC corner. Each output starts at the matching dummy buffer Z across all 47 sites. MISO ends at the input of the matching dummy buffer across those same sites. [OpenSTA queries](shuttle-routes.tcl)

```sh
logs=$(mktemp -d)
for model in actual proxy; do
    for rc in min nom max; do
        for pvt in ff tt ss; do
            MODEL="$model" RC="$rc" PVT="$pvt" sta -exit shuttle-routes.tcl > "$logs/$model-$rc-$pvt.log" 2>&1
        done
    done
done
```

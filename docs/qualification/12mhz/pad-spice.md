# GF26c SCK and MISO pad simulation

At the slow 125 °C, 2.97 V corner, ngspice predicts **4.681 ns SCK rise and 3.650 ns fall** for the active shuttle pad with 33.717 pF lumped on its output. The 23LC512 allows 20 ns for each SCK transition. The device data sheet specifies a 0.1–0.9 VCC input pulse, 5 ns test edges, and a 0.5 VCC timing reference. The values below are pre-package simulation results. Board-level confirmation requires the waveform at the SRAM pins. [Microchip 23LC512, tables 1-2 and 1-3](https://ww1.microchip.com/downloads/aemDocuments/documents/MPD/ProductDocuments/DataSheets/23A512-23LC512-512-Kbit-SPI-Serial-SRAM-with-SDI-and-SQI-Interface-20005155C.pdf#page=3)

## SCK output

GF26c uses the bidirectional `gf180mcu_ocd_io__bi_24t` with its input receiver enabled even while driving SCK. Its Liberty file characterizes the output arc with the receiver disabled. The deck drives two copies of the pad identically, with `IE=1` for the active receiver and `IE=0` for the characterized reference. Both have `OE=1`, `CS=PD=PU=SL=0`, and both supply rails at 2.97 V. The reported max-RC/SS shuttle slews at the SCK pad’s A input were 3.729849 ns rising and 2.303164 ns falling, measured from 10% to 90%. The deck uses those linear edges and the reported 0.654114 pF load on the receiver output Y.

| Lumped SCK output load | A → PAD rise, IE=1 | A → PAD fall, IE=1 | A → PAD rise, IE=0 | A → PAD fall, IE=0 | PAD 10–90% rise, IE=1 | PAD 90–10% fall, IE=1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 30 pF | 6.838 ns | 6.960 ns | 6.838 ns | 6.959 ns | 4.263 ns | 3.335 ns |
| 33.717083 pF | 7.049 ns | 7.135 ns | 7.049 ns | 7.134 ns | 4.681 ns | 3.650 ns |

The 30 pF case applies the shuttle’s external load. The 33.717083 pF case explicitly applies the entire OpenSTA output load, including its modeled pad capacitance, on top of transistor capacitances. The larger load gives a conservative sensitivity check. Enabling the receiver changed the simulated 50% delays by less than 0.002 ns. The shuttle OpenSTA reference gave 7.828 ns rising and 7.781 ns falling with the receiver disabled. These run 0.78 ns and 0.65 ns slower than the SPICE reference, respectively. Reducing the SPICE maximum time step from 20 ps to 5 ps changed the larger-load results by less than 0.001 ns.

## MISO input

The receiver deck drives a prescribed waveform at PAD with the output driver disabled, input receiver enabled, and 0.606994 pF on Y from the routed MISO net. The table measures 50%-to-50% delay. The longest falling-edge case illustrates the sensitivity to an external SRAM’s output slew. The published Liberty input-slew grid ends at 1 ns. These transistor results provide independent data for the slower edges.

| MISO PAD 10–90% input slew | PAD → Y rising | PAD → Y falling |
| ---: | ---: | ---: |
| 1 ns | 2.607 ns | 2.627 ns |
| 2 ns | 2.673 ns | 2.948 ns |
| 5 ns | 2.570 ns | 3.939 ns |
| 10 ns | 2.138 ns | 5.312 ns |
| 20 ns | 0.941 ns | 7.767 ns |

Both decks use the upstream layout-extracted transistor netlist, slow MOS/resistor/diode/MOS-capacitor models, lumped signal loads, and ideal supplies. The netlist contains device geometry and omits distributed interconnect RC. Package and PCB propagation, ringing, supply noise, and chip-to-chip variation remain outside this experiment.

## Reproduction

Use ngspice 44.2 and the GF26c Ciel release `gf180mcu-1689ac3f2dc763876eaf967227c7dfe831b031ae`. Extract `gf180mcuD/libs.tech/ngspice` from its `common.tar.zst` into a PDK root. The release pins the OCD pad sources at `6e0e354a78793339a4a004a6d9c08990d0eee3e4` and GF primitive devices at `4d0b4cef59c7686fac5fd3f4c6fb41d251d1f90c`. [Shuttle workflow](https://github.com/TinyTapeout/tinytapeout-gf-26c/blob/70fce62473539232970008668a4c37d7b26ffb79/.github/workflows/gds.yaml) · [Ciel release](https://github.com/fossi-foundation/ciel-releases/releases/tag/gf180mcu-1689ac3f2dc763876eaf967227c7dfe831b031ae) · [Pinned PDK manifest](https://github.com/fossi-foundation/open-pdks/blob/1689ac3f2dc763876eaf967227c7dfe831b031ae/gf180mcu/gf180mcu.json)

Run from the repository root with `PDK_ROOT` set to the absolute path of the extracted PDK.

```sh
work=$(mktemp -d)
cp docs/qualification/12mhz/*-pad.spice "$work/"
cd "$work"
ln -s "$PDK_ROOT/gf180mcuD/libs.tech/ngspice" models
curl -fsSL -o pad.spice https://raw.githubusercontent.com/RTimothyEdwards/gf180mcu_ocd_io/6e0e354a78793339a4a004a6d9c08990d0eee3e4/netlist/layout/gf180mcu_ocd_io__bi_24t.spice
ngspice -b -o sck.log sck-pad.spice
sed 's/c_pad=33.717083p/c_pad=30p/' sck-pad.spice > sck-30pf.spice
ngspice -b -o sck-30pf.log sck-30pf.spice
for slew in 1 2 5 10 20; do
    sed "s/input_slew=2n/input_slew=${slew}n/" miso-pad.spice > "miso-${slew}ns.spice"
    ngspice -b -o "miso-${slew}ns.log" "miso-${slew}ns.spice"
done
grep -E '^(rise|fall|ref_).*=' *.log
```

Ngspice prints times in seconds. The simulated pad file’s SHA-256 is `f4a748f6545a92493a91434790d2a8838c121d93288b7f377c406a906fddad08`. The SHA-256 of the shuttle release’s `sm141064.ngspice` is `69a7ab877344a6d477fdd11440457f64e7ad88a624504a737a161da463de8bc8`.

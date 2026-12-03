# RTL and routed-netlist equivalence

Yosys 0.62 proved that all 24 bits of `uo_out`, `uio_out` and `uio_oe` agree between the RTL and the GF180 routed logical netlist on every cycle after two rising clock edges with `rst_n=0`. The two implementations may start with independent register contents. All later binary input sequences, including further resets and arbitrary SRAM responses, are covered. Use the datasheet’s four-clock reset sequence on a board. [Qualified input hashes](inputs.sha256) · [Bring-up instructions](../../../info.md)

The checker maps the 125 RTL flip-flops to the 136 routed flip-flops, including the CPU and SPI state encodings. For uninitialized data it requires equality when the value can affect behavior. The SAT base case establishes this relationship after reset. The induction step proves that each transition preserves it and produces equal outputs. Both proofs passed. A separate six-step trace reached an active SRAM read after reset. Inverting the MISO sampling flip-flop input in a copy of the netlist caused the induction step to fail. [Proof obligations](prove.ys)

## Repeat the proof

Use Python 3, Yosys 0.62 and the routed logical netlist from the 12 MHz tile build. After running the build commands in the timing report, `run_dir` points to the work directory containing `base/final/nl`. For an existing build, set `netlist` to its `final/nl/tt_um_bovi_flipjump.nl.v`. Set `PDK_ROOT` to the directory containing `gf180mcuD`. [Build instructions](../README.md#reproduce-the-tile-timing)

```sh
repo=$(git rev-parse --show-toplevel)
proof="$repo/docs/qualification/12mhz/equivalence"
netlist="$run_dir/base/final/nl/tt_um_bovi_flipjump.nl.v"
lib="$PDK_ROOT/gf180mcuD/libs.ref/gf180mcu_fd_sc_mcu7t5v0/lib/gf180mcu_fd_sc_mcu7t5v0__tt_025C_3v30.lib"
work=$(mktemp -d)
"$proof/run.sh" "$repo" "$netlist" "$lib" "$work/proof"
cmp "$work/proof/inputs.sha256" "$proof/inputs.sha256"
```

The runner writes the full Yosys logs and `read-cover.vcd` in the proof directory. The input hashes identify the qualified source files, unpowered routed netlist and typical standard-cell Liberty file. [Runner](run.sh)

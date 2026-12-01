# FlipJump simulation

Run `make` in this directory with Icarus Verilog and the packages in `requirements.txt`. The testbench drives the same pins in RTL and gate-level runs. Its byte-mode SPI slave checks commands, byte addresses, frame lengths, and CS recovery time.

The half-adder test covers all input pairs and loads its image through both the SRAM fixture and the ASIC loader. The self-modification test flips a bit in the executing instruction's jump operand, branches at a non-byte-aligned bit address, and writes to the top byte of SRAM. A third test runs the assembled Euclidean GCD program with inputs 12 and 9 and checks the four serial output bits.

The GF26c workflow supplies the netlist and GF180 standard-cell models for `make GATES=yes`.

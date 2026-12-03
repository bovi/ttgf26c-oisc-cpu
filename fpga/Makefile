BUILD := build
CPU := ../src/project.v ../src/spi_ram_byte.v

.PHONY: all
all: $(BUILD)/target.bin $(BUILD)/peer.bin

$(BUILD):
	mkdir -p $@

$(BUILD)/target.json: target.v $(CPU) | $(BUILD)
	yosys -ql $(BUILD)/target-synth.log -p 'synth_ice40 -top target -json $@' $^

$(BUILD)/peer.json: peer.v | $(BUILD)
	yosys -ql $(BUILD)/peer-synth.log -p 'synth_ice40 -top peer -json $@' $^

$(BUILD)/%.asc: $(BUILD)/%.json %.pcf
	nextpnr-ice40 --hx1k --package tq144 --freq 12 --seed 1 --json $< --pcf $*.pcf --asc $@ --log $(BUILD)/$*-route.log

$(BUILD)/%.bin: $(BUILD)/%.asc
	icepack $< $@

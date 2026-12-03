BUILD := build
CPU := ../src/project.v ../src/spi_ram_byte.v

.PHONY: all fast
all: $(BUILD)/target.bin $(BUILD)/peer.bin
fast: $(BUILD)/12mhz/target.bin $(BUILD)/12mhz/peer.bin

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

$(BUILD)/12mhz:
	mkdir -p $@

$(BUILD)/12mhz/target.json: target.v $(CPU) | $(BUILD)/12mhz
	yosys -ql $(BUILD)/12mhz/target-synth.log -DCPU_12MHZ -p 'synth_ice40 -top target -json $@' $^

$(BUILD)/12mhz/peer.json: peer_fast.v peer.v | $(BUILD)/12mhz
	yosys -ql $(BUILD)/12mhz/peer-synth.log -p 'synth_ice40 -top peer_fast -json $@' $^

$(BUILD)/12mhz/target.asc: ROUTE_MHZ := 12
$(BUILD)/12mhz/peer.asc: ROUTE_MHZ := 96
$(BUILD)/12mhz/%.asc: $(BUILD)/12mhz/%.json %.pcf Makefile
	nextpnr-ice40 --hx1k --package tq144 --freq $(ROUTE_MHZ) --seed 1 --json $< --pcf $*.pcf --asc $@ --log $(BUILD)/12mhz/$*-route.log

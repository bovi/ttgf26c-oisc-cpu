SIM ?= icarus
FST ?= -fst
TOPLEVEL_LANG ?= verilog
TOPLEVEL = tb
COCOTB_TEST_MODULES = test

SRC_DIR = $(CURDIR)/../src
PROJECT_SOURCES = project.v spi_ram_byte.v
export PYTHONPATH := $(abspath ..):$(PYTHONPATH)
export CPU_HZ ?= $(shell awk '$$1 == "clock_hz:" { print $$2; exit }' ../info.yaml)
export MISO_RETURN_NS ?= 32

ifeq ($(GATES),yes)
SIM_BUILD = sim_build/gl
COMPILE_ARGS += -DGL_TEST -DFUNCTIONAL -DUSE_POWER_PINS -DSIM -DUNIT_DELAY=\#1
PDK_VERILOG = $(PDK_ROOT)/gf180mcuD/libs.ref/gf180mcu_fd_sc_mcu7t5v0/verilog
VERILOG_SOURCES += $(PDK_VERILOG)/primitives.v $(PDK_VERILOG)/gf180mcu_fd_sc_mcu7t5v0.v
GATE_NETLIST ?= $(CURDIR)/gate_level_netlist.v
VERILOG_SOURCES += $(GATE_NETLIST)
else
SIM_BUILD = sim_build/rtl
VERILOG_SOURCES += $(addprefix $(SRC_DIR)/,$(PROJECT_SOURCES))
endif

COMPILE_ARGS += -I$(SRC_DIR)
VERILOG_SOURCES += $(CURDIR)/tb.v
include $(shell cocotb-config --makefiles)/Makefile.sim

.PHONY: preflight
preflight:
	$(MAKE) sim COCOTB_TEST_MODULES=preflight

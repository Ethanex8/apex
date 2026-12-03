# ==============================================================================
# Makefile — Cocotb + Verilator simulation runner for `brain` hardware blocks
#
# Purpose:
#   Compile and simulate each `brain` SystemVerilog module under Verilator
#   (`-Wall`) and Cocotb from a deterministic, CWD-independent target map.
#
# Usage:
#   make -C systems/brain/tb MODULE=test_alu
#   make -C systems/brain/tb MODULE=test_regfile_imm
#   make -C systems/brain/tb MODULE=test_uart
#   make -C systems/brain/tb MODULE=test_uart_echo_dock
#
# Invariants:
#   - Uses local `.tools/` OSS CAD Suite and `.venv` when present.
#   - Exposes `systems/brain/sim` and `systems/brain/tb` on `PYTHONPATH`.
# ==============================================================================

TB_DIR    := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
BRAIN_DIR := $(abspath $(TB_DIR)/..)
REPO_ROOT := $(abspath $(BRAIN_DIR)/../..)
RTL_DIR   := $(BRAIN_DIR)/rtl

# Prepend local Python testbench venv and OSS CAD Suite when installed in .tools/.
TOOLS_BIN     := $(REPO_ROOT)/.tools/oss-cad-suite/bin
VENV_BIN      := $(REPO_ROOT)/.tools/.venv/bin
COCOTB_CONFIG := $(if $(wildcard $(VENV_BIN)/cocotb-config),$(VENV_BIN)/cocotb-config,cocotb-config)
ifneq ($(wildcard $(TOOLS_BIN)/verilator),)
export PATH := $(VENV_BIN):$(TOOLS_BIN):$(PATH)
endif

SIM                 ?= verilator
TOPLEVEL_LANG       ?= verilog
MODULE              ?= test_alu
SIM_BUILD           ?= sim_build/$(MODULE)
COCOTB_TEST_MODULES ?= $(MODULE)
export COCOTB_TEST_MODULES

# Expose `systems/brain/sim` and `systems/brain/tb` for lockstep `isa`/`oracle`/`uart_bfm` imports.
export PYTHONPATH := $(BRAIN_DIR)/sim:$(TB_DIR)$(if $(PYTHONPATH),:$(PYTHONPATH),)

# Enable strict Verilator linting and peripheral header search path during compilation.
EXTRA_ARGS += -Wall -I$(RTL_DIR)/periph

UART_RTL_SOURCES := \
	$(RTL_DIR)/periph/cdc_sync.sv \
	$(RTL_DIR)/periph/sync_fifo.sv \
	$(RTL_DIR)/periph/uart_tx.sv \
	$(RTL_DIR)/periph/uart_rx.sv \
	$(RTL_DIR)/periph/uart.sv \
	$(RTL_DIR)/uart_echo_top.sv

ifeq ($(MODULE),test_alu)
    TOPLEVEL        := alu
    VERILOG_SOURCES := $(RTL_DIR)/core/alu.sv
else ifeq ($(MODULE),test_regfile_imm)
    TOPLEVEL        := regfile_imm_top
    VERILOG_SOURCES := $(RTL_DIR)/core/regfile.sv $(RTL_DIR)/core/imm_gen.sv $(TB_DIR)/regfile_imm_top.sv
else ifeq ($(MODULE),test_uart)
    TOPLEVEL        := uart_tb_top
    VERILOG_SOURCES := $(UART_RTL_SOURCES) $(TB_DIR)/uart_tb_top.sv
else ifeq ($(MODULE),test_uart_echo_dock)
    TOPLEVEL        := uart_echo_dock
    VERILOG_SOURCES := $(UART_RTL_SOURCES) $(BRAIN_DIR)/fpga/tang_primer_20k/uart_echo_dock.sv
else
    $(error Unknown Cocotb test module '$(MODULE)'; add its TOPLEVEL and VERILOG_SOURCES mapping in systems/brain/tb/Makefile)
endif

COCOTB_MAKEFILES := $(shell $(COCOTB_CONFIG) --makefiles)
include $(COCOTB_MAKEFILES)/Makefile.sim

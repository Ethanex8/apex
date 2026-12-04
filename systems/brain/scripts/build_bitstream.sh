#!/usr/bin/env bash
set -euo pipefail

# ==============================================================================
# build_bitstream.sh — Synthesize, place/route, pack, and flash Tang Primer 20K bitstreams
#
# Purpose:
#   Run the open-source Gowin FPGA toolchain (`yosys` -> `nextpnr-himbaechel` ->
#   `gowin_pack`) for a named `brain` board target, assert target clock timing
#   closure from the place-and-route JSON report, and optionally program the
#   Sipeed Tang Primer 20K Dock via `openFPGALoader`.
#
# Usage:
#   bash systems/brain/scripts/build_bitstream.sh <target> [--flash | --flash-persist]
#   bash systems/brain/scripts/build_bitstream.sh uart_echo
#   bash systems/brain/scripts/build_bitstream.sh uart_echo --flash
#
# Outputs:
#   systems/brain/fpga/build/<target>/<target>.synth.json
#   systems/brain/fpga/build/<target>/<target>.pnr.json
#   systems/brain/fpga/build/<target>/<target>.report.json
#   systems/brain/fpga/build/<target>/<target>.fs
# ==============================================================================

SCRIPTS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BRAIN_DIR="$(cd "${SCRIPTS_DIR}/.." && pwd)"
REPO_ROOT="$(cd "${BRAIN_DIR}/../.." && pwd)"
TOOLS_OSS_BIN="${REPO_ROOT}/.tools/oss-cad-suite/bin"
TOOLS_VENV_BIN="${REPO_ROOT}/.tools/.venv/bin"

if [[ -d "${TOOLS_OSS_BIN}" ]]; then
  export PATH="${TOOLS_OSS_BIN}:${PATH}"
fi
if [[ -d "${TOOLS_VENV_BIN}" ]]; then
  export PATH="${TOOLS_VENV_BIN}:${PATH}"
fi

BOARD_DEVICE="GW2A-LV18PG256C8/I7"
BOARD_FAMILY="GW2A-18"
YOSYS_FAMILY="gw2a"
OPENFPGA_BOARD="tangprimer20k"

# Print CLI usage summary and exit cleanly when `--help` is requested.
print_usage() {
  cat <<'EOF'
Usage: build_bitstream.sh <target> [--flash | --flash-persist]

Targets:
  uart_echo    Tang Primer 20K 27 MHz / 115,200-baud UART echo + PMOD0 probe wrapper

Options:
  --flash          Program volatile FPGA SRAM via openFPGALoader (fast, safe default)
  --flash-persist  Program external SPI Flash via openFPGALoader (-f --verify)
  -h, --help       Show this help text and exit
EOF
}

# Verify that every required CLI binary is present on PATH before launching steps.
require_tools() {
  local tool
  for tool in "$@"; do
    if ! command -v "${tool}" >/dev/null 2>&1; then
      echo "ERROR: Required tool '${tool}' not found on PATH." >&2
      echo "Run 'bash systems/brain/scripts/setup_tools.sh' (or install openFPGALoader locally) and retry." >&2
      exit 1
    fi
  done
}

# Resolve target name into TOP_MODULE, TARGET_FREQ_MHZ, CST_FILE, BUILD_DIR, and RTL_SOURCES.
configure_target() {
  local target="$1"
  case "${target}" in
    uart_echo)
      TOP_MODULE="uart_echo_dock"
      TARGET_FREQ_MHZ="27"
      CST_FILE="${BRAIN_DIR}/fpga/tang_primer_20k/uart_echo.cst"
      BUILD_DIR="${BRAIN_DIR}/fpga/build/uart_echo"
      RTL_SOURCES=(
        "${BRAIN_DIR}/rtl/periph/cdc_sync.sv"
        "${BRAIN_DIR}/rtl/periph/sync_fifo.sv"
        "${BRAIN_DIR}/rtl/periph/uart_tx.sv"
        "${BRAIN_DIR}/rtl/periph/uart_rx.sv"
        "${BRAIN_DIR}/rtl/periph/uart.sv"
        "${BRAIN_DIR}/rtl/uart_echo_top.sv"
        "${BRAIN_DIR}/fpga/tang_primer_20k/uart_echo_dock.sv"
      )
      ;;
    *)
      echo "ERROR: Unknown bitstream target '${target}'. Run with --help to list supported targets." >&2
      exit 1
      ;;
  esac
}

# Parse target positional argument and optional flash mode flags cleanly.
parse_args() {
  TARGET=""
  FLASH_MODE="none"
  while [[ $# -gt 0 ]]; do
    case "$1" in
      -h|--help)
        print_usage
        exit 0
        ;;
      --flash)
        if [[ "${FLASH_MODE}" != "none" ]]; then
          echo "ERROR: Specify at most one of --flash or --flash-persist." >&2
          exit 1
        fi
        FLASH_MODE="sram"
        shift
        ;;
      --flash-persist)
        if [[ "${FLASH_MODE}" != "none" ]]; then
          echo "ERROR: Specify at most one of --flash or --flash-persist." >&2
          exit 1
        fi
        FLASH_MODE="flash"
        shift
        ;;
      -*)
        echo "ERROR: Unknown option '$1'. Run with --help for usage." >&2
        exit 1
        ;;
      *)
        if [[ -n "${TARGET}" ]]; then
          echo "ERROR: Unexpected extra positional argument '$1'." >&2
          exit 1
        fi
        TARGET="$1"
        shift
        ;;
    esac
  done
  if [[ -z "${TARGET}" ]]; then
    print_usage >&2
    exit 1
  fi
}

# Run Yosys synthesis, nextpnr-himbaechel P&R, and gowin_pack bitstream generation.
run_fpga_flow() {
  local synth_json pnr_json report_json bitstream_fs yosys_script periph_inc
  synth_json="${BUILD_DIR}/${TARGET}.synth.json"
  pnr_json="${BUILD_DIR}/${TARGET}.pnr.json"
  report_json="${BUILD_DIR}/${TARGET}.report.json"
  bitstream_fs="${BUILD_DIR}/${TARGET}.fs"
  periph_inc="${BRAIN_DIR}/rtl/periph"
  # Yosys `-p "read_verilog -I<dir>"` rejects inner-quoted `-I` tokens, so fail fast on whitespace paths.
  if [[ "${periph_inc}" == *[[:space:]]* ]]; then
    echo "ERROR: Include path cannot contain whitespace for Yosys -I: ${periph_inc}" >&2
    exit 1
  fi

  mkdir -p "${BUILD_DIR}"
  local quoted_sources="" src
  for src in "${RTL_SOURCES[@]}"; do
    quoted_sources+=" \"${src}\""
  done
  yosys_script="read_verilog -sv -I${periph_inc}${quoted_sources}; synth_gowin -family ${YOSYS_FAMILY} -top ${TOP_MODULE} -json \"${synth_json}\"; check -assert"

  echo "[build_bitstream] (1/3) Synthesizing ${TOP_MODULE} with Yosys..."
  yosys -q -p "${yosys_script}"

  echo "[build_bitstream] (2/3) Placing & routing for ${BOARD_DEVICE} (${BOARD_FAMILY})..."
  nextpnr-himbaechel \
    --json "${synth_json}" \
    --write "${pnr_json}" \
    --device "${BOARD_DEVICE}" \
    --vopt "family=${BOARD_FAMILY}" \
    --vopt "cst=${CST_FILE}" \
    --freq "${TARGET_FREQ_MHZ}" \
    --report "${report_json}" \
    --quiet

  echo "[build_bitstream] (3/3) Packing Gowin bitstream -> ${bitstream_fs}..."
  gowin_pack -d "${BOARD_FAMILY}" -o "${bitstream_fs}" "${pnr_json}"
}

# Parse nextpnr JSON report to print LUT4/DFF/IOB utilization and verify Fmax >= required MHz.
verify_timing_and_report() {
  local report_json="${BUILD_DIR}/${TARGET}.report.json"
  python3 "${SCRIPTS_DIR}/check_pnr_report.py" "${report_json}" "${TARGET_FREQ_MHZ}" "${BUILD_DIR}/${TARGET}.fs"
}

# Flash the packed .fs bitstream onto Tang Primer 20K SRAM or external SPI Flash.
flash_bitstream() {
  local bitstream_fs="${BUILD_DIR}/${TARGET}.fs"
  case "${FLASH_MODE}" in
    none)
      return 0
      ;;
    sram)
      echo "[build_bitstream] Programming volatile SRAM via openFPGALoader (-b ${OPENFPGA_BOARD})..."
      openFPGALoader -b "${OPENFPGA_BOARD}" "${bitstream_fs}"
      ;;
    flash)
      echo "[build_bitstream] Programming persistent SPI Flash via openFPGALoader (-b ${OPENFPGA_BOARD} -f --verify)..."
      openFPGALoader -b "${OPENFPGA_BOARD}" -f --verify "${bitstream_fs}"
      ;;
  esac
}

# Entrypoint: parse arguments, validate dependencies, build bitstream, and optionally flash.
main() {
  parse_args "$@"
  configure_target "${TARGET}"
  require_tools yosys nextpnr-himbaechel gowin_pack python3
  if [[ "${FLASH_MODE}" != "none" ]]; then
    require_tools openFPGALoader
  fi
  if [[ ! -f "${CST_FILE}" ]]; then
    echo "ERROR: Missing constraint file: ${CST_FILE}" >&2
    exit 1
  fi
  run_fpga_flow
  verify_timing_and_report
  flash_bitstream
}

main "$@"

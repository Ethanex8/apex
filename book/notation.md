# Book Notation and Terminology

Canonical mathematical symbols, operator conventions, and plain-English prose terms shared across every chapter of Apex Systems Engineering.

## Canonical Symbols

| Math Form | Code Form | Meaning | Introduced In |
| :--- | :--- | :--- | :---: |
| $V_{\text{DD}},\; R_{\text{sw}},\; C_{\text{sw}}$ | — | Supply voltage rail, switch-matrix pass resistance, and parasitic drain capacitance | `app-gw2a-fpga` |
| $T_{\text{clk}},\; t_{\text{pcq}},\; t_{\text{ccq}},\; t_{\text{pd}},\; t_{\text{cd}},\; t_{\text{setup}},\; t_{\text{hold}}$ | `CLK_PERIOD_NS` | Clock period, flip-flop propagation/contamination clock-to-Q delays, logic propagation/contamination delays, and setup/hold windows | `ch-03` |
| $\land,\; \lor,\; \lnot,\; \oplus$ | `&, |, ~, ^` | Boolean AND, OR, NOT, and XOR in mathematical expressions versus code/HDL operators | `ch-01` |
| $U_N(b),\; S_N(b)$ | `u32(b), s32(b)` | Unsigned and two's complement N-bit integer interpretations of bit vector b | `ch-01` |
| $\text{Bits } hi..lo$ | `b[hi:lo]` | Inclusive bit slice from MSB index hi down to LSB index lo | `ch-01` |
| $\lfloor x \rfloor,\; \lceil x \rceil$ | `x // m` | Floor and ceiling integer rounding | `ch-01` |
| $t_{\text{FA}},\; t_{\text{carry}}$ | — | Propagation delay of one full adder stage and one dedicated FPGA carry slice | `ch-02` |
| $\tau,\; T_W,\; t_{\text{res}},\; \text{MTBF}$ | — | Flip-flop regeneration time constant, aperture window, metastability resolution margin, and Mean Time Between Failures | `ch-03` |
| $f_{\text{clk}},\; f_{\text{data}},\; f_{\text{baud}},\; T_{\text{bit}}$ | `CLK_HZ, DEFAULT_BAUD` | System clock frequency, asynchronous transition rate, serial bit rate, and one-bit duration | `ch-03` |

## Plain-English Technical Terms

The acronyms and proper nouns below appear in plain text without code backticks (106 registered terms in [`docs/notation.yaml`](../docs/notation.yaml)).

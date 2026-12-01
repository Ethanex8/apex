# Force-Controlled Brushless Actuators (`drive`)

System 2 (`drive`) pairs a flat pancake brushless motor with a custom 24 V-rated inverter board and an 8:1 low-backlash planetary gearbox. Regulating coil current—and therefore mechanical torque—at 20,000 Hz via **Field-Oriented Control** (FOC) turns each joint into a backdrivable, finger-safe (< 2.5 N·m) programmable spring and damper. A single actuator is built and verified on the bench; twelve identical units actuate the full quadruped.

## Locked Interface Contracts

- **Power Input**: 19.2 V nominal (21.9 V max, 6-cell LiFePO4 touch-safe SELV battery bus) via daisy-chained XT30 and Micro-Fit power connectors.
- **Control Bus**: 5 Mbps differential motor bus (**Controller Area Network with Flexible Data-Rate**, or CAN-FD) with jumper-selectable 120 Ω end-of-line termination (`JP_TERM`, closed only on the final distal actuator). Matches `brain`'s 1,000 Hz frame (`q_des`, `dq_des`, `kp`, `kd`, `tau_ff` returning measured `q`, `dq`, `i_q`, `temp`, and `fault`).
- **Mechanics**: Flat pancake brushless motor (BLDC, 3508/4006 class) with an 8:1 low-backlash gearbox in Multi-Jet Fusion (MJF PA12) nylon, milled aluminum (CNC) carrier, and 14-bit magnetic encoder (`AS5047P`). Keeping the 8:1 reduction modest lets ground forces backdrive the gear train cleanly (**quasi-direct-drive**, or QDD) without fragile foot force sensors.

## Graduation Milestone

1. **Haptic Programmable Wheel**: Closes a 20 kHz ADC-injected FOC current loop with anticogging compensation on a desktop test rig.
2. **Compliant CAN-FD Tracking**: Exchanges 1,000 Hz telemetry and stiffness/damping frames with `brain`, behaving as a crisp virtual spring and damper under hand perturbations.

## Directory Layout

- `sim/` *(planned)* — Brushless motor `dq0` differential-equation model, Space-Vector PWM (SVPWM) modulator, and 20 kHz current-loop simulator.
- `pcb/` *(planned)* — 4-layer 24 V / 30 A three-phase inverter schematic, layout, and BOM (`STM32G4`, 10 V / 5 V / 3.3 V rails, `TCAN1044V`, current-sense amplifiers).
- `firmware/` *(planned)* — Bare-metal 20 kHz ADC-injected FOC interrupt firmware, magnetic encoder linearization, anticogging, and CAN-FD frame handler.
- `cad/` *(planned)* — Parametric 8:1 planetary gearbox 3D geometry, Finite Element Analysis (FEA via CalculiX), and factory-ready STEP/STL exports.

## Reference Reading

- Sang-Hoon Kim, *Electric Motor Control: DC, AC, and BLDC Motors*, Ch. 1–10.
- Budynas & Nisbett, *Shigley's Mechanical Engineering Design* (gear tooth stress, bearings, mechanical fits).

# Smart Power Distribution and Protection Spine (`power`)

System 3 (`power`) distributes a touch-safe 19.2 V motor bus (6S LiFePO4) and a regulated 5.0 V / 4 A logic rail across the quadruped. It brings up the motor bus through a controlled pre-charge ramp, implements a microsecond solid-state circuit breaker (**e-fuse**) interlocked with a physical mushroom emergency-stop (E-stop) switch, and runs an **Extended Kalman Filter** (EKF) to track battery **State of Charge** (SoC) under dynamic motor loads.

## Locked Interface Contracts

- **Battery Input**: 6-cell series lithium-iron-phosphate pack (6S LiFePO4: 19.2 V nominal, 21.9 V max), well below the 60 V touch-safe SELV limit.
- **Protected Outputs**: Individually current-monitored 21.9 V motor bus channels, a regulated 5.0 V / 4 A logic rail for `brain` and `sight`, and a hardware-wired physical mushroom E-stop cutoff (< 5 µs transistor gate shutdown independent of software).
- **Telemetry Bus**: CAN-FD Bus B (Node ID 13, 100 Hz) reporting pack voltage, current, SoC, and temperature with jumper-selectable 120 Ω termination.

## Graduation Milestone

1. **Surge & Dead-Short Survival**: Powers up capacitive inverter rails via soft pre-charge without connector arcing and isolates intentional dead-shorts in under 5 µs.
2. **Online EKF Fuel Gauge**: Tracks battery state of charge accurately under 150 W pulsed load steps while streaming telemetry to `brain`.

## Directory Layout

- `sim/` *(planned)* — Equivalent Randles battery voltage-sag model, startup capacitor-inrush SPICE simulation, and online EKF fuel-gauge estimator.
- `pcb/` *(planned)* — 4-layer heavy-copper (2 oz) Power & Safety Spine schematic, high-current layout, and parts list.
- `firmware/` *(planned)* — Supervisor safety state machine, real-time EKF fuel gauge, and pre-trip black-box fault logger.

## Reference Reading

- Gregory L. Plett, *Battery Management Systems, Vol. II: Equivalent-Circuit Methods*, Ch. 1–7.
- Erickson & Maksimović, *Fundamentals of Power Electronics*, Ch. 1–6 (step-down buck converters & switching transients).

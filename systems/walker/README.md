# Dynamic Quadruped Platform (`walker`)

System 5 (`walker`) integrates `brain`, `power`, and four articulated legs (12 `drive` actuators) into an untethered, about 2.5 kg indoor-safe quadruped. We develop a model-based predictive balance controller, train a resilient locomotion policy in MuJoCo across randomized terrain and pushes, and deploy the quantized network natively onto our custom RISC-V processor.

## Locked Interface Contracts

- **Compute**: `brain` runs the floating-base **Error-State Kalman Filter** (ESKF, fusing 1,000 Hz IMU ticks with stance-foot kinematics), dual 5 Mbps CAN-FD leg buses (1,000 Hz), safety envelopes, and the quantized `48 -> 128 -> 128 -> 12` walking network (50 Hz, < 0.6 ms via `mac`).
- **Safety Rig**: Tabletop 20×20 mm aluminum overhead bungee gantry, physical mushroom E-stop cutoff, and current-limited bench power-supply testing prior to untethered 6S LiFePO4 operation.

## Graduation Milestone

1. **Autonomous Recovery & Trot**: Stands untethered, recovers cleanly from lateral push perturbations, and trots across indoor flooring running quantized inference on `brain`.
2. **Closed-Loop Sim-to-Real Verification**: Passes hardware-in-the-loop Verilator + MuJoCo co-simulation checks prior to physical floor trials.

## Directory Layout

- `sim/` *(planned)* — 12-DOF robot description (URDF/MuJoCo), ESKF state estimator, Convex Centroidal MPC balance solver, and GPU-parallel PPO reinforcement learning pipeline.
- `cad/` *(planned)* — Lightweight carbon/aluminum torso bay housing `brain`, `power`, battery, and four `limb` mounts plus wire harnesses.
- `firmware/` *(planned)* — SysC ESKF estimator, quantized policy weights/runner, and closed-loop Verilator hardware-to-physics co-simulation harness.

## Reference Reading

- Russ Tedrake, *Underactuated Robotics*, Ch. 1–10.
- Sutton & Barto, *Reinforcement Learning: An Introduction*.

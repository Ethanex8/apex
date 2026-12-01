# Stereo Vision and Autonomous Navigation (`sight`)

System 6 (`sight`) equips the quadruped with two synchronized monochrome cameras for stereo depth perception, fuses visual landmarks with inertial measurements from `brain` to track 3D pose, builds a local obstacle map, and streams bounded velocity commands to the real-time spinal controller.

## Locked Interface Contracts

- **Hardware Sync & Link**: Receives a 3.3 V sub-microsecond exposure trigger pulse from `brain` to phase-lock camera shutters with 1,000 Hz inertial ticks. Exchanges `frame_seq` timestamps and IMU frames (`brain -> sight`) alongside CRC-16 framed `[vx, vy, wz]` velocity commands and heartbeats (`sight -> brain`) over UART1 at 2 Mbps (150 ms watchdog zero-velocity fallback).
- **Compute Stack & First-Principles Autonomy**: Embedded Linux handles zero-copy camera DMA over short MIPI ribbons, Wi-Fi telemetry, and INT8 obstacle detection on a Neural Processing Unit (NPU). Calibration, stereo depth, manifold Visual-Inertial Odometry (VIO), bundle adjustment, occupancy mapping, and path planning are implemented from first principles.
- **Power Input**: Regulated 5.0 V / 4 A logic rail supplied by `power`.

## Graduation Milestone

1. **Handheld Room Mapping**: Builds drift-bounded VIO pose tracks and 3D obstacle maps smoothly while carried by hand.
2. **Untethered Obstacle Avoidance**: Mounts cleanly onto `walker` and guides autonomous walking around room obstacles over the 2 Mbps `sight <-> brain` bridge.

## Directory Layout

- `sim/` *(planned)* — Stereo lens calibration, ESKF VIO estimator, rolling 2.5D elevation and 3D occupancy grid, and `A*`/`RRT*` planner.
- `perception/` *(planned)* — Quantized INT8 person/obstacle detector and real-time local navigation node.
- `cad/` *(planned)* — Rigid stereo baseline bar holding two monochrome global-shutter `OV9281` cameras and companion compute enclosure.

## Reference Reading

- Timothy D. Barfoot, *State Estimation for Robotics (2nd Ed.)*.
- Peter Corke, *Robotics, Vision and Control (3rd Ed.)*, Ch. 10–14.

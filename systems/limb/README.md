# Articulated Hopping Leg (`limb`)

Before scaling to twelve joints, System 4 (`limb`) integrates three `drive` actuators into a single 3-DOF robotic leg mounted on a tabletop vertical linear rail. Running control firmware compiled by SysC on `brain`, the leg cancels its own gravitational torque, cushions impacts as a virtual spring-damper, and executes cyclic vertical hopping before transferring directly onto the quadruped chassis as Front-Left Leg 1.

## Locked Interface Contracts

- **Actuation**: Three `drive` actuators per leg (**3 Degrees of Freedom**, or 3-DOF: hip abduction/adduction roll, hip flexion/extension pitch, and knee pitch via low-inertia belt drive) controlled over `brain`'s CAN-FD Bus A at 1,000 Hz.
- **Control Software**: Written in SysC and executed natively on `brain` using 3D `SE(3)` screw kinematics, foot force-to-torque mapping ($\tau = J^\top F$), Cartesian impedance control, sensorless touchdown detection, and Raibert hopping.

## Graduation Milestone

1. **Zero-Gravity Compensation**: Supports its own weight smoothly on the vertical test rail when lifted by hand in compliant mode.
2. **Controlled Cyclic Hopping**: Cushions landing impacts as a programmable spring-damper and sustains stable vertical hops driven natively by SysC on `brain`.

## Directory Layout

- `sim/` *(planned)* — 3-joint forward/inverse kinematics, Recursive Newton-Euler Algorithm (RNEA) gravity/inertia solver, and MuJoCo rail-hopping simulation.
- `cad/` *(planned)* — Low-inertia leg links, carbon-fiber tube adapters, flexible TPU spherical foot, impact stress checks (FEA), and 20×20 mm extruded aluminum test rail.
- `firmware/` *(planned)* — 1,000 Hz leg kinematics, Cartesian impedance, and hopping controller in SysC running on `brain`.

## Reference Reading

- Lynch & Park, *Modern Robotics: Mechanics, Planning, and Control*, Ch. 1–8.

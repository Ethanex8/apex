# Canonical Reading List

The **Apex Engineering Companion** delegates generic 101 derivations to the strongest existing textbooks, specifications, and open-access references in each discipline.
Every companion chapter opens with a `Prerequisites & Canonical Reading` callout citing exact chapters below so Apex chapters stay focused on real-hardware tradeoffs, specific-part constraints, interactive schematics, verified code, and bench measurements.

Resources marked **Free** are legally available online at zero cost.

## Part I — Digital Logic and Processor Architecture (`brain`)

- **David Harris & Sarah Harris, *Digital Design and Computer Architecture: RISC-V Edition* (Morgan Kaufmann, 2021)** — Canonical reference for CMOS switches, noise margins, Boolean algebra, combinational synthesis, latches/flip-flops, FSMs, 6T SRAM, fixed-width binary arithmetic, and single-cycle/pipelined RISC-V processors (Ch. 1–7).
- **RISC-V International, *The RISC-V Instruction Set Manual, Vols. I & II* (Free)** — Authoritative specification for RV32I, RV32M, Zicsr, Machine-mode CSRs, and trap semantics (`riscv.org/specifications`).
- **Gowin Semiconductor, *UG285: Gowin Programmable Logic Device Architecture User Guide* & *DS102: GW2A Series Data Sheet* (Free)** — Reference for `LUT4`, `CFU`/`CLS0–CLS3`, `RAM16SDP4`, 18-Kbit `BSRAM`, `18x18` `DSP` slices, and global clock trees.
- **Clifford Cummings, *Clock Domain Crossing (CDC) Design & Verification Techniques Using SystemVerilog* (Free)** — Practical industry guide to metastability, MTBF, two-flip-flop synchronizers, and async-assert / sync-deassert reset bridges.

## Part II — Circuit-Board Physics and Memory Interconnects (`brain`)

- **Eric Bogatin, *Signal and Power Integrity — Simplified* (3rd ed.)** — First-principles transmission lines, characteristic impedance, reflections, return-current planes, and decoupling capacitor networks.
- **Robert Erickson & Dragan Maksimović, *Fundamentals of Power Electronics* (3rd ed.)** — Synchronous buck converter physics, inductor ripple, and loop compensation.
- **Paul Horowitz & Winfield Hill, *The Art of Electronics* (3rd ed.)** — Practical reference for linear/switching regulators, MOSFET gate drive, bypass networks, and bench instrumentation.

## Part III — Compilers and Real-Time Operating Systems (`brain`)

- **Robert Nystrom, *Crafting Interpreters* (Free)** — Clear, practical guide to lexing, recursive-descent parsing, ASTs, and scoping (`craftinginterpreters.com`).
- **Keith Cooper & Linda Torczon, *Engineering a Compiler* (3rd ed.)** — Intermediate representations, dataflow analysis, liveness, and register allocation.
- **Remzi & Andrea Arpaci-Dusseau, *Operating Systems: Three Easy Pieces (OSTEP)* (Free)** — Scheduling, context switching, concurrency, priority inversion, and lock-free queues (`ostep.org`).

## Part IV — Brushless Motors and Power Inverters (`drive`)

- **Ned Mohan, *Electric Machines and Drives* / *Power Electronics*** — Permanent-magnet synchronous motor (PMSM/BLDC) physics, Clarke/Park rotating transforms, and Field-Oriented Control (FOC).
- **Richard Budynas & Keith Nisbett, *Shigley's Mechanical Engineering Design*** — Involute gear geometry, Lewis bending stress, bearings, and tolerance stack-ups.

## Part V — Battery Systems and Solid-State Protection (`power`)

- **Gregory Plett, *Battery Management Systems, Vols. I & II*** — Equivalent-circuit lithium-ion cell modeling, OCV-SOC curves, and Extended Kalman Filter state-of-charge estimation.
- **Paul Horowitz & Winfield Hill, *The Art of Electronics* (3rd ed.)** — Back-to-back MOSFET switches, inductive clamping (TVS), current-sense amplifiers, and thermal design.

## Parts VI–VII — Rigid-Body Kinematics, Dynamics, and Locomotion (`limb`, `walker`)

- **Kevin Lynch & Frank Park, *Modern Robotics: Mechanics, Planning, and Control* (Free PDF)** — Screw theory, exponential-map forward kinematics, Jacobians, and recursive Newton-Euler dynamics (`modernrobotics.org`).
- **Russ Tedrake, *Underactuated Robotics* (Free Online)** — Floating-base balance, centroidal dynamics, model predictive control, and trajectory optimization (`underactuated.mit.edu`).
- **Richard Sutton & Andrew Barto, *Reinforcement Learning: An Introduction* (Free PDF)** — Policy gradients and actor-critic foundations for sim-to-real locomotion policies.

## Part VIII — Stereo Vision and Autonomous Navigation (`sight`)

- **Timothy Barfoot, *State Estimation for Robotics* (Free PDF)** — Lie-group ($SO(3)/SE(3)$) filtering, visual-inertial odometry, and nonlinear least-squares SLAM (`asrl.utias.utoronto.ca/~tdb/bib/barfoot_ser24.pdf`).
- **Richard Hartley & Andrew Zisserman, *Multiple View Geometry in Computer Vision*** — Pinhole projection, lens calibration, epipolar geometry, and stereo rectification.
- **Sebastian Thrun, Wolfram Burgard & Dieter Fox, *Probabilistic Robotics*** — Occupancy grid mapping, Bayesian fusion, and autonomous motion planning.

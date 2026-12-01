---
id: good_power_buck
rubrics: [cold_reader, math_editor]
expect: []
---
### Synchronous Buck Duty Cycle

A **synchronous buck converter** steps a higher supply voltage $V_{\text{in}}$ down to a regulated logic rail $V_{\text{out}}$ by rapidly switching an inductor between the input rail and ground.
The **duty cycle** ($D \in [0, 1]$) is the fraction of each switching period during which the high-side transistor connects the inductor to $V_{\text{in}}$.
Over one steady-state switching period, the average voltage across an ideal inductor must be zero because any net positive volt-seconds would ramp inductor current upward forever.
Equating the positive volt-seconds during the on-interval $(V_{\text{in}} - V_{\text{out}}) D T_s$ to the negative volt-seconds during the off-interval $V_{\text{out}}(1 - D)T_s$ cancels $T_s$ and yields the ideal conversion ratio:

$$
V_{\text{out}} = D V_{\text{in}}
$$

Stepping a $19.2\text{ V}$ battery rail down to $5.0\text{ V}$ requires $D = 5.0 / 19.2 \approx 0.260$, leaving real transistor resistance to add only a small duty-cycle compensation on top.

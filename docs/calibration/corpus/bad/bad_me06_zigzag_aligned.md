---
id: bad_me06_zigzag_aligned
rubric: companion_editor
expect: [CE-06]
source: E025
---
### Sample Gain Calculations

Evaluating the proportional gain $K_p = 4$ across three tracking errors gives:

$$
\begin{aligned}
\text{Zero error:} & \quad u(0) = 4 \cdot 0 = 0\text{ V} \\
\text{Small positive step:} & \quad u(0.25) = 4 \cdot 0.25 = 1\text{ V} \\
\text{Saturation clamp:} & \quad u(6.0) = \min(4 \cdot 6.0, 20) = 20\text{ V}
\end{aligned}
$$

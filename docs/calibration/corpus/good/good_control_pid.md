---
id: good_control_pid
rubrics: [cold_reader, math_editor]
expect: []
---
### Virtual Spring-Damper Joint Stiffness

A **Proportional-Derivative** (PD) controller turns an electric motor into a programmable mechanical spring and shock absorber by commanding torque from angle error and angular speed.
The proportional term pulls the joint toward a target angle $\theta_{\text{ref}}$ with stiffness $K_p$, while the derivative term opposes fast motion with damping $K_d$ to prevent oscillation.
If $K_d$ were zero, a leg landing on the floor would bounce repeatedly like an undamped spring.

$$
\tau = K_p (\theta_{\text{ref}} - \theta) - K_d \dot{\theta}
$$

When the hip sits at $\theta = 0.40\text{ rad}$ with target $\theta_{\text{ref}} = 0.50\text{ rad}$ and moves toward the target at $\dot{\theta} = +0.5\text{ rad/s}$ under gains $K_p = 12\text{ N}\cdot\text{m/rad}$ and $K_d = 0.4\text{ N}\cdot\text{m}\cdot\text{s/rad}$, the controller commands $\tau = 12(0.10) - 0.4(0.5) = 1.0\text{ N}\cdot\text{m}$.
Because $1.0\text{ N}\cdot\text{m}$ stays well below the $2.5\text{ N}\cdot\text{m}$ actuator limit, the command applies without saturation.

---
id: good_kinematics_se3
rubrics: [cold_reader, math_editor]
expect: []
---
### Rigid-Body Transformations in SE(3)

Each leg link on the quadruped rotates and translates as a rigid solid, so every point on the link maintains fixed distances to every other point on the same link.
A **homogeneous transformation matrix** ($T \in \mathrm{SE}(3)$) packs a $3 \times 3$ rotation matrix $R$ and a 3D translation vector $p$ into one $4 \times 4$ matrix so chaining joints reduces to ordinary matrix multiplication.
Rotation matrices satisfy $R^\top R = I$ and $\det(R) = +1$, which preserves lengths and handedness without stretching or mirroring the link.

$$
T = \begin{bmatrix} R & p \\ 0 & 1 \end{bmatrix}
$$

To move a foot point $q_1 = (0.10, 0.00, -0.20)\text{ m}$ expressed in the knee frame into the hip frame located $0.20\text{ m}$ above the knee along $+z$ with zero rotation ($R = I$, $p = (0, 0, -0.20)\text{ m}$), append a trailing $1$ to form $\tilde{q}_1 = (0.10, 0.00, -0.20, 1)^\top$ and multiply $T \tilde{q}_1 = (0.10, 0.00, -0.40, 1)^\top$.
This homogeneous layout works identically for arbitrary joint angles by replacing $I$ with the joint's rotation matrix $R$.

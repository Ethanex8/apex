---
id: good_digital_hw
rubrics: [cold_reader, math_editor]
expect: []
---
### Signed Overflow Detection

An $N$-bit adder wraps modulo $2^N$ on every sum, so reading the same output wire pattern as a signed two's complement integer can cross from positive to negative when a sum exceeds $+2^{N-1}-1$.
Overflow occurs if and only if two inputs share the same sign bit while their sum carries the opposite sign bit.
In 4-bit arithmetic, $+7 + (+1)$ adds two positive numbers (`0111` + `0001`) and produces `1000`, which reads as $-8$ under $S_4$.
By contrast, adding a positive and a negative operand always stays inside $[-2^{N-1}, 2^{N-1}-1]$ and never overflows.
Writing $a_{N-1}$, $b_{N-1}$, and $s_{N-1}$ for the sign bits of the two operands and the sum gives the single-gate overflow flag $V$:

$$
V = (a_{N-1} \oplus s_{N-1}) \land (b_{N-1} \oplus s_{N-1})
$$

Here $\oplus$ tests whether the output sign differs from each input sign, and $\land$ requires both inputs to agree in sign before flagging overflow.
Our 4-bit check $+7 + (+1)$ evaluates $V = (0 \oplus 1) \land (0 \oplus 1) = 1$, matching the wrap to $-8$.

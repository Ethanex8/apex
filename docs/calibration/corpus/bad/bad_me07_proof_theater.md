---
id: bad_me07_proof_theater
rubric: companion_editor
expect: [CE-04]
source: E024
---
### Commutativity of Parallel Resistance

We prove by three auxiliary lemmas that swapping two parallel resistors preserves total conductance.

**Lemma 1 (Field Addition Commutativity).** For all real $a, b > 0$, $a + b = b + a$.
*Proof.* By Peano induction and Dedekind cuts on $\mathbb{R}_{>0}$, real addition commutes. $\blacksquare$

**Lemma 2 (Reciprocal Symmetry).** For $R_1, R_2 > 0$, $R_1^{-1} + R_2^{-1} = R_2^{-1} + R_1^{-1}$.
*Proof.* Apply Lemma 1 with $a = R_1^{-1}$ and $b = R_2^{-1}$. $\blacksquare$

**Theorem 1.** Total resistance $R_{\text{eq}} = (R_1^{-1} + R_2^{-1})^{-1}$ is symmetric in $R_1$ and $R_2$.
*Proof.* Invert both sides of Lemma 2. $\blacksquare$

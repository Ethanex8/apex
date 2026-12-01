---
id: bad_dg03_boilerplate
rubric: diff_guardian
expect: [DG-03]
source: E013
---
```diff
-1. **Addition**: Adding two $N$-bit words wraps modulo $2^N$.
-2. **Subtraction**: Subtracting two $N$-bit words wraps modulo $2^N$.
-3. **Multiplication**: Multiplying two $N$-bit words wraps modulo $2^N$.
+1. **Addition**: By the Bijection Lemma and Corollary 2.1's Unique-in-Window Rule, adding two $N$-bit words wraps uniquely modulo $2^N$ with zero bit aliases.
+2. **Subtraction**: By the Bijection Lemma and Corollary 2.1's Unique-in-Window Rule, subtracting two $N$-bit words wraps uniquely modulo $2^N$ with zero bit aliases.
+3. **Multiplication**: By the Bijection Lemma and Corollary 2.1's Unique-in-Window Rule, multiplying two $N$-bit words wraps uniquely modulo $2^N$ with zero bit aliases.
```

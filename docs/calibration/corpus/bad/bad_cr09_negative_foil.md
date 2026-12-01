---
id: bad_cr09_negative_foil
rubric: cold_reader
expect: [CR-09]
source: E020
---
### Fixed-Point Scaling

Unlike floating-point hardware, fixed-point numbers do not store a separate exponent field or handle dynamic range automatically.
Rather than relying on IEEE-754 rounding units, we avoid fractional scaling hardware and pick one fixed radix point instead.

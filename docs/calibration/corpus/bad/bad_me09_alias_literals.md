---
id: bad_me09_alias_literals
rubric: companion_editor
expect: [CE-06]
source: E029
---
### Signed Overflow Condition

Overflow occurs when two inputs in the range $[-2,147,483,648,\; 2,147,483,647]$ sum outside $[-2,147,483,648,\; 2,147,483,647]$, written logically as $(a \land b) \vee (\neg a \wedge \neg b)$ across sign bits.

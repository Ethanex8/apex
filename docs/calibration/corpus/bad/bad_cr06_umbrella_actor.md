---
id: bad_cr06_umbrella_actor
rubric: cold_reader
expect: [CR-06]
source: E022
---
### Splitting Large Constants

Software splits a 32-bit constant into a 20-bit upper chunk and a 12-bit lower chunk.
When bit 11 is one, software adds `0x800` before slicing the upper bits so the runtime addition cancels the sign extension.

---
id: bad_cr10_filler_detached
rubric: cold_reader
expect: [CR-10]
source: E003
---
### Bus Arbitration

Three design rules govern packet priority cleanly across every shared link.
First, nodes transmit short control frames—high-priority emergency stops (**E-stops**) that preempt telemetry cleanly.
Second, the bus resolves contention cleanly using dominant zero bits cleanly.

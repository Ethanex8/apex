---
id: bad_vc01_mermaid_circuit
rubrics: [visual_critic, pack_digital_hw]
expect: [VC-01, PK-03]
source: E033
---
### Cross-Coupled NOR SR Latch

Wire two cross-coupled 2-input NOR gates so `Q` and `~Q` reinforce each other inside a feedback loop:

```mermaid
flowchart TD
    R(["R"]) --> N1["Top NOR"]
    S(["S"]) --> N2["Bottom NOR"]
    N1 --> Q(["Q"])
    N2 --> QN(["~Q"])
    Q -->|feedback| N2
    QN -->|feedback| N1
```

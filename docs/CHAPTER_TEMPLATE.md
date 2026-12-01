# Apex Textbook Chapter Template (`v1`)

Every authored chapter follows this skeleton (`<!-- chapter-template: v1 -->` directly under `# Chapter N Title`).
Partial M:1 chapters must still follow the full template for the authored sections (listing full-chapter objectives and ending with `::: info Upcoming in Chapter N` in reader terms without step IDs).

## Required Structure

```markdown
# Chapter <N> <Concise Title>
<!-- chapter-template: v1 -->

<Robot motivation: 1 concise paragraph connecting this chapter's engineering problem to the physical quadruped.>

<Learning objectives lead-in sentence:>
- <Verb-led objective 1>
- <Verb-led objective 2>
- <Verb-led objective 3>
- <Verb-led objective 4>

<Chapter roadmap: 2–4 sentences (or a compact overview figure) showing how the sections build on each other.>

## 1. <First Section>

<2–4 sentence conceptual bridge.>

### <Subsection 1.1>

<Prose, inline concrete numbers, `notation.yaml` math, widget lead-ins ending in `:` before `<Widget />`, and `<= 25`-line `<<<` slices.>

<1–2 sentence section takeaway closing `## 1.`.>

## <K>. <Final Content Section>
...

## Key Ideas

Core mental models and invariants from this chapter:

- <5–10 concise bullets capturing the core mental models, invariants, and design tradeoffs — not a file/chapter map.>

## Check Your Understanding

Verify your grasp of the core ideas by answering each question and checking the linked section:

1. <Conceptual recall question 1> ([Section 1.1](#section-slug))
2. <Conceptual recall question 2> ([Section 2.1](#section-slug))
3. <Conceptual recall question 3> ([Section 3.1](#section-slug))

::: info Upcoming in Chapter <N>
<Present ONLY while M:1 roadmap steps remain pending. Summarize remaining topics in reader language; never cite internal `<system>-NN` step IDs.>
:::
```

## Constraints Summary

- **Length (`SD-01`)**: `5,000–7,000` prose words soft target (`<= 7,000` warning threshold, `<= 9,000` hard cap without `allow-long-chapter`). Move reference tables (CSR maps, full opcode catalogs, register bitfields) into a linked `systems/<sys>/reference/<topic>.md` appendix.
- **Proofs (`SD-02`)**: At most `3` multi-step formal proofs per chapter; extra derivations go into an optional plain `## Derivations` section at the end or a companion appendix (no `<details>` toggles).
- **Widget placement (`SD-05`)**: Place an advance-organizer architecture figure early when introducing a multi-part subsystem, and precede every `<Widget />` with a prose sentence ending in `:`.
- **Cross-references**: Link back to prior chapters' headings (`[Chapter 1](../chapters/01_isa_and_binary_arithmetic.md#...)`) instead of re-deriving established material or using italic-only titles.

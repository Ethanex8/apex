# Apex Textbook Chapter Template (`v1`)

Every authored chapter follows this skeleton (`<!-- chapter-template: v1 -->` directly under `# Chapter N Title`).
Partial M:1 chapters must still follow the full template for the authored sections (listing full-chapter objectives and ending with `::: info Upcoming in Chapter N` in reader terms without step IDs).

## Required Structure

```markdown
# Chapter <N> <Concise Title>
<!-- chapter-template: v1 -->

<Robot motivation: 1 concise paragraph connecting this chapter's engineering problem to the physical quadruped.>

<Learning objectives lead-in sentence (4–6 items):>
- <Verb-led objective 1>
- <Verb-led objective 2>
- <Verb-led objective 3>
- <Verb-led objective 4>

<Chapter roadmap: 2–4 sentences (or a compact overview figure) showing how the sections build on each other.>

## 1. <First Section>

<2–4 sentence conceptual bridge.>

### <Subsection 1.1>

<Prose, inline concrete numbers, `notation.yaml` math, widget lead-ins ending in `:` before `<Widget />`, short inline idioms (`<= 12` lines), and `<= 25`-line `<<<` slices.>

<1–2 sentence section takeaway closing `## 1.`.>

## <K>. <Final Content Section>
...

## Key Ideas

Core mental models and invariants from this chapter (5–10 bullets):

- <Concise bullet capturing a core mental model, invariant, or tradeoff — not a file/chapter map.>

## Check Your Understanding

Verify your grasp of the core ideas by answering each question (3–6 items) and checking the linked section:

1. <Conceptual recall question 1> ([Section 1.1](#section-slug))
2. <Conceptual recall question 2> ([Section 2.1](#section-slug))
3. <Conceptual recall question 3> ([Section 3.1](#section-slug))

::: info Upcoming in Chapter <N>
<Present ONLY while M:1 roadmap steps remain pending. Summarize remaining topics in reader language; never cite internal `<system>-NN` step IDs.>
:::
```

## Constraints Summary

- **Length & Reference Split (`SD-01`)**: Target `5,000–7,000` prose words (`<= 9,000` hard cap); place long register/opcode catalogs into a linked `systems/<sys>/reference/<topic>.md` appendix.
- **Proof Budget (`SD-02`)**: Cap inline multi-step formal proofs at `3` per chapter (move extras to a closing `## Derivations` section or appendix; no `<details>` toggles).
- **Visual & Widget Framing (`SD-05`)**: Include an early architecture advance organizer for multi-part subsystems and end every `<Widget />` lead-in sentence with `:`.
- **Cross-references**: Link prior chapters by heading (`./01_...md#...` within a system, `../../brain/chapters/01_...md#...` across systems) instead of re-deriving settled material or using italic-only titles.

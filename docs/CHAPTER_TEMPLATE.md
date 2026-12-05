# Apex Engineering Companion Chapter Template (`v1`)

Every authored chapter follows this skeleton (`<!-- chapter-template: v1 -->` directly under `# Chapter N Title`).
Partial M:1 chapters follow the same template for authored sections and close with `::: info Upcoming in Chapter N` in reader terms without step IDs.

## Required Structure

```markdown
# Chapter <N> <Concise Title>
<!-- chapter-template: v1 -->

<Robot motivation: 1 concise paragraph connecting this chapter's engineering problem, constraints, and real hardware to the physical quadruped.>

::: tip Prerequisites & Canonical Reading
<List 1–3 exact external textbook chapters/sections (linking [Canonical Reading List](../../../book/reading-list.md) or linked Appendices) covering standard 101 background assumed by this chapter.>
:::

<Brief chapter scope & architecture map: 2–4 sentences (or a compact high-level visual) showing the real modules, tradeoffs, and verification boundaries built here.>

## 1. <First Engineering Section>

<2–4 sentence design bridge stating the concrete problem and constraints.>

### <Subsection 1.1>

<Prose, concrete numbers, `notation.yaml` math for Apex-specific bounds, widget lead-ins ending in `:` before bespoke interactive `<Widget />` schematics, short inline idioms (`<= 12` lines), and `<= 25`-line live-synced `<<<` slices.>

<1–2 sentence section takeaway closing `## 1.`.>

## <K>. <Final Section / Verification & Hardware Lab>
...

## Key Ideas

Core engineering invariants and hardware tradeoffs from this chapter (3–8 bullets):

- <Concise bullet capturing a concrete hardware/software invariant, part-specific behavior, or design tradeoff.>

::: info Upcoming in Chapter <N>
<Present ONLY while M:1 roadmap steps remain pending. Summarize remaining topics in reader language; never cite internal `<system>-NN` step IDs.>
:::
```

## Constraints Summary

- **Companion Scope & Budget (`SD-01`)**: Target `2,000–5,000` prose words (`<= 6,000` warn, `<= 8,000` hard cap); delegate generic 101 theory to `::: tip Prerequisites & Canonical Reading` and place large register/opcode/platform catalogs in `systems/<sys>/reference/<topic>.md`.
- **Engineering Register (`SD-02`)**: State invariant -> concrete tradeoff -> verified code/test/bench check; omit generic 101 proofs.
- **Visual & Widget Framing (`SD-05`)**: Use bespoke interactive `<svg>` Vue components for hardware schematics (never Mermaid box circuits), end every `<Widget />` lead-in with `:`, and keep one focused diagram per visual subsection.
- **Cross-references**: Link prior chapters or appendices by heading (`./01_...md#...`, `../reference/...md#...`) instead of re-deriving settled material.

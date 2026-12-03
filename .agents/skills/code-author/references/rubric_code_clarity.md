# Code Readability & Literary Clarity Critic Rubric

Read every code and test shard cold as clean engineering source prose alongside `SKILL.md`:

## 1. Modularity, Naming & Uniform Contracts
1. **Path-Stutter-Free Naming, Cohesion & `<= 80`-LOC Decomposition**: Flag redundant directory prefixes in filenames (`sim/rv32_oracle.py`), functions or logic blocks exceeding `80` lines without an explicit exemption, and monolithic multi-subsystem modules that mix distinct architectural boundaries or create long forward-reference splits.
2. **Scoped Enums, Declarative Codecs & Zero Magic Literals**: Flag raw hex opcodes, bitmasks, register offsets, or protocol magic numbers; flag flat prefix-soup `int` globals where scoped `IntEnum`/`IntFlag`/`enum` applies; and flag mirrored encode/decode or pack/unpack bit-shift boilerplate ("constant-washed" shift/mask tables) instead of a single-source declarative codec.
3. **Uniform Sibling Contracts, Typed Access & Public Boundaries**: Flag sibling helpers with inconsistent return/error conventions, `>= 3`-element positional tuple returns instead of `@dataclass`/`NamedTuple`/structs, string-keyed `getattr`/`setattr` reflection on statically known fields, cross-module imports of `_private` helpers, and duplicated guard/decode logic.

## 2. Inline Documentation, Imports & Clean Tests
4. **Top-of-File Contract & Inline Why-Comments**: Verify `Purpose:`/`Usage:`/`Invariants:` (plus `Ports:`/`Clock Domain:` on RTL and `# Bump policy:` on pinned tags), field-level width/sign docs, explained lint pragmas, and inline comments explaining non-obvious math or edge-case traps.
5. **100% Docstrings & Clean Module Imports**: Flag missing docstrings on modules, classes, functions, methods, or `test_*` functions, and flag local imports inside functions unless explicitly exempted.
6. **Natural-Order, Single-Invariant Tests**: Flag dead setup statements, cryptic operand ordering in test builders, and compound `assert a and b` or tautological assertions instead of one crisp invariant per `assert`.

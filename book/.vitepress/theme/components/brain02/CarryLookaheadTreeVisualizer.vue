<!--
  Purpose: End-to-end 16-bit 2-level hierarchical Carry-Lookahead Adder Tree visualizer ordered strictly
           top-to-bottom: Phase 1 (Leaf G_i/P_i & Group G*/P*), Phase 2 (Root Carry Tree c4..c16),
           and Phase 3 (Selected Leaf Carries & Final XOR Sum Ladder s_i = P_i XOR c_i).
  Usage:   Embedded as <CarryLookaheadTreeVisualizer /> in Chapter 2 Section 2.
  Outputs: Collapsible presets, block selector, mobile-first sum readout, and phase-ordered SVG tree.
-->
<script setup lang="ts">
import { computed, ref } from 'vue'
import { fmtHexDigits } from '../../lib/bitFormat.ts'
import HwSvgDefs from '../symbols/HwSvgDefs.vue'
import LogicGateSymbol from '../symbols/LogicGateSymbol.vue'

/** Interactive 16-bit operand preset exercising 0..4 lookahead block carries. */
interface TreePreset {
  label: string
  a: number
  b: number
}

/** Per-bit Generate (`g_i`) and Propagate (`p_i`) signals inside a 4-bit block. */
interface BitPG {
  bit: number
  ai: number
  bi: number
  gi: number
  pi: number
}

/** 4-bit Carry-Lookahead block summary with group `G*` and `P*` signals. */
interface BlockPG {
  blk: number
  range: string
  a4: number
  b4: number
  bitsAsc: BitPG[]
  gGroup: number
  pGroup: number
}

const presets: TreePreset[] = [
  { label: 'Full Tree Carry (0xFFFF + 1)', a: 0xffff, b: 0x0001 },
  { label: '12-Bit Jump (0x0FFF + 1)', a: 0x0fff, b: 0x0001 },
  { label: 'Single Block (0x000F + 1)', a: 0x000f, b: 0x0001 },
  { label: 'Mixed G/P (0x1A2F + 0x05D1)', a: 0x1a2f, b: 0x05d1 },
]

const BLOCK_X_POSITIONS = [552, 386, 220, 54] // Block 3 left .. Block 0 right
const BOUNDARY_PIN_X = [628, 504, 380, 256] // c0, c4, c8, c12 pin centers
const C16_PIN_X = 132

const selectedPresetIdx = ref<number>(0)
const selectedBlock = ref<number>(0)

const activePreset = computed<TreePreset>(() => presets[selectedPresetIdx.value])

/** Format a 16-bit value as `0xXXXX`. */
function hex4(val: number): string {
  return `0x${fmtHexDigits(val & 0xffff, 4)}`
}

/** Compute per-bit and group Generate/Propagate signals for 4-bit lookahead block `blk`. */
function computeBlockPG(a16: number, b16: number, blk: number): BlockPG {
  const a4 = (a16 >> (blk * 4)) & 0x0f
  const b4 = (b16 >> (blk * 4)) & 0x0f
  const bitsAsc: BitPG[] = []
  let pGroup = 1
  for (let i = 0; i < 4; i++) {
    const ai = (a4 >> i) & 1
    const bi = (b4 >> i) & 1
    const gi = ai & bi
    const pi = ai ^ bi
    pGroup &= pi
    bitsAsc.push({ bit: i, ai, bi, gi, pi })
  }
  const gGroup =
    bitsAsc[3].gi |
    (bitsAsc[3].pi & bitsAsc[2].gi) |
    (bitsAsc[3].pi & bitsAsc[2].pi & bitsAsc[1].gi) |
    (bitsAsc[3].pi & bitsAsc[2].pi & bitsAsc[1].pi & bitsAsc[0].gi)

  return { blk, range: `Bits ${blk * 4 + 3}..${blk * 4}`, a4, b4, bitsAsc, gGroup, pGroup }
}

/** Combine resolved block carry-in `c_{4*blk}` with `G_i`/`P_i` to produce bit carries and sums. */
function enrichLookaheadBlock(blkObj: BlockPG, idx: number, blockCarries: number[]) {
  const cIn = blockCarries[idx]
  const carries = [cIn]
  const sums: number[] = []
  for (let i = 0; i < 4; i++) {
    const bitObj = blkObj.bitsAsc[i]
    sums.push(bitObj.pi ^ carries[i])
    carries.push(bitObj.gi | (bitObj.pi & carries[i]))
  }
  const bits = blkObj.bitsAsc
    .map((bitObj, i) => ({ ...bitObj, cHere: carries[i], cNext: carries[i + 1], si: sums[i] }))
    .reverse()
  const sum4 = sums[0] | (sums[1] << 1) | (sums[2] << 2) | (sums[3] << 3)
  return {
    ...blkObj,
    cIn,
    cOut: blockCarries[idx + 1],
    bits,
    sum4,
    x: BLOCK_X_POSITIONS[idx],
  }
}

const tree = computed(() => {
  const a = activePreset.value.a & 0xffff
  const b = activePreset.value.b & 0xffff
  const blocks = [0, 1, 2, 3].map((blk) => computeBlockPG(a, b, blk))
  const blockCarries = [0]
  for (let blk = 0; blk < 4; blk++) {
    blockCarries.push(blocks[blk].gGroup | (blocks[blk].pGroup & blockCarries[blk]))
  }
  const enrichedBlocks = blocks.map((blkObj, idx) => enrichLookaheadBlock(blkObj, idx, blockCarries)).reverse()
  const detail = enrichedBlocks.find((blk) => blk.blk === selectedBlock.value) ?? enrichedBlocks[0]
  return {
    a,
    b,
    sum16: (a + b) & 0xffff,
    c16: blockCarries[4],
    blockCarries,
    blocks: enrichedBlocks,
    detail,
  }
})
</script>

<template>
  <div class="hw-widget">
    <div class="hw-widget-header">
      <div class="hw-widget-title">16-Bit 3-Phase Carry-Lookahead Tree (Inputs → Root → XOR Sum Ladder)</div>
    </div>
    <div class="hw-widget-subtitle">
      Select an input pair and 4-bit leaf block to follow upward (G*, P*) summaries, downward block carries, and parallel XOR sums
    </div>

    <div class="hw-preset-pills is-collapsible" style="margin-bottom: 8px">
      <button
        v-for="(p, idx) in presets"
        :key="p.label"
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: selectedPresetIdx === idx }"
        @click="selectedPresetIdx = idx"
      >
        {{ p.label }}
      </button>
    </div>
    <select v-model="selectedPresetIdx" class="hw-preset-select hw-mono" aria-label="Lookahead input preset">
      <option v-for="(p, idx) in presets" :key="p.label" :value="idx">{{ p.label }}</option>
    </select>

    <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px; align-items: center">
      <span class="hw-label" style="margin: 0">Inspect Block:</span>
      <button
        v-for="b in [3, 2, 1, 0]"
        :key="`sel-blk-${b}`"
        type="button"
        class="hw-btn hw-mono"
        :class="{ active: selectedBlock === b }"
        @click="selectedBlock = b"
      >
        Block {{ b }} ({{ b * 4 + 3 }}..{{ b * 4 }})
      </button>
    </div>

    <div class="hw-result-strip hw-mono">
      <span style="color: var(--hw-sig-a)">{{ hex4(tree.a) }}</span>
      <span>+</span>
      <span style="color: var(--hw-sig-b)">{{ hex4(tree.b) }}</span>
      <span style="color: var(--hw-sig-active); font-weight: 700">= {{ hex4(tree.sum16) }} (c₁₆={{ tree.c16 }})</span>
      <span style="color: var(--hw-sig-carry)">carries: c₁₂={{ tree.blockCarries[3] }}, c₈={{ tree.blockCarries[2] }}, c₄={{ tree.blockCarries[1] }}</span>
    </div>

    <div class="hw-mobile-scroll-hint">Swipe horizontally to inspect all four 4-bit blocks and the XOR ladder</div>
    <div style="overflow-x: auto; padding-bottom: 4px">
      <svg
        viewBox="0 0 740 404"
        class="hw-svg-diagram"
        style="min-width: 580px"
        role="img"
        aria-label="Top-to-bottom 3-phase carry-lookahead tree: Phase 1 leaf G and P summaries, Phase 2 root carry resolution with c16 exit, Phase 3 per-block stubs, and parallel XOR sum gates"
      >
        <HwSvgDefs prefix="cla" />

        <!-- Phase markers strictly top-to-bottom: P1 -> P2 -> P3 -->
        <text x="18" y="48" font-size="10" font-weight="700" fill="var(--hw-sig-a)">P1</text>
        <text x="18" y="148" font-size="10" font-weight="700" fill="var(--hw-sig-carry)">P2</text>
        <text x="18" y="294" font-size="10" font-weight="700" fill="var(--hw-sig-active)">P3</text>

        <!-- Phase 1 (Top): 4-Bit Leaf Summary Blocks exporting G*, P* only -->
        <g v-for="blk in tree.blocks" :key="`tree-blk-${blk.blk}`">
          <rect
            :x="blk.x"
            y="14"
            width="142"
            height="64"
            rx="7"
            :fill="selectedBlock === blk.blk ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg)'"
            :stroke="selectedBlock === blk.blk ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
            :stroke-width="selectedBlock === blk.blk ? 2 : 1.2"
          />
          <text :x="blk.x + 71" y="33" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--vp-c-text-1)">
            Block {{ blk.blk }} ({{ blk.range }})
          </text>
          <text :x="blk.x + 71" y="50" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
            a=0x{{ blk.a4.toString(16).toUpperCase() }}, b=0x{{ blk.b4.toString(16).toUpperCase() }}
          </text>
          <text
            :x="blk.x + 71"
            y="68"
            text-anchor="middle"
            font-size="9.5"
            font-weight="700"
            font-family="var(--vp-font-family-mono)"
            :fill="blk.gGroup ? 'var(--hw-sig-a)' : blk.pGroup ? 'var(--hw-sig-active)' : 'var(--vp-c-text-3)'"
          >
            G*{{ blk.blk }}={{ blk.gGroup }}, P*{{ blk.blk }}={{ blk.pGroup }}
          </text>

          <!-- Tree edge down into Level-2 Root Lookahead -->
          <line
            :x1="blk.x + 42"
            y1="78"
            :x2="blk.x + 42"
            y2="114"
            :stroke="blk.gGroup || blk.pGroup ? 'var(--hw-sig-a)' : 'var(--vp-c-text-3)'"
            :stroke-width="blk.gGroup || blk.pGroup ? 1.8 : 1.1"
            :marker-end="blk.gGroup || blk.pGroup ? 'url(#cla-arrow-a)' : 'url(#cla-arrow-muted)'"
          />

          <!-- Phase 3 Per-Block Stub (each block consumes ONLY its own boundary carry c_{4k}) -->
          <rect
            :x="blk.x"
            y="204"
            width="142"
            height="30"
            rx="6"
            style="cursor: pointer"
            :fill="selectedBlock === blk.blk ? 'var(--vp-c-brand-soft)' : 'var(--vp-c-bg)'"
            :stroke="selectedBlock === blk.blk ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
            :stroke-width="selectedBlock === blk.blk ? 1.8 : 1.1"
            @click="selectedBlock = blk.blk"
          />
          <text
            :x="blk.x + 71"
            y="223"
            text-anchor="middle"
            font-size="9.5"
            font-weight="700"
            font-family="var(--vp-font-family-mono)"
            :fill="selectedBlock === blk.blk ? 'var(--hw-sig-active)' : 'var(--vp-c-text-2)'"
            style="pointer-events: none"
          >
            Block {{ blk.blk }} Sum = 0x{{ blk.sum4.toString(16).toUpperCase() }}
          </text>
        </g>

        <!-- Zoom funnel from selected Phase 3 block stub into expanded XOR Sum Ladder -->
        <line
          :x1="tree.detail.x"
          y1="234"
          x2="44"
          y2="250"
          stroke="var(--hw-sig-active)"
          stroke-width="1.3"
          stroke-dasharray="4,3"
        />
        <line
          :x1="tree.detail.x + 142"
          y1="234"
          x2="712"
          y2="250"
          stroke="var(--hw-sig-active)"
          stroke-width="1.3"
          stroke-dasharray="4,3"
        />

        <!-- Phase 2 (Middle): Level-2 Root Lookahead Unit outputting boundary carry pins -->
        <rect x="44" y="118" width="668" height="54" rx="8" fill="var(--vp-c-bg)" stroke="var(--hw-sig-carry)" stroke-width="1.6" />
        <text x="378" y="137" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--hw-sig-carry)">
          Phase 2: Root Lookahead Unit (c₀ = 0 → Parallel Boundary Carries)
        </text>
        <g v-for="lbl in [
          { x: C16_PIN_X, name: 'c₁₆', val: tree.c16 },
          { x: BOUNDARY_PIN_X[3], name: 'c₁₂', val: tree.blockCarries[3] },
          { x: BOUNDARY_PIN_X[2], name: 'c₈', val: tree.blockCarries[2] },
          { x: BOUNDARY_PIN_X[1], name: 'c₄', val: tree.blockCarries[1] },
          { x: BOUNDARY_PIN_X[0], name: 'c₀', val: 0 },
        ]" :key="lbl.name">
          <rect
            :x="lbl.x - 42"
            y="144"
            width="84"
            height="22"
            rx="5"
            fill="var(--vp-c-bg-soft)"
            :stroke="lbl.val ? 'var(--hw-sig-carry)' : 'var(--vp-c-divider)'"
          />
          <text
            :x="lbl.x"
            y="158"
            text-anchor="middle"
            font-size="9.5"
            font-weight="700"
            font-family="var(--vp-font-family-mono)"
            :fill="lbl.val ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-2)'"
          >
            {{ lbl.name }} = {{ lbl.val }}
          </text>
        </g>

        <!-- Orthogonal carry fanout from exact Phase 2 pin bottoms (y=166) to Phase 3 block stubs -->
        <g v-for="blk in tree.blocks" :key="`fanout-${blk.blk}`">
          <path
            :d="`M ${BOUNDARY_PIN_X[blk.blk]} 166 L ${BOUNDARY_PIN_X[blk.blk]} 182 L ${blk.x + 71} 182 L ${blk.x + 71} 200`"
            fill="none"
            :stroke="blk.cIn ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-3)'"
            :stroke-width="selectedBlock === blk.blk || blk.cIn ? 2 : 1.2"
            :marker-end="blk.cIn ? 'url(#cla-arrow-ctrl)' : 'url(#cla-arrow-muted)'"
          />
          <text
            :x="blk.x + 79"
            y="196"
            font-size="9.5"
            font-weight="700"
            font-family="var(--vp-font-family-mono)"
            :fill="blk.cIn ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-3)'"
          >
            c{{ blk.blk * 4 }}={{ blk.cIn }}
          </text>
        </g>
        <!-- Explicit c16 carry-out arrow exiting left from Phase 2 -->
        <line
          x1="90"
          y1="155"
          x2="52"
          y2="155"
          :stroke="tree.c16 ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-3)'"
          :stroke-width="tree.c16 ? 2 : 1.2"
          :marker-end="tree.c16 ? 'url(#cla-arrow-ctrl)' : 'url(#cla-arrow-muted)'"
        />
        <text x="32" y="159" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" :fill="tree.c16 ? 'var(--hw-sig-carry)' : 'var(--vp-c-text-3)'">
          out
        </text>

        <!-- Phase 3 (Bottom): Selected Block Internal Carries & Parallel XOR Sum Ladder -->
        <rect x="44" y="250" width="668" height="142" rx="8" fill="var(--vp-c-bg)" stroke="var(--hw-sig-active)" stroke-width="1.5" />
        <text x="378" y="270" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--hw-sig-active)">
          Block {{ tree.detail.blk }} ({{ tree.detail.range }}) Detail: Phase 2 Intra-Block Carries &amp; Phase 3 XOR Sum Ladder (sᵢ = Pᵢ ⊕ cᵢ)
        </text>

        <g v-for="(bitObj, idx) in tree.detail.bits" :key="`det-bit-${bitObj.bit}`">
          <rect
            :x="62 + idx * 160"
            y="280"
            width="148"
            height="100"
            rx="7"
            fill="var(--vp-c-bg-soft)"
            :stroke="bitObj.gi ? 'var(--hw-sig-a)' : bitObj.pi ? 'var(--hw-sig-active)' : 'var(--vp-c-divider)'"
          />
          <text :x="136 + idx * 160" y="298" text-anchor="middle" font-size="9.5" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-1)">
            Bit {{ tree.detail.blk * 4 + bitObj.bit }}: G={{ bitObj.gi }} P={{ bitObj.pi }}
          </text>
          <text :x="136 + idx * 160" y="314" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-carry)">
            c{{ tree.detail.blk * 4 + bitObj.bit }}={{ bitObj.cHere }} → c{{ tree.detail.blk * 4 + bitObj.bit + 1 }}={{ bitObj.cNext }}
          </text>
          <line :x1="76 + idx * 160" y1="333" :x2="99 + idx * 160" y2="333" stroke="var(--hw-sig-active)" stroke-width="1.4" />
          <line :x1="76 + idx * 160" y1="343" :x2="99 + idx * 160" y2="343" stroke="var(--hw-sig-carry)" stroke-width="1.4" />
          <LogicGateSymbol
            type="XOR"
            :x="96 + idx * 160"
            :y="326"
            :width="36"
            :height="24"
            stroke="var(--hw-sig-active)"
          />
          <line :x1="132 + idx * 160" y1="338" :x2="144 + idx * 160" y2="338" stroke="var(--hw-sig-active)" stroke-width="1.5" />
          <text :x="171 + idx * 160" y="342" text-anchor="middle" font-size="10" font-weight="700" font-family="var(--vp-font-family-mono)" fill="var(--hw-sig-active)">
            s{{ tree.detail.blk * 4 + bitObj.bit }}={{ bitObj.si }}
          </text>
          <text :x="136 + idx * 160" y="368" text-anchor="middle" font-size="9.5" font-family="var(--vp-font-family-mono)" fill="var(--vp-c-text-2)">
            {{ bitObj.pi }} ⊕ {{ bitObj.cHere }} = {{ bitObj.si }}
          </text>
        </g>
      </svg>
    </div>

    <div class="hw-widget-caption">
      Selected block nibble sum: Block {{ tree.detail.blk }} ({{ tree.detail.range }}) = 0x{{ tree.detail.sum4.toString(16).toUpperCase() }}.
    </div>
  </div>
</template>
